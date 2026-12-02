# 餐厅排队叫号点菜系统

顾客在微信内扫码取号、查看排队进度、入座后扫码点菜；员工在电脑上叫号、入座、过号、管理桌台、菜单和订单；店内大屏实时显示叫号。

## 功能概览

| 角色 | 功能 |
| --- | --- |
| 顾客（手机 H5，微信内打开） | 选择就餐人数并取号；凭排队号 + 手机号查看进度；入座后浏览菜单（带图片）、下单、查看订单 |
| 员工（电脑浏览器） | 登录；叫号（VIP 优先）；入座（选择空闲桌台）；过号；设置 VIP；桌台开始清理 / 清理完成；菜品增改、上下架、调价、上传图片；订单列表与标记已上菜；新增桌台 |
| 大屏（公开，全屏） | 深色背景，当前叫号大字显示，接下来的等待号码，每 3 秒刷新 |

第一阶段明确不做：结账与支付、库存限量、顾客取消订单、按日重置排队号、操作审计。

## 技术栈

- **后端**：Python 3.14、FastAPI、SQLAlchemy 2.0（异步）、aiomysql、MySQL 8、Alembic、Pydantic v2、PyJWT、bcrypt、slowapi（限流）、pytest

- **前端**：Vue 3（`<script setup>`）、Vite 5、Vue Router、Pinia、Axios，纯 JavaScript，手写样式（未使用 UI 组件库）

## 项目结构

```text
restaurant-queue/
├── backend/                        # FastAPI 后端
│   ├── app/
│   │   ├── main.py                 # 应用入口：挂载路由、限流异常处理、静态图片目录
│   │   ├── api/v1/                 # 路由层：只做 HTTP 解析与参数校验
│   │   │   ├── router.py           # 聚合子路由，统一挂载到 /api/v1
│   │   │   ├── tickets.py          # 顾客：取号（限流）、查询自己的票、大屏排队状态
│   │   │   ├── admin.py            # 员工：登录、叫号、入座、过号、VIP、桌台
│   │   │   ├── menu.py             # 菜单：顾客公开查看；员工增改、上下架、上传图片
│   │   │   └── orders.py           # 点菜：顾客下单（限流）、查看订单；员工订单列表、标记已上菜
│   │   ├── services/               # 业务层：状态校验、服务端计价、幂等、事务提交与回滚
│   │   ├── repositories/           # 数据访问层：只查询和条件更新，不 commit、不做业务判断
│   │   ├── models/                 # SQLAlchemy ORM 模型
│   │   ├── schemas/                # Pydantic 请求/响应模型
│   │   └── core/
│   │       ├── config.py           # 配置（读取 .env）：数据库、JWT、限流阈值、上传目录与大小
│   │       ├── database.py         # 异步 engine 与 get_db（DEBUG 时打印 SQL）
│   │       ├── security.py         # bcrypt 哈希、JWT 签发与解码
│   │       ├── dependencies.py     # get_current_user：校验 token 且账号必须存在、启用
│   │       ├── ratelimit.py        # slowapi 限流器（按客户端 IP）
│   │       └── uploads.py          # 菜品图片校验（按文件头识别格式）与保存
│   ├── alembic/                    # 数据库迁移（env.py 从 settings 读取连接串）
│   ├── tests/                      # pytest，使用 MySQL 独立库 queue_test
│   ├── uploads/                    # 上传的菜品图片（运行时生成，不入库）
│   ├── docker-compose.yml          # 本地 MySQL 8
│   ├── pyproject.toml
│   └── .env.example
└── frontend/                       # Vue 3 前端
    ├── src/
    │   ├── api/                    # 接口调用层，页面不直接写 axios
    │   ├── views/customer/         # 顾客端：取号、排队进度、点菜、我的订单
    │   ├── views/screen/           # 大屏
    │   ├── views/admin/            # 员工端：登录、操作台、订单、菜单管理
    │   ├── components/             # AppToast、TableStatusBadge、PageHeader
    │   ├── stores/                 # Pinia：auth（员工登录态）、queue（大屏数据）
    │   ├── composables/            # useQueuePolling：轮询，切后台暂停、回前台恢复
    │   ├── router/                 # 路由；/admin/* 需要登录
    │   └── utils/                  # toast（轻提示）、uuid（幂等键）
    ├── vite.config.js              # 开发时把 /api 代理到 localhost:8000，host: true 允许局域网访问
    └── package.json
```

