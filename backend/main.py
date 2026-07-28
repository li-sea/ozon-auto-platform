from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime, date
import os
import requests
import sqlite3
from contextlib import contextmanager
from dotenv import load_dotenv

load_dotenv()

app = FastAPI(
    title="OZON 跨境电商自动化平台",
    version="1.0.0",
    docs_url=None,
    redoc_url="/redoc"
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)

DB_PATH = os.path.join(os.path.dirname(__file__), "data", "ozon.db")
os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)


@contextmanager
def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
    finally:
        conn.close()


def init_db():
    with get_db() as conn:
        c = conn.cursor()
        c.execute('''
            CREATE TABLE IF NOT EXISTS shops (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                ozon_client_id TEXT,
                ozon_api_key TEXT,
                status TEXT DEFAULT 'active',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        c.execute('''
            CREATE TABLE IF NOT EXISTS products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                shop_id INTEGER,
                ozon_product_id TEXT,
                name TEXT NOT NULL,
                sku TEXT,
                category TEXT,
                price REAL,
                cost REAL,
                stock INTEGER DEFAULT 0,
                image_url TEXT,
                status TEXT DEFAULT 'active',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (shop_id) REFERENCES shops(id)
            )
        ''')
        c.execute('''
            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                shop_id INTEGER,
                ozon_order_id TEXT UNIQUE,
                customer_name TEXT,
                address TEXT,
                total_amount REAL,
                items_count INTEGER DEFAULT 0,
                profit REAL DEFAULT 0,
                profit_rate REAL DEFAULT 0,
                status TEXT DEFAULT 'pending',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (shop_id) REFERENCES shops(id)
            )
        ''')
        c.execute('''
            CREATE TABLE IF NOT EXISTS profits (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                shop_id INTEGER,
                order_id INTEGER,
                revenue REAL,
                cost REAL,
                platform_fee REAL,
                logistics_cost REAL,
                profit REAL,
                profit_date DATE DEFAULT CURRENT_DATE,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (shop_id) REFERENCES shops(id),
                FOREIGN KEY (order_id) REFERENCES orders(id)
            )
        ''')
        c.execute('''
            CREATE TABLE IF NOT EXISTS customer_messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                shop_id INTEGER,
                order_id INTEGER,
                customer_name TEXT,
                message TEXT,
                is_answer_required INTEGER DEFAULT 0,
                is_read INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (shop_id) REFERENCES shops(id),
                FOREIGN KEY (order_id) REFERENCES orders(id)
            )
        ''')
        c.execute('''
            CREATE TABLE IF NOT EXISTS shipments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                order_id INTEGER,
                tracking_number TEXT,
                carrier TEXT,
                status TEXT DEFAULT 'pending',
                shipped_at TIMESTAMP,
                delivered_at TIMESTAMP,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (order_id) REFERENCES orders(id)
            )
        ''')
        conn.commit()


init_db()


# ========== Pydantic Models ==========

class ShopCreate(BaseModel):
    name: str
    ozon_client_id: str
    ozon_api_key: str


class ProductCreate(BaseModel):
    shop_id: int
    ozon_product_id: str
    name: str
    sku: str = ""
    category: str = ""
    price: float = 0
    cost: float = 0
    stock: int = 0
    image_url: str = ""


class ProductUpdate(BaseModel):
    name: Optional[str] = None
    sku: Optional[str] = None
    category: Optional[str] = None
    price: Optional[float] = None
    cost: Optional[float] = None
    stock: Optional[int] = None
    image_url: Optional[str] = None
    status: Optional[str] = None


class OrderCreate(BaseModel):
    shop_id: int
    ozon_order_id: str
    customer_name: str = ""
    address: str = ""
    total_amount: float
    items_count: int = 1
    profit: float = 0
    profit_rate: float = 0
    status: str = "pending"


class ProfitCreate(BaseModel):
    shop_id: Optional[int] = None
    order_id: Optional[int] = None
    revenue: float
    cost: float
    platform_fee: float = 0
    logistics_cost: float = 0
    profit_date: Optional[str] = None


class MessageCreate(BaseModel):
    shop_id: int
    order_id: Optional[int] = None
    customer_name: str = ""
    message: str
    is_answer_required: int = 0


class ShipmentCreate(BaseModel):
    order_id: int
    tracking_number: str
    carrier: str = "OZON"
    status: str = "pending"


class OzonAuthTest(BaseModel):
    client_id: str
    api_key: str


# ========== Routes ==========

@app.get("/")
def home():
    return {"system": "Ozon Auto Platform", "status": "running", "version": "1.0.0"}


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/db/status")
def db_status():
    with get_db() as conn:
        c = conn.cursor()
        c.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = [r[0] for r in c.fetchall()]
        counts = {}
        for t in tables:
            c.execute(f"SELECT COUNT(*) FROM {t}")
            counts[t] = c.fetchone()[0]
        return {"tables": tables, "counts": counts}


# ========== Shops ==========

@app.get("/shops")
def list_shops():
    with get_db() as conn:
        c = conn.cursor()
        c.execute("SELECT * FROM shops ORDER BY created_at DESC")
        return {"shops": [dict(r) for r in c.fetchall()]}


@app.post("/shops")
def create_shop(shop: ShopCreate):
    with get_db() as conn:
        c = conn.cursor()
        c.execute(
            "INSERT INTO shops (name, ozon_client_id, ozon_api_key) VALUES (?, ?, ?)",
            (shop.name, shop.ozon_client_id, shop.ozon_api_key)
        )
        conn.commit()
        return {"id": c.lastrowid, "status": "created"}


@app.delete("/shops/{shop_id}")
def delete_shop(shop_id: int):
    with get_db() as conn:
        c = conn.cursor()
        c.execute("DELETE FROM shops WHERE id = ?", (shop_id,))
        conn.commit()
        return {"status": "deleted"}


@app.get("/shops/{shop_id}")
def get_shop(shop_id: int):
    with get_db() as conn:
        c = conn.cursor()
        c.execute("SELECT * FROM shops WHERE id = ?", (shop_id,))
        row = c.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Shop not found")
        return dict(row)


# ========== Products ==========

@app.get("/products/")
def list_products(shop_id: Optional[int] = None, status: Optional[str] = None):
    with get_db() as conn:
        c = conn.cursor()
        q = "SELECT p.*, s.name as shop_name FROM products p LEFT JOIN shops s ON p.shop_id=s.id WHERE 1=1"
        params = []
        if shop_id:
            q += " AND p.shop_id=?"
            params.append(shop_id)
        if status:
            q += " AND p.status=?"
            params.append(status)
        c.execute(q + " ORDER BY p.created_at DESC", params)
        return {"products": [dict(r) for r in c.fetchall()]}


@app.post("/products/")
def create_product(p: ProductCreate):
    with get_db() as conn:
        c = conn.cursor()
        c.execute(
            "INSERT INTO products (shop_id, ozon_product_id, name, sku, category, price, cost, stock, image_url) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (p.shop_id, p.ozon_product_id, p.name, p.sku, p.category, p.price, p.cost, p.stock, p.image_url)
        )
        conn.commit()
        return {"id": c.lastrowid, "status": "created"}


@app.put("/products/{product_id}")
def update_product(product_id: int, p: ProductUpdate):
    with get_db() as conn:
        c = conn.cursor()
        fields = []
        params = []
        for field in ["name", "sku", "category", "price", "cost", "stock", "image_url", "status"]:
            val = getattr(p, field, None)
            if val is not None:
                fields.append(f"{field}=?")
                params.append(val)
        if not fields:
            raise HTTPException(status_code=400, detail="No fields to update")
        params.append(product_id)
        c.execute(f"UPDATE products SET updated_at=CURRENT_TIMESTAMP, {','.join(fields)} WHERE id=?", params)
        conn.commit()
        return {"status": "updated"}


@app.delete("/products/{product_id}")
def delete_product(product_id: int):
    with get_db() as conn:
        c = conn.cursor()
        c.execute("DELETE FROM products WHERE id = ?", (product_id,))
        conn.commit()
        return {"status": "deleted"}


# ========== Orders ==========

@app.get("/orders/")
def list_orders(shop_id: Optional[int] = None, status: Optional[str] = None, limit: int = 100):
    with get_db() as conn:
        c = conn.cursor()
        q = "SELECT o.*, s.name as shop_name FROM orders o LEFT JOIN shops s ON o.shop_id=s.id WHERE 1=1"
        params = []
        if shop_id:
            q += " AND o.shop_id=?"
            params.append(shop_id)
        if status:
            q += " AND o.status=?"
            params.append(status)
        c.execute(q + " ORDER BY o.created_at DESC LIMIT ?", params + [limit])
        return {"orders": [dict(r) for r in c.fetchall()]}


@app.post("/orders/")
def create_order(o: OrderCreate):
    with get_db() as conn:
        c = conn.cursor()
        c.execute(
            "INSERT INTO orders (shop_id, ozon_order_id, customer_name, address, total_amount, items_count, profit, profit_rate, status) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (o.shop_id, o.ozon_order_id, o.customer_name, o.address, o.total_amount, o.items_count, o.profit, o.profit_rate, o.status)
        )
        conn.commit()
        return {"id": c.lastrowid, "status": "created"}


@app.put("/orders/{order_id}")
def update_order(order_id: int, o: OrderCreate):
    with get_db() as conn:
        c = conn.cursor()
        c.execute(
            "UPDATE orders SET customer_name=?, address=?, total_amount=?, items_count=?, profit=?, profit_rate=?, status=?, updated_at=CURRENT_TIMESTAMP WHERE id=?",
            (o.customer_name, o.address, o.total_amount, o.items_count, o.profit, o.profit_rate, o.status, order_id)
        )
        conn.commit()
        return {"status": "updated"}


# ========== Profits ==========

@app.get("/profits/")
def list_profits(shop_id: Optional[int] = None, start_date: Optional[str] = None, end_date: Optional[str] = None):
    with get_db() as conn:
        c = conn.cursor()
        q = "SELECT * FROM profits WHERE 1=1"
        params = []
        if shop_id:
            q += " AND shop_id=?"
            params.append(shop_id)
        if start_date:
            q += " AND profit_date>=?"
            params.append(start_date)
        if end_date:
            q += " AND profit_date<=?"
            params.append(end_date)
        c.execute(q + " ORDER BY profit_date DESC", params)
        return {"profits": [dict(r) for r in c.fetchall()]}


@app.get("/profits/summary")
def profit_summary(shop_id: Optional[int] = None):
    with get_db() as conn:
        c = conn.cursor()
        q = "SELECT COALESCE(SUM(revenue),0) as total_revenue, COALESCE(SUM(cost),0) as total_cost, COALESCE(SUM(platform_fee),0) as total_fee, COALESCE(SUM(logistics_cost),0) as total_logistics, COALESCE(SUM(profit),0) as total_profit, COUNT(*) as order_count FROM profits"
        params = []
        if shop_id:
            q += " WHERE shop_id=?"
            params.append(shop_id)
        c.execute(q, params)
        row = c.fetchone()
        return dict(row) if row else {"total_revenue": 0, "total_cost": 0, "total_fee": 0, "total_logistics": 0, "total_profit": 0, "order_count": 0}


@app.post("/profits/")
def create_profit(p: ProfitCreate):
    with get_db() as conn:
        c = conn.cursor()
        profit = p.revenue - p.cost - p.platform_fee - p.logistics_cost
        profit_date = p.profit_date or date.today().isoformat()
        c.execute(
            "INSERT INTO profits (shop_id, order_id, revenue, cost, platform_fee, logistics_cost, profit, profit_date) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (p.shop_id, p.order_id, p.revenue, p.cost, p.platform_fee, p.logistics_cost, profit, profit_date)
        )
        conn.commit()
        return {"id": c.lastrowid, "profit": profit, "status": "created"}


# ========== Messages ==========

@app.get("/messages/")
def list_messages(shop_id: Optional[int] = None, is_read: Optional[bool] = None):
    with get_db() as conn:
        c = conn.cursor()
        q = "SELECT * FROM customer_messages WHERE 1=1"
        params = []
        if shop_id:
            q += " AND shop_id=?"
            params.append(shop_id)
        if is_read is not None:
            q += " AND is_read=?"
            params.append(1 if is_read else 0)
        c.execute(q + " ORDER BY created_at DESC", params)
        return {"messages": [dict(r) for r in c.fetchall()]}


@app.post("/messages/")
def create_message(m: MessageCreate):
    with get_db() as conn:
        c = conn.cursor()
        c.execute(
            "INSERT INTO customer_messages (shop_id, order_id, customer_name, message, is_answer_required) VALUES (?, ?, ?, ?, ?)",
            (m.shop_id, m.order_id, m.customer_name, m.message, m.is_answer_required)
        )
        conn.commit()
        return {"id": c.lastrowid, "status": "created"}


@app.put("/messages/{msg_id}/read")
def mark_message_read(msg_id: int):
    with get_db() as conn:
        c = conn.cursor()
        c.execute("UPDATE customer_messages SET is_read=1 WHERE id=?", (msg_id,))
        conn.commit()
        return {"status": "updated"}


# ========== Shipments ==========

@app.get("/shipments/")
def list_shipments(order_id: Optional[int] = None):
    with get_db() as conn:
        c = conn.cursor()
        if order_id:
            c.execute("SELECT * FROM shipments WHERE order_id=? ORDER BY created_at DESC", (order_id,))
        else:
            c.execute("SELECT s.*, o.ozon_order_id FROM shipments s LEFT JOIN orders o ON s.order_id=o.id ORDER BY s.created_at DESC")
        return {"shipments": [dict(r) for r in c.fetchall()]}


@app.post("/shipments/")
def create_shipment(s: ShipmentCreate):
    with get_db() as conn:
        c = conn.cursor()
        shipped_at = datetime.now().isoformat() if s.status == "shipped" else None
        c.execute(
            "INSERT INTO shipments (order_id, tracking_number, carrier, status, shipped_at) VALUES (?, ?, ?, ?, ?)",
            (s.order_id, s.tracking_number, s.carrier, s.status, shipped_at)
        )
        conn.commit()
        return {"id": c.lastrowid, "status": "created"}


# ========== OZON API 同步 ==========

@app.post("/ozon/test-auth")
def test_ozon_auth(data: OzonAuthTest):
    try:
        resp = requests.post(
            "https://api-seller.ozon.ru/v2/warehouse/list",
            headers={
                "Client-Id": data.client_id,
                "Api-Key": data.api_key,
                "Content-Type": "application/json"
            },
            json={},
            timeout=20
        )
        resp.raise_for_status()
        json_data = resp.json()
        if "warehouses" in json_data:
            return {
                "success": True,
                "warehouses": json_data["warehouses"],
                "count": len(json_data["warehouses"])
            }
        return {"success": False, "error": json_data.get("message", "未知错误")}
    except requests.exceptions.Timeout:
        return {"success": False, "error": "请求超时"}
    except requests.exceptions.ConnectionError:
        return {"success": False, "error": "无法连接OZON服务器"}
    except Exception as e:
        return {"success": False, "error": str(e)}


@app.post("/ozon/sync/products")
def sync_ozon_products(shop_id: int):
    with get_db() as conn:
        c = conn.cursor()
        c.execute("SELECT * FROM shops WHERE id=?", (shop_id,))
        shop = c.fetchone()
        if not shop:
            raise HTTPException(status_code=404, detail="Shop not found")
    try:
        resp = requests.post(
            "https://api-seller.ozon.ru/v2/product/list",
            headers={
                "Client-Id": shop["ozon_client_id"],
                "Api-Key": shop["ozon_api_key"],
                "Content-Type": "application/json"
            },
            json={"page_size": 100},
            timeout=30
        )
        resp.raise_for_status()
        data = resp.json()
        items = data.get("result", {}).get("items", [])
        with get_db() as conn:
            c = conn.cursor()
            for item in items:
                c.execute(
                    "INSERT OR REPLACE INTO products (shop_id, ozon_product_id, name, sku, price, stock, status) VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (
                        shop_id,
                        str(item.get("product_id", "")),
                        item.get("name", ""),
                        item.get("offer_id", ""),
                        float(item.get("price", 0)),
                        int(item.get("stock", 0)),
                        "active"
                    )
                )
            conn.commit()
        return {"success": True, "synced": len(items)}
    except Exception as e:
        return {"success": False, "error": str(e)}


@app.post("/ozon/sync/orders")
def sync_ozon_orders(shop_id: int, status: str = "awaiting_packaging"):
    with get_db() as conn:
        c = conn.cursor()
        c.execute("SELECT * FROM shops WHERE id=?", (shop_id,))
        shop = c.fetchone()
        if not shop:
            raise HTTPException(status_code=404, detail="Shop not found")
    try:
        resp = requests.post(
            "https://api-seller.ozon.ru/v2/posting/fbs/list",
            headers={
                "Client-Id": shop["ozon_client_id"],
                "Api-Key": shop["ozon_api_key"],
                "Content-Type": "application/json"
            },
            json={"status": status, "limit": 100},
            timeout=30
        )
        resp.raise_for_status()
        data = resp.json()
        postings = data.get("result", {}).get("postings", [])
        with get_db() as conn:
            c = conn.cursor()
            for p in postings:
                addr = p.get("address", {})
                addr_str = addr.get("stringified_address", "") if isinstance(addr, dict) else str(addr)
                c.execute(
                    "INSERT OR IGNORE INTO orders (shop_id, ozon_order_id, customer_name, address, total_amount, items_count, status) VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (
                        shop_id,
                        str(p.get("posting_number", "")),
                        p.get("buyer_name", ""),
                        addr_str,
                        float(p.get("total_price", 0)),
                        len(p.get("items", [])),
                        "pending"
                    )
                )
            conn.commit()
        return {"success": True, "synced": len(postings)}
    except Exception as e:
        return {"success": False, "error": str(e)}


@app.get("/ozon/warehouses")
def get_ozon_warehouses(shop_id: int):
    with get_db() as conn:
        c = conn.cursor()
        c.execute("SELECT * FROM shops WHERE id=?", (shop_id,))
        shop = c.fetchone()
        if not shop:
            raise HTTPException(status_code=404, detail="Shop not found")
    try:
        resp = requests.post(
            "https://api-seller.ozon.ru/v2/warehouse/list",
            headers={
                "Client-Id": shop["ozon_client_id"],
                "Api-Key": shop["ozon_api_key"],
                "Content-Type": "application/json"
            },
            json={},
            timeout=20
        )
        resp.raise_for_status()
        data = resp.json()
        return {"success": True, "warehouses": data.get("warehouses", [])}
    except Exception as e:
        return {"success": False, "error": str(e)}
