# 🛒 OZON 跨境电商自动化平台

> 俄罗斯最大电商平台 OZON 的跨境卖家管理后台

## 功能模块

| 模块 | 功能 |
|------|------|
| 🏪 **店铺管理** | 添加/删除店铺，API 密钥配置，连接测试 |
| 📦 **商品管理** | 商品列表，同步 OZON 商品，添加/编辑/删除，库存管理 |
| 📋 **订单管理** | 订单列表，同步 OZON 订单，状态流转，利润计算 |
| 💰 **利润分析** | 成本录入，利润报表，日/周/月统计，汇总分析 |
| 💬 **客服中心** | 消息列表，回复客户，标记已读 |
| 🚚 **物流管理** | 运单录入，物流状态跟踪 |

## 技术栈

- **后端**: Python 3.9 + FastAPI (端口 8000)
- **数据库**: SQLite（本地开发）
- **前端**: 纯 HTML/CSS/JS，无框架依赖
- **API**: OZON Seller API v2

## 快速启动

### 1. 安装依赖

```bash
cd backend
pip install -r requirements.txt
```

### 2. 启动后端

```bash
cd backend
python3 -m uvicorn main:app --host 0.0.0.0 --port 8000
```

### 3. 启动前端

```bash
cd frontend
python3 -m http.server 3000
# 或用任意静态服务器
```

### 4. 访问

- 前端: http://localhost:3000
- 后端 API: http://localhost:8000
- API 文档: http://localhost:8000/redoc

## 项目结构

```
ozon-auto-platform/
├── backend/
│   ├── main.py          # FastAPI 主程序
│   ├── requirements.txt
│   └── data/
│       └── ozon.db      # SQLite 数据库
├── frontend/
│   └── index.html       # 前端页面
├── .env                 # 环境变量
└── README.md
```

## OZON API 配置

在店铺管理中添加店铺时，需要填写：
- **Client ID**: OZON 后台 → 个人中心 → API密钥
- **API Key**: OZON 后台 → 个人中心 → API密钥

## 注意事项

- 首次使用请先在「店铺管理」中添加店铺并测试连接
- 商品/订单同步需要先添加店铺
- 所有数据存储在本地 SQLite 数据库
- OZON API 请求需要网络连接（建议开启代理）
