# 统一版考勤数据处理系统

一个 Streamlit 多页应用，包含两个独立功能页，业务逻辑分别来自原 `HS_clexcel` 和 `HS_kqxt`。

## 目录结构

```
unified/
├─ app.py                      入口：登录 + 首页
├─ pages/
│  ├─ 1_数据预处理.py           月报 + 员工信息 → 原始数据.xlsx
│  └─ 2_考勤统计.py             原始数据 → 打卡数据汇总统计.xlsx 等
├─ core/
│  ├─ auth.py                  登录认证（环境变量 / Streamlit secrets）
│  └─ jobs.py                  任务目录隔离、子进程调用、过期清理
├─ pipeline/preprocess/
│  ├─ 新01.py                  来自 HS_clexcel/modules
│  └─ 新02.py                  来自 HS_clexcel/modules
└─ work/                       运行时生成的任务目录（已 gitignore）
```

考勤统计的六个脚本仍在仓库根目录 `modules/`（`1分割.py`、`2时间预处理.py`、`3分列时间.py`、`4全班.py`、`66.py`、`6.py`）。运行时会把它们复制到每个任务目录中再执行，因此脚本里的 `../temp_files/` 相对路径只指向本次任务的目录，多人并发时不会串文件。

## 本地运行

```bash
pip install -r requirements.txt
streamlit run unified/app.py
```

两个功能在左侧菜单中切换。预处理成功后，考勤统计页会自动出现「使用上一步预处理结果」选项，无需下载、改名、再上传；如果数据需要人工修正，仍可下载修正后选择「上传新文件」。

### 本地冒烟测试（不启动界面）

```bash
python unified/tools/smoke_test.py "月报.xlsx路径" "员工信息.xlsx路径"
```

该脚本直接调用统一版的预处理与考勤统计任务，打印每一步日志和输出文件路径，可用来确认脚本依赖与数据格式正常。

## 账号配置

默认**不允许**使用演示密码：没有配置 `APP_PASSWORD` 或 `APP_PASSWORD_HASH` 时，登录页会直接提示配置方法并拒绝登录，避免部署时漏配环境变量导致任何人都能用已知密码进入。Streamlit secrets 文件格式错误时也会显示配置错误，而不会回退到默认密码。

支持两种配置方式：

1. **环境变量**（Render、Railway、Koyeb 等 PaaS 推荐）：
   - `APP_USERNAME`
   - `APP_PASSWORD`（明文）
2. **Streamlit secrets**（Streamlit Community Cloud 推荐）：在部署平台 Secrets 中填：

   ```toml
   APP_USERNAME = "admin"
   APP_PASSWORD = "请换成强密码"
   ```

也可以使用哈希密码，避免在平台里保存明文：

```bash
python -c "import sys; sys.path.insert(0, 'unified'); from core.auth import hash_password; print(hash_password('你的密码'))"
```

把输出填到 `APP_PASSWORD_HASH`，同时不要再设置 `APP_PASSWORD`。密码哈希使用 PBKDF2-SHA256（20 万次迭代）。

仅本地试用时，可以设置 `ALLOW_DEFAULT_LOGIN=1` 临时启用演示账号 `admin / admin123`；公网部署不要设置它。

本地开发可以在仓库根目录建 `.streamlit/secrets.toml`（已在 `.gitignore` 中忽略）。修改账号配置后需要重启应用。

## 处理与存储

- 上传限制：目前只接受 `.xlsx`。上传的月报、员工信息、原始数据都重新写入任务目录，不使用用户提供的文件名拼路径。
- 任务隔离：每次预处理/考勤统计生成一个 `unified/work/<32位任务ID>/` 目录；考勤统计会把脚本复制到该目录的 `modules/` 下执行。不同用户的任务相互独立。
- 结果保留：默认 24 小时，可用环境变量 `UNIFIED_JOB_TTL_HOURS` 调整；可用 `UNIFIED_WORK_DIR` 指定任务根目录。清理只处理 32 位任务 ID 目录，并跳过正在运行的任务。
- 脚本超时：每个处理脚本默认 600 秒超时，可用 `UNIFIED_SCRIPT_TIMEOUT_SECONDS` 调整；超时后该任务失败并清理目录。
- 预处理成功判定：只有两步脚本都以退出码 0 完成且生成结果文件才会显示成功；脚本内部异常会返回非 0 退出码。
- **不需要数据库**：核心流程只做 Excel 文件转换，结果通过页面直接下载；用户/任务状态放在 Streamlit session 中。旧版 SQLite 里的仪表盘、员工、规则数据没有迁移进来。
- 旧版 `modules/auth.py` 的「自动登录绕过」已删除；旧入口 `app.py` 在切换前也会走真实登录表单。旧版仍有默认 `admin/admin123` 和旧密码哈希机制，建议新系统验证后停用旧应用。
- 根目录 `requirements.txt` 已精简为 `streamlit`、`pandas`、`openpyxl`；FastAPI/Vue 旧版后台的依赖在 `api_requirements.txt` 中，不影响统一版。

## 部署方案

### 方案 A：阿里云轻量应用服务器自托管（中国大陆稳定访问推荐）

用仓库自带的 Docker 配置部署到阿里云香港或中国大陆的轻量应用服务器 / ECS，Caddy 自动申请 HTTPS 证书并反向代理，绑定自己的域名：

```bash
git clone -b unified https://github.com/xinrenleiZZY/HS_kqxt.git
cd HS_kqxt
cp .env.example .env    # 填 DOMAIN、APP_USERNAME、APP_PASSWORD
sudo docker compose up -d --build
```

