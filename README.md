# 考勤数据系统（合并版）

把原来的两个 Streamlit 应用合并为一个系统、两个独立功能页：

| 功能页 | 原项目 | 作用 |
| --- | --- | --- |
| 数据预处理 | `HS_clexcel` | 上传月报 + 员工信息，生成标准化 `原始数据.xlsx` |
| 考勤统计 | `HS_kqxt` | 对原始数据做分割、时间预处理、分列、班次处理、夜班补贴、汇总，生成考勤结果 |

统一入口是 [`unified/app.py`](unified/app.py)。原根目录 [`app.py`](app.py) 保留作回退，线上旧应用仍可继续访问；确认新版本稳定后，把部署入口切到 `unified/app.py` 即可。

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
├─ requirements.txt
├─ render.yaml                   Render 部署配置（已修正为合法 YAML）
└─ unified/README.md             使用、部署与 Vercel 方案详解
```

## 本地运行

```bash
pip install -r requirements.txt
streamlit run unified/app.py
```

浏览器打开 `http://localhost:8501`。默认演示账号 `admin / admin123`，部署到公网前请设置 `APP_USERNAME` / `APP_PASSWORD`（详见 [unified/README.md](unified/README.md)）。

## 部署怎么选

- **想绑自己的域名、又不想买服务器**：推荐 **Render**（支持自定义域名，免费套餐会休眠）。合并版是标准 Python/Streamlit 应用，可直接用仓库根目录的 [`render.yaml`](render.yaml) 或按 [unified/README.md](unified/README.md) 中的命令部署；域名在阿里云解析里按 Render 控制台给出的 DNS 记录配置即可。Render 是境外托管，一般不需要 ICP 备案。
- **继续用 Streamlit Community Cloud**：入口改为 `unified/app.py`，账号放到 Streamlit secrets；但社区版不能绑定自定义域名。
- **一定要用 Vercel**：Vercel 不能直接运行 Streamlit。Vercel 路线需要把前端改为 Vue（[`frontend-vue/`](frontend-vue/) 已有半成品）、后端把 `api_server.py` 的 FastAPI 补齐并改成 Serverless 函数，同时接入外部数据库（Neon / Supabase / 阿里云 RDS）和对象存储（Vercel Blob / 阿里云 OSS），Excel 处理也要改造成无状态调用。这是另一条改造路线，当前合并版不依赖它。具体方案对比见 [unified/README.md](unified/README.md)。

## 当前版本边界

- 核心流程（预处理 → 统计 → 下载）**不依赖数据库**；登录凭据来自环境变量 / secrets。旧版里的仪表盘、员工管理、考勤规则页面只是前端演示数据，未参与 Excel 业务链，因此没有移植进统一版。后续需要员工管理、历史记录时可接外部 PostgreSQL。
- 每次处理在 `unified/work/<任务ID>/` 独立运行，默认保留 24 小时，避免多人互相覆盖固定文件名。
- 上传文件仅支持 `.xlsx`。
- 已修复旧版 `modules/auth.py` 中「未登录直接放行」的问题（旧版部署在切换入口前也会要求真实登录）。
