项目整体架构：
restaurant-queue/
├── backend/                  # FastAPI 后端
├── frontend/                 # Vue 3 前端
├── docker-compose.yml        # MySQL / Redis 本地开发环境（可选）
└── README.md
前后端完全分离，backend/ 和 frontend/ 各自独立安装依赖、独立运行。开发时后端跑 uvicorn，前端跑 vite，通过 Vite 的 proxy 把 /api 转发到后端，避免 CORS 麻烦。
🐍后端 backend/ 目录结构：
backend/
├── app/
│   ├── main.py                     # FastAPI 实例、路由挂载、中间件、lifespan
│   │
│   ├── api/
│   │   └── v1/
│   │       ├── router.py           # 聚合所有子路由，统一挂载到 /api/v1
│   │       ├── tickets.py          # 顾客端：取号、查询排队状态
│   │       └── admin.py            # 员工端：叫号、标记就餐/过号、桌台管理
│   │
│   ├── core/
│   │   ├── config.py               # Pydantic Settings，读取 .env（数据库 URL、JWT 密钥等）
│   │   ├── database.py             # SQLAlchemy engine、SessionLocal、get_db 依赖
│   │   ├── security.py             # JWT 签发/校验、密码哈希
│   │   └── dependencies.py         # 复用的 FastAPI 依赖（get_db、get_current_user 等）
│   │
│   ├── models/                     # SQLAlchemy ORM 模型（数据库表定义）
│   │   ├── __init__.py
│   │   ├── ticket.py               # Ticket 模型（排队号、状态、桌型、优先级等）
│   │   ├── table.py                # Table 模型（桌台号、桌型、状态）
│   │   └── user.py                 # User 模型（员工账号，用于 JWT 登录）
│   │
│   ├── schemas/                    # Pydantic 模型（请求/响应契约）
│   │   ├── __init__.py
│   │   ├── ticket.py               # TicketCreate、TicketResponse、QueueStatusResponse
│   │   ├── table.py                # TableResponse、TableUpdate
│   │   └── user.py                 # UserLogin、TokenResponse
│   │
│   ├── services/                   # 核心业务逻辑层（面试讲述的重点就在这里）
│   │   ├── __init__.py
│   │   ├── ticket_service.py       # 取号、叫号（原子条件更新）、状态流转校验
│   │   ├── table_service.py        # 桌台状态流转（空闲→占用→待清理→空闲）
│   │   └── auth_service.py         # 登录验证、令牌签发
│   │
│   ├── repositories/               # 数据访问层（封装 SQLAlchemy 查询，隔离数据库细节）
│   │   ├── __init__.py
│   │   ├── ticket_repository.py    # get_next_waiting_ticket、update_ticket_status 等
│   │   └── table_repository.py
│   │
│   └── utils/                      # 纯工具函数，不依赖数据库或框架
│       └── ticket_no.py            # 生成排队号（如 A001、B002）
│
├── alembic/                        # 数据库迁移（可选，但推荐）
│   ├── versions/
│   └── env.py
├── alembic.ini
├── requirements.txt
├── .env
└── .env.example
架构数据流：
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
🖖 前端 frontend/ 目录结构：
frontend/
├── src/
│   ├── main.ts                     # 应用入口，挂载 Pinia、Router
│   ├── App.vue
│   │
│   ├── api/                        # 接口调用层，每个模块一个文件
│   │   ├── http.ts                 # Axios 实例，baseURL、拦截器（自动带 JWT）
│   │   ├── ticket.ts               # 取号、查询排队状态
│   │   └── admin.ts                # 叫号、标记就餐/过号、桌台管理
│   │
│   ├── views/                      # 页面级组件（一个路由对应一个文件或文件夹）
│   │   ├── customer/
│   │   │   ├── TakeNumber.vue      # 取号页（选桌型 → 显示排队号）
│   │   │   └── QueueStatus.vue     # 排队状态查询页
│   │   ├── screen/
│   │   │   └── CallScreen.vue      # 叫号大屏（展示当前叫号 + 等待列表）
│   │   └── admin/
│   │       ├── Login.vue           # 员工登录
│   │       └── Dashboard.vue       # 叫号操作台 + 桌台状态管理
│   │
│   ├── components/                 # 可复用组件
│   │   ├── TicketCard.vue          # 排队号卡片（大屏和状态页共用）
│   │   ├── TableStatusBadge.vue    # 桌台状态徽章
│   │   └── PageHeader.vue
│   │
│   ├── router/
│   │   └── index.ts                # 路由定义 + 导航守卫（员工端未登录跳转 Login）
│   │
│   ├── stores/                     # Pinia 状态管理
│   │   ├── auth.ts                 # 员工登录态、JWT 存取
│   │   └── queue.ts                # 大屏轮询数据、当前叫号状态
│   │
│   ├── composables/                # 组合式函数（逻辑复用）
│   │   └── useQueuePolling.ts      # 大屏轮询逻辑（可配置间隔、自动清理定时器）
│   │
│   └── assets/
│       └── styles/
│           └── main.css
│
├── vite.config.ts                  # 配置 /api 代理到后端
├── package.json
└── index.html
前端的关键约定：
api/ 与页面分离：views/ 不直接写 axios 调用，而是 import api/ticket.ts 中的函数。这样接口路径变更时只改一个地方。
views/customer/ 和 views/admin/ 分目录：顾客端页面和员工端页面物理隔离，路由守卫也容易按目录规则区分权限。
大屏轮询逻辑抽到 composables/：CallScreen.vue 只需要调用 useQueuePolling()，定时器管理和清理逻辑被封装，页面代码保持干净。
Pinia 只放真正跨页面共享的状态：auth 存登录态和 token，queue 存大屏的当前叫号和等待列表。取号页的临时表单不需要进 store。
🔗 前后端交互约定
约定项	具体做法
API 前缀	后端所有接口挂在 /api/v1/ 下，Vite proxy 把 /api 转发到 http://localhost:8000
认证方式	员工登录后签发 JWT，前端存 localStorage（或 httpOnly Cookie），api/http.ts 的拦截器自动加 Authorization: Bearer <token>
顾客端接口	POST /api/v1/tickets、GET /api/v1/tickets/{id}、GET /api/v1/queue/status——无需登录
员工端接口	POST /api/v1/admin/call-next、POST /api/v1/admin/tickets/{id}/seated、POST /api/v1/admin/tickets/{id}/skip、GET /api/v1/admin/tables——需要 JWT
大屏刷新	前端 useQueuePolling 每 3～5 秒调用一次 GET /api/v1/queue/status，用轮询而非 WebSocket，降低实现复杂度，面试时也可以讲"为什么先选轮询、什么情况下才需要 WebSocket"
🗓️ 技术栈确认后的开发顺序
阶段	内容	工具
第 1 周	后端：models/ + schemas/ + 取号/查询接口；前端：TakeNumber.vue + QueueStatus.vue 跑通	AI 生成模型和页面骨架，你写 ticket_service.py 的取号逻辑
第 2 周	后端：叫号并发控制（原子条件更新）+ 状态流转校验；前端：Dashboard.vue 叫号操作台	你亲手写 call-next 的 SQL 条件更新和状态校验函数
第 3 周	前端：CallScreen.vue 大屏 + useQueuePolling.js 轮询；前后端联调；部署	AI 生成大屏页面和轮询骨架，你调轮询间隔和清理逻辑
第 4 周	停止加功能，准备面试讲述（重点：叫号并发、状态机约束、轮询 vs WebSocket 的选择），投递	AI 模拟追问
这个技术栈组合（Python + FastAPI + Vue 3 + MySQL + JavaScript）本身就是招聘 JD 里高频出现的写法，不需要为了“看起来更专业”去硬上 TypeScript。把 ticket_service.py 里的叫号原子更新和状态流转校验写清楚、讲明白，比前端用什么语言更能决定这个项目在面试中的分量。