- 香港节点：无需 ICP 备案，中国大陆可访问。
- 中国大陆节点：需要先完成 ICP 备案，国内访问最快。
- 详细步骤、安全组端口、证书排错见 [`deploy/README.md`](../deploy/README.md)。
- 需要一台服务器（2C2G 起步）；完全不想运维服务器时，仍可使用下面的 Render 或 Streamlit Cloud，但它们在境外，中国大陆访问不保证稳定。

### 方案 B：Render（能绑定自己的域名，不需要买服务器，但位于境外）

仓库根目录的 `render.yaml` 已改成合法的 Render Blueprint：

```yaml
services:
  - type: web
    name: hs-kqxt-unified
    runtime: python
    plan: free
    buildCommand: pip install -r requirements.txt
    startCommand: streamlit run unified/app.py --server.port $PORT --server.address 0.0.0.0 --server.headless true
    envVars:
      - key: PYTHON_VERSION
        value: "3.11.9"
      - key: APP_USERNAME
        sync: false
      - key: APP_PASSWORD
        sync: false
```

步骤：

1. 把合并后的代码推到 GitHub。
2. Render 控制台 → New → Blueprint（或 New → Web Service 手动填写上面的 Build / Start 命令）→ 连接仓库。
3. 在服务 Environment 中填 `APP_USERNAME`、`APP_PASSWORD`。
4. 部署完成后，Settings → Custom Domains 添加域名；按 Render 给出的值到阿里云解析添加 CNAME（一般指向 `<服务名>.onrender.com`）。根域名按 Render 控制台提示配置，或使用 `www` 子域名。
5. Render 自动签发 HTTPS 证书。免费套餐闲置一段时间会休眠，首次访问需要等待启动。

注意：Render 免费套餐没有持久磁盘，但统一版不依赖持久磁盘（下载结果在任务保留期内有效）；如果以后加数据库，请用外部 PostgreSQL（Neon、Supabase、阿里云 RDS），不要用 SQLite。Render 为境外区域，域名解析过去一般不需要 ICP 备案；如果以后改为中国大陆服务器则需要备案。

### 方案 C：Streamlit Community Cloud（位于境外，仅建议临时测试）

1. 新建应用，选择分支（例如 `unified`），Main file path 填 `unified/app.py`。
2. 在 **Advanced settings** 里把 Python 版本选为 **3.11**。这一步很关键：Streamlit Cloud 新应用默认可能使用 Python 3.14，而 `requirements.txt` 里的 `streamlit==1.28.2` / `pandas==2.2.2` 没有 3.14 预编译包，会退回到源码编译；Pillow 10.4.0 在 3.14 上会因缺少 zlib 编译失败，表现为部署很慢或 “taking longer than normal”。Render 已固定 3.11.9，Dockerfile 也使用 Python 3.11。
3. 在 Streamlit Cloud 的 Secrets 中配置 `APP_USERNAME` / `APP_PASSWORD`；未配置密码时登录页会拒绝登录。
4. 社区版应用只能使用 `*.streamlit.app` 地址，不能直接绑定自定义域名。
5. 旧 `hskqxt` 应用继续使用 `master` 分支；推送到 `unified` 分支不会触发它重新部署。新应用部署成功后，确认无误再停用旧应用。

### 方案 D：Vercel 相关方案（说明）

**Vercel 不能直接运行这个合并版**：Streamlit 是常驻 Python 进程 + WebSocket 应用，Vercel 的静态托管 / Serverless 函数不适合承载它。Vercel 路线属于另一种架构，可选：

| 方案 | 做法 | 需要补的工作 | 评价 |
| --- | --- | --- | --- |
| Vercel 全栈（Vue + FastAPI） | 前端 `frontend-vue` 部署 Vercel；`api_server.py` 作为 Vercel Python Function；域名绑 Vercel | 补齐员工/规则/文件/报表接口；登录鉴权；Neon/Supabase 数据库；Vercel Blob/OSS 存文件；把 Excel 六步脚本改成 import 调用、处理临时目录和超时 | 可绑域名，但改造量最大 |
| Vercel 前端 + Render 后端 | Vue 前端放 Vercel，FastAPI 后端放 Render | 仍需补齐 FastAPI 后台与 Vue 的联调；域名可绑 Vercel | 比全 Serverless 稳妥，但要维护两套部署 |
| 当前 Streamlit 合并版放 Render | 本 README 方案 A | 无 | **当前最省事，能绑域名** |

若坚持 Vercel 全栈，需要注意的实际限制：函数请求体大小有限（默认约 4.5 MB，大 Excel 需改为客户端直传对象存储）、执行有超时、`/tmp` 不持久、pandas/openpyxl 会增加函数包体积。现有 `frontend-vue` 和 `api_server.py` 目前仍是半成品（多处演示数据、接口不匹配），不是改一个部署配置就能上线。

## 访问域名

- **阿里云域名 + Render/其他境外 PaaS**：在阿里云「云解析 DNS」中按平台提示配置 CNAME/A 记录；一般不需要 ICP 备案。
- **阿里云域名 + Vercel**：Vercel 项目 → Settings → Domains 添加域名，再到阿里云解析按 Vercel 提示配置；TLS 由 Vercel 自动签发。
- **阿里云域名 + Streamlit Cloud**：不支持直接绑定，需要自托管或使用 Render 等支持自定义域名的平台。
- **阿里云域名 + 中国大陆服务器**：需要 ICP 备案；香港/新加坡等境外区域不需要。
