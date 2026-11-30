# 餐厅排队叫号系统

## 项目整体架构

```text
restaurant-queue/
├── backend/                  # FastAPI 后端
│   └── docker-compose.yml    # Docker容器MySQL数据库镜像
├── frontend/                 # Vue 3 前端
└── README.md                 # 项目架构
```

前后端完全分离，backend/ 和 frontend/ 各自独立安装依赖、独立运行。开发时后端跑 uvicorn，前端跑 vite，通过 Vite 的 proxy 把 /api 转发到后端，避免 CORS 麻烦。

## 🐍 后端 backend/ 目录结构

```text
backend/
├── app/
│   ├── main.py                     # FastAPI 实例、路由挂载、中间件、lifespan
│   │
│   ├── api/
│   │   └── v1/
│   │       ├── router.py           # 聚合所有子路由，统一挂载到 /api/v1
│   │       ├── tickets.py          # 顾客端：取号（限流）、查询自己的票、大屏排队状态
│   │       ├── admin.py            # 员工端：登录、叫号、就餐入座、过号、改优先级、桌台列表与状态
│   │       ├── menu.py             # 菜单：顾客端公开查看；员工端增改菜品、上下架、调价
│   │       └── orders.py           # 点菜：顾客下单（限流）、查看订单；员工端查看订单、标记已上菜
│   │
│   ├── core/
│   │   ├── config.py               # Pydantic Settings，读取 .env（数据库 URL、JWT 密钥、限流阈值等）
│   │   ├── database.py             # SQLAlchemy 异步 engine、AsyncSessionLocal、get_db 依赖（DEBUG 时打印 SQL）
│   │   ├── security.py             # bcrypt 密码哈希、JWT 签发与解码
│   │   ├── dependencies.py         # get_current_user：校验 token，并确认账号存在且启用
│   │   └── ratelimit.py            # slowapi 限流器，按客户端 IP 计数
│   │
│   ├── models/                     # SQLAlchemy ORM 模型（数据库表定义）
│   │   ├── __init__.py
│   │   ├── base.py                 # SQLAlchemy 2.0 声明式基类
│   │   ├── ticket.py               # Ticket 模型（排队号、状态、桌型、优先级、活跃手机号生成列）
│   │   ├── ticket_counter.py       # TicketCounter 模型（每个桌型一行的排队号发号器）
│   │   ├── table.py                # Table 模型（桌台号、桌型、状态、容纳人数、当前占用排队号）
│   │   ├── user.py                 # User 模型（员工账号）
│   │   ├── menu_item.py            # MenuItem 模型（菜名、分类、单价、是否可点、排序）
│   │   ├── order.py                # Order 模型（所属票、桌台、状态、总金额、幂等键）
│   │   └── order_item.py           # OrderItem 模型（菜名与单价快照、数量）
│   │
│   ├── schemas/                    # Pydantic 模型（请求/响应契约）
│   │   ├── __init__.py
│   │   ├── ticket.py               # TicketCreate、TicketResponse、QueueStatusResponse、TicketStatusResponse、PriorityUpdate
│   │   ├── table.py                # TableBase、TableCreate、TableUpdate
│   │   ├── user.py                 # UserLogin、TokenResponse
│   │   ├── menu.py                 # MenuItemCreate、MenuItemUpdate
│   │   └── order.py                # OrderLine、OrderCreate
│   │
│   ├── services/                   # 业务逻辑层：状态校验、价格计算、事务的提交与回滚
│   │   ├── __init__.py
│   │   ├── ticket_service.py       # 取号、叫号（SKIP LOCKED）、入座、过号、改优先级、大屏数据
│   │   ├── table_service.py        # 桌台状态流转（occupied → cleaning → free）
│   │   ├── auth_service.py         # 员工登录校验、签发 token
│   │   ├── menu_service.py         # 菜单增改、上下架、调价
│   │   └── order_service.py        # 下单校验、服务端计价、幂等、员工订单列表、标记已上菜
│   │
│   └── repositories/               # 数据访问层：只查询和更新，不 commit、不做业务判断
│       ├── __init__.py
│       ├── ticket_repository.py    # 票的查询、条件更新、排队号计数器（行锁）
│       ├── table_repository.py     # 桌台查询、条件更新、按排队号查占用桌台
│       ├── menu_repository.py      # 菜品查询（顾客/员工视图）、批量查询、更新
│       └── order_repository.py     # 订单与订单项的新增、查询、状态条件更新
│
├── alembic/                        # 数据库迁移（env.py 从 settings 读取连接串）
│   ├── versions/                   # init_schema、add_ticket_counters、add_menu_and_orders
│   ├── env.py
│   └── script.py.mako
├── tests/                          # pytest 测试，使用 MySQL 独立库 queue_test
├── alembic.ini
├── pyproject.toml
├── requirements.txt
├── .env
└── .env.example
```