## 快速开始

### 1. 数据库

```bash
cd backend
docker compose up -d            # 启动本地 MySQL 8（端口 3306）
```

### 2. 后端

```bash
cd backend
cp .env.example .env            # 修改 DATABASE_URL、JWT_SECRET_KEY
uv sync
uv run alembic upgrade head     # 执行数据库迁移
uv run uvicorn app.main:app --host 127.0.0.1 --port 8000
```

`.env` 中必填项：`DATABASE_URL`（需要 `mysql+aiomysql://` 异步驱动）、`JWT_SECRET_KEY`。生产环境 `DEBUG=false`，并使用新生成的随机密钥。

> 目前没有员工账号的初始化脚本。第一个员工账号需要直接写入 `users` 表，密码字段存 bcrypt 哈希（可用 `app.core.security.get_password_hash` 生成）。

### 3. 前端

```bash
cd frontend
npm install
npm run dev -- --port 5173      # 手机访问：http://<电脑局域网IP>:5173/take
```

### 4. 页面地址

| 页面 | 地址 |
| --- | --- |
| 取号 | `/take` |
| 排队进度 | `/status` |
| 点菜（入座后） | `/menu` |
| 我的订单 | `/orders` |
| 大屏 | `/screen` |
| 员工登录 | `/admin/login` |
| 员工操作台 | `/admin` |
| 员工订单 | `/admin/orders` |
| 菜单管理 | `/admin/menu` |

## 测试

```bash
cd backend
uv run pytest                   # 全部测试，约 1 分钟
uv run pytest tests/test_services.py::test_concurrent_call_next_gives_distinct_tickets   # 单个用例
uv run ruff check app tests alembic
```

测试连接本机 MySQL 的独立库 `queue_test`，每个用例会重建其中的表，不影响业务库。当前共 107 个测试，覆盖认证、服务层、HTTP 接口、并发叫号与取号、幂等下单、限流、菜单与订单、桌台、图片上传。

> 在 Windows 上如果 `uv run` 无法启动子命令，可以直接调用虚拟环境：`.venv\Scripts\python.exe -m pytest`。

## 关键设计

#### 并发与一致性

- **叫号**：`SELECT ... FOR UPDATE SKIP LOCKED` 锁定队首一行，多个员工同时叫号各拿不同的票。依赖 `idx_queue_pick` 复合索引，否则 MySQL 会锁住所有候选行。

- **排队号**：每个桌型一行的 `ticket_counters` 发号器，取号时行锁自增，同桌型串行、号码不重。插入计数器行用 `INSERT ... ON DUPLICATE KEY UPDATE`，没有用 `INSERT IGNORE`（会在并发下死锁）。

- **同一手机号只能有一张活跃票**：生成列 `active_phone`（仅等待中 / 已叫号时有值）加唯一索引，由数据库保证，不依赖应用层先查后插。

- **入座**：票 `called → seated` 与桌台 `free → occupied` 在同一事务内完成，任一步失败整体回滚。

- **条件更新**：所有状态变更的 `WHERE` 都带上原状态，`rowcount` 为 0 即说明状态已被他人改变。

#### 幂等与计价

- 下单必须带客户端生成的 `client_request_id`（UUID），唯一索引保证重复提交只产生一张订单；同一编号被其他票使用返回 409。

- 金额由服务端按数据库价格计算，客户端传入的价格被忽略；`Decimal` 存储金额。

- 订单项保存菜名与单价快照，改菜单不影响历史订单。

#### 安全

- 顾客接口（查询、下单、查看订单）要求排队号与手机号同时匹配，不匹配与“不存在”返回相同的 404，防止枚举。

