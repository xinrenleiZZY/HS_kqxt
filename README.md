# 考勤数据系统（合并版）

把原来的两个 Streamlit 应用合并为一个系统、两个独立功能页：

| 功能页 | 原项目 | 作用 |
| --- | --- | --- |
| 数据预处理 | `HS_clexcel` | 上传月报 + 员工信息，生成标准化 `原始数据.xlsx` |
| 考勤统计 | `HS_kqxt` | 对原始数据做分割、时间预处理、分列、班次处理、夜班补贴、汇总，生成考勤结果 |

统一入口是 [`unified/app.py`](unified/app.py)。[`render.yaml`](render.yaml) 已指向这个入口；原根目录 [`app.py`](app.py) 保留作回退，旧的 Streamlit Cloud 应用仍在 `master` 分支运行、不受新分支影响；确认新版本稳定后，再把旧应用入口切到 `unified/app.py` 或停用旧应用。

```
HS_kqxt/
├─ unified/
│  ├─ app.py                     统一入口（登录 + 首页）
│  ├─ pages/1_数据预处理.py      功能页 1
│  ├─ pages/2_考勤统计.py        功能页 2
│  ├─ core/auth.py               登录认证
│  ├─ core/jobs.py               任务目录隔离 + 调用处理脚本
│  └─ pipeline/preprocess/       来自 HS_clexcel 的两个预处理脚本
├─ modules/                      考勤统计六步脚本（统一版运行时按任务复制）
├─ app.py                        旧版 Streamlit 入口（保留）
├─ requirements.txt              已精简为 streamlit / pandas / openpyxl
├─ Dockerfile + docker-compose.yml + deploy/   阿里云自托管部署（Caddy 自动 HTTPS）
├─ render.yaml                   Render 部署配置
└─ unified/README.md             使用、部署与 Vercel 方案详解
```

## 本地运行

```bash
pip install -r requirements.txt
streamlit run unified/app.py
```

浏览器打开 `http://localhost:8501`。需要先设置 `APP_USERNAME` / `APP_PASSWORD`；未配置密码时会拒绝登录。仅本地试用可设置 `ALLOW_DEFAULT_LOGIN=1` 临时使用演示账号 `admin / admin123`。详见 [unified/README.md](unified/README.md)。

## 部署怎么选

- **要中国大陆稳定访问 + 用自己的域名（推荐）**：部署到自己的阿里云轻量应用服务器 / ECS，使用仓库里的 [`Dockerfile`](Dockerfile)、[`docker-compose.yml`](docker-compose.yml) 和 [`deploy/README.md`](deploy/README.md)。香港节点无需 ICP 备案、中国大陆可访问；大陆节点需先做 ICP 备案，但国内访问最快。Caddy 自动申请 HTTPS 证书并反向代理，域名就是你在阿里云买的域名。
- **暂时不想买服务器**：用 **Render**（支持自定义域名，免费套餐会休眠），按仓库根目录 [`render.yaml`](render.yaml) 或 [unified/README.md](unified/README.md) 部署；但 Render 在境外，国内访问仍可能慢或不稳定，不适合作为“中国大陆稳定访问”的最终方案。
- **继续用 Streamlit Community Cloud**：入口 `unified/app.py`；社区版不能绑定自定义域名，且位于境外，中国大陆访问不稳定。新应用务必在 Advanced settings 选择 **Python 3.11**：Cloud 默认的 Python 3.14 会让旧版 `streamlit==1.28.2` / `pandas==2.2.2` 退回源码编译并因 Pillow 缺少 zlib 失败，表现为部署极慢或 “taking longer than normal”。
- **一定要用 Vercel**：Vercel 不能直接运行 Streamlit，且站点在境外。要走 Vercel 需把前端改为 Vue（[`frontend-vue/`](frontend-vue/) 已有半成品）、后端把 `api_server.py` 的 FastAPI 补齐并改成 Serverless 函数，同时接入外部数据库和对象存储；这是另一条改造路线，当前合并版不依赖它。

## 当前版本边界

- 核心流程（预处理 → 统计 → 下载）**不依赖数据库**；登录凭据来自环境变量 / secrets，未配置密码时拒绝登录，仅 `ALLOW_DEFAULT_LOGIN=1` 时允许本地演示账号。旧版里的仪表盘、员工管理、考勤规则页面只是前端演示数据，未参与 Excel 业务链，因此没有移植进统一版。后续需要员工管理、历史记录时可接外部 PostgreSQL。
- 每次处理在 `unified/work/<任务ID>/` 独立运行，默认保留 24 小时，避免多人互相覆盖固定文件名；清理只处理合法的任务 ID 目录并跳过运行中的任务。
- 上传文件仅支持 `.xlsx`；每个处理脚本默认 600 秒超时（`UNIFIED_SCRIPT_TIMEOUT_SECONDS` 可调）。
- 已修复旧版 `modules/auth.py` 中「未登录直接放行」的问题（旧版部署在切换入口前也会要求真实登录），但旧版仍保留默认 `admin/admin123` 和旧哈希机制，建议确认新版本后停用旧应用。