## 架构数据流

```text
Client Request
     │
     ▼
API Routes (tickets.py / admin.py)   ← 只做 HTTP 解析、参数校验、调用 Service
     │
     ▼
Services (ticket_service.py)          ← 核心业务逻辑：名额控制、状态校验、原子操作
     │
     ▼
Repositories (ticket_repository.py)   ← 数据库查询封装，不包含业务判断
     │
     ▼
Models / Database (SQLAlchemy + MySQL)
```

## 🖖 前端 frontend/ 目录结构

```text
frontend/
├── src/
│   ├── main.js                     # 应用入口，挂载 Pinia、Router
│   ├── App.vue
│   │
│   ├── api/                        # 接口调用层，每个模块一个文件
│   │   ├── http.js                 # Axios 实例，baseURL、拦截器（自动带 JWT）
│   │   ├── ticket.js               # 取号、查询排队状态
│   │   └── admin.js                # 叫号、标记就餐/过号、桌台管理
│   │
│   ├── views/                      # 页面级组件
│   │   ├── customer/
│   │   │   ├── TakeNumber.vue      # 取号页（选桌型 → 显示排队号）
│   │   │   └── QueueStatus.vue     # 排队状态查询页
│   │   ├── screen/
│   │   │   └── CallScreen.vue      # 叫号大屏
│   │   └── admin/
│   │       ├── Login.vue           # 员工登录
│   │       └── Dashboard.vue       # 叫号操作台 + 桌台状态管理
│   │
│   ├── components/                 # 可复用组件
│   │   ├── TicketCard.vue
│   │   ├── TableStatusBadge.vue
│   │   └── PageHeader.vue
│   │
│   ├── router/
│   │   └── index.js                # 路由定义 + 导航守卫（员工端未登录跳 Login）
│   │
│   ├── stores/                     # Pinia 状态管理
│   │   ├── auth.js                 # 员工登录态、JWT 存取
│   │   └── queue.js                # 大屏轮询数据、当前叫号状态
│   │
│   ├── composables/                # 组合式函数
│   │   └── useQueuePolling.js      # 大屏轮询逻辑（可配置间隔、自动清理定时器）
│   │
│   └── assets/
│       └── styles/
│           └── main.css
│
├── vite.config.js                  # 配置 /api 代理到后端
├── package.json
└── index.html
```

## 前端的关键约定

- **api/ 与页面分离**：views/ 不直接写 axios 调用，而是 import api/ticket.js 中的函数。这样接口路径变更时只改一个地方。
- **views/customer/ 和 views/admin/ 分目录**：顾客端页面和员工端页面物理隔离，路由守卫也容易按目录规则区分权限。
- **大屏轮询逻辑抽到 composables/**：CallScreen.vue 只需要调用 useQueuePolling()，定时器管理和清理逻辑被封装，页面代码保持干净。
- **Pinia 只放真正跨页面共享的状态**：auth 存登录态和 token，queue 存大屏的当前叫号和等待列表。取号页的临时表单不需要进 store。

## 🔗 前后端交互约定

| 约定项 | 具体做法 |
| --- | --- |
| API 前缀 | 后端所有接口挂在 `/api/v1/` 下，Vite proxy 把 `/api` 转发到 `http://localhost:8000` |
| 认证方式 | 员工登录后签发 JWT，前端存 localStorage（或 httpOnly Cookie），`api/http.js` 的拦截器自动加 `Authorization: Bearer <token>` |
| 顾客端接口 | `POST /api/v1/tickets`、`GET /api/v1/tickets/{ticket_no}?phone=手机号`（排队号与手机号必须同时匹配，否则返回与“不存在”相同的 404）、`GET /api/v1/queue/status`——无需登录 |
| 员工端接口 | `POST /api/v1/admin/call-next`、`POST /api/v1/admin/tickets/{ticket_no}/seated`、`POST /api/v1/admin/tickets/{ticket_no}/skip`、`PATCH /api/v1/admin/tickets/{ticket_no}/priority`（设置 VIP / 普通，仅等待中的票可改）、`GET /api/v1/admin/tables`——需要 JWT |
| 大屏刷新 | 前端 useQueuePolling 每 3～5 秒调用一次 `GET /api/v1/queue/status`，用轮询而非 WebSocket，降低实现复杂度，面试时也可以讲"为什么先选轮询、什么情况下才需要 WebSocket" |