- 员工接口每次请求都查库确认账号存在且启用，禁用后旧 token 立即失效。

- 登录失败统一返回“账号或密码错误”，不存在的账号也会做一次哈希校验，减少通过响应时间探测账号的可能。

- 取号、下单接口按 IP 限流（默认取号 30 次/分钟、下单 60 次/分钟，可在 `.env` 调整），超限返回 429。

- 图片上传按文件头判断真实格式，只接受 JPG / PNG / WebP，单张不超过 2MB，文件名由服务端生成。

#### 前端

- 大屏与员工页面轮询，`useQueuePolling` 在页面切后台时暂停、回到前台立即刷新、卸载时清理定时器。

- 下单幂等键由 `crypto.getRandomValues` 生成。`crypto.randomUUID` 只在 HTTPS 或 localhost 可用，手机通过局域网 `http://IP` 访问时会不存在。

- 购物车存 localStorage，切后台或刷新不丢失；购物车变化时作废上一次的幂等键。

## 接口清单

所有接口挂在 `/api/v1` 下。

**顾客（无需登录）**

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| POST | `/tickets` | 取号（限流） |
| GET | `/tickets/{ticket_no}?phone=` | 查询自己的票 |
| GET | `/queue/status` | 大屏数据：正在叫的号、等待列表 |
| GET | `/menu` | 可点的菜品（含图片地址） |
| POST | `/tickets/{ticket_no}/orders?phone=` | 下单（限流，需带 `client_request_id`） |
| GET | `/tickets/{ticket_no}/orders?phone=` | 查看自己的订单 |

**员工（需要 JWT）**

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| POST | `/admin/login` | 表单登录，返回 token（12 小时有效） |
| POST | `/admin/call-next?table_type=` | 叫下一位（VIP 优先） |
| POST | `/admin/tickets/{ticket_no}/seated` | 入座，请求体 `{"table_id": n}` |
| POST | `/admin/tickets/{ticket_no}/skip` | 过号（仅等待中） |
| PATCH | `/admin/tickets/{ticket_no}/priority` | 设置 VIP / 普通（仅等待中） |
| GET | `/admin/tables` | 桌台列表 |
| POST | `/admin/tables` | 新增桌台 |
| PATCH | `/admin/tables/{table_id}/status` | 桌台流转：occupied → cleaning → free |
| GET | `/admin/menu` | 全部菜品（含下架） |
| POST | `/admin/menu` | 新增菜品 |
| PATCH | `/admin/menu/{item_id}` | 修改名称、分类、价格、排序、上下架 |
| POST | `/admin/menu/{item_id}/image` | 上传或替换菜品图片（multipart） |
| GET | `/admin/orders?status=` | 订单列表，附带排队号与桌号 |
| PATCH | `/admin/orders/{order_id}/status` | 标记已上菜 |

图片访问路径为 `/api/uploads/menu/<文件名>`，开发时由 Vite 代理，线上由 Nginx 转发。

## 数据库迁移

| 版本 | 内容 |
| --- | --- |
| init_schema | 初始表结构：用户、桌台、票（含活跃手机号生成列与唯一索引、叫号复合索引） |
| add_ticket_counters | 排队号发号器 |
| add_menu_and_orders | 菜单、订单、订单项 |
| add_menu_image_url | 菜品图片路径 |

## 部署要点（计划）

- 服务器在国内，需要完成 ICP 备案，并配置 HTTPS 域名。

- Nginx 同域部署：`/` 返回前端构建产物（`npm run build` 的 `dist/`，路由用 history 模式，配置 `try_files $uri /index.html`），`/api/` 反向代理到 uvicorn（只监听 127.0.0.1）。

- uvicorn 需要带 `--proxy-headers`，并且只信任本机 Nginx，否则限流会按 Nginx 的 IP 计算。

- 多 worker 部署时，限流存储需要从内存改为 Redis（`redis` 依赖已安装）。

- 数据库每天备份，至少保留 7 天。