# 自托管部署（阿里云轻量应用服务器 / ECS，中国大陆或香港）

Streamlit Community Cloud 和 Vercel 都在境外，中国大陆访问的速度和稳定性无法保证。要稳定地从中国大陆访问并使用自己的域名，需要一台自己的服务器。最省事的做法是阿里云**轻量应用服务器**：

| 位置 | 备案 | 说明 |
| --- | --- | --- |
| 中国香港 | 不需要 ICP 备案 | 中国大陆可访问，延迟通常比美国低很多；推荐先用这个 |
| 中国大陆（如杭州/上海/北京） | 需要 ICP 备案 | 国内访问最快；需要先完成阿里云 ICP 备案（通常 1–2 周） |

建议配置：**2 核 2G** 起步，处理较大 Excel 或多人同时使用建议 **2 核 4G**；系统选 Ubuntu 22.04/24.04；安全组放行 TCP `22`（SSH）、`80`、`443`，**不要**对公网放行 `8501`。

## 部署步骤

### 1. 域名解析

在阿里云「云解析 DNS」给域名添加 A 记录，指向服务器的公网 IP（例如 `kqxt.example.com` -> `1.2.3.4`）。等解析生效后再启动 HTTPS，Caddy 才能签发证书。

### 2. 登录服务器并安装 Docker

```bash
ssh root@你的服务器公网IP

# Ubuntu：安装 Docker Engine 和 Compose v2
sudo apt-get update
sudo apt-get install -y git docker.io docker-compose-v2
sudo systemctl enable --now docker
```

如果发行版仓库里没有 `docker-compose-v2`，可用 Docker 官方脚本安装 Docker Engine + Compose v2（国内访问官方脚本慢时，按阿里云容器镜像/安装文档配置镜像源）：

```bash
curl -fsSL https://get.docker.com | sudo sh
```

确认：

```bash
docker --version
docker compose version
```

### 3. 获取代码

```bash
sudo apt-get install -y git
git clone -b unified https://github.com/xinrenleiZZY/HS_kqxt.git
cd HS_kqxt
```

如果服务器上访问 GitHub 很慢，可以在本地把仓库打包上传（`scp`/阿里云控制台文件上传），保证目录结构和 `unified/`、`modules/` 完整即可。

### 4. 配置账号和域名

```bash
cp .env.example .env
nano .env
```

至少修改：

```ini
DOMAIN=kqxt.example.com
APP_USERNAME=admin
APP_PASSWORD=换成一个强密码
```

- `APP_PASSWORD` 为必填；未配置密码时应用会拒绝登录（安全策略）。
- 不要把 `ALLOW_DEFAULT_LOGIN` 设为 1（那是本地演示用的）。
- `.env` 已在 `.gitignore` 中，不会被提交；也可以只设置 `APP_PASSWORD_HASH`。

### 5. 启动

```bash
sudo docker compose up -d --build
sudo docker compose logs -f app
```

第一次构建需要安装 Streamlit/pandas/openpyxl，约几分钟。启动后访问：

```text
https://kqxt.example.com/
```

Caddy 会自动申请 Let's Encrypt 证书并反向代理到应用，支持 WebSocket。检查状态：

```bash
curl -I https://kqxt.example.com/
curl https://kqxt.example.com/_stcore/health
```

应返回 `{"status":"ok"}`。登录后应看到「考勤数据系统」和两个页面「数据预处理」「考勤统计」。

### 6. 更新代码

```bash
cd HS_kqxt
git pull
sudo docker compose up -d --build
```

## 常见问题

- **Caddy 申请证书失败**：确认域名 A 记录已生效、安全组放行 80/443、`docker compose logs caddy` 中没有 DNS/TLS 错误；中国大陆服务器需要先完成 ICP 备案才能正常通过 80/443 对外提供网站。
- **中国大陆服务器 80/443 打不开**：检查是否已完成 ICP 备案（阿里云大陆节点未备案会被限制 Web 访问）；香港服务器不需要备案。
- **忘记密码/改密码**：修改 `.env` 中的 `APP_PASSWORD`，然后 `sudo docker compose up -d` 重新创建容器；应用读取新的环境变量。
- **处理大文件时内存不足**：升级到 4G 内存，或减少同时处理的任务。
- **数据存储**：统一版不使用数据库，上传和结果文件只在容器内的 `unified/work/` 临时保存（默认 24 小时），下载由用户完成；容器重建后临时文件会清空，这符合当前业务流。若以后要员工管理/历史查询，再接阿里云 RDS PostgreSQL 或外部 PostgreSQL。
- **不希望运维服务器**：Streamlit Cloud 免运维但在境外；阿里云函数计算 FC / SAE 也能跑自定义容器并绑定域名（需要额外配置，通常仍需备案和一定费用），可以之后再评估。

## 与 Streamlit Cloud / Vercel 的关系

- 以上部署完全绕过 Streamlit Community Cloud 和 Vercel，不依赖境外平台；使用的域名可以是你在阿里云买的任何域名。
- Streamlit Cloud 上的 `*.streamlit.app` 可以继续作为临时测试入口；确认自托管稳定后再决定是否停用。
