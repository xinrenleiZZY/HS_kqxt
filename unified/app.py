"""统一版考勤数据处理系统入口。

一个 Streamlit 应用、两个独立功能页：
- 数据预处理（原 HS_clexcel）
- 考勤统计（原 HS_kqxt）

启动方式：``streamlit run unified/app.py``
"""
from __future__ import annotations

import sys
from pathlib import Path

UNIFIED_DIR = Path(__file__).resolve().parent
if str(UNIFIED_DIR) not in sys.path:
    sys.path.insert(0, str(UNIFIED_DIR))

import streamlit as st

from core.auth import require_login

st.set_page_config(
    page_title="考勤数据系统",
    layout="wide",
    initial_sidebar_state="expanded",
)
require_login()

st.title("考勤数据系统")
st.caption("数据预处理 + 考勤统计，一个入口完成月度考勤处理。")

left, right = st.columns(2)
with left:
    st.subheader("1. 数据预处理")
    st.write(
        "上传**月报**和**员工信息**，生成供考勤统计使用的标准化原始数据。"
        "员工信息需包含 `姓名`、`员工ID`、`部门` 三列。"
    )
    st.markdown("在左侧菜单进入 **数据预处理** 开始操作。")
with right:
    st.subheader("2. 考勤统计")
    st.write(
        "对预处理后的原始数据进行分割、时间预处理、分列、班次处理、"
        "夜班补贴和汇总，生成打卡数据汇总统计等结果文件。"
    )
    st.markdown("在左侧菜单进入 **考勤统计** 开始操作。")

st.divider()
st.markdown(
    """
**使用流程**

1. 在「数据预处理」页上传月报和员工信息，下载 `原始数据.xlsx`。
2. 如原始数据需要人工核对、修正，请先下载修正后再上传修正版。
3. 进入「考勤统计」页，可直接选择「使用上一步预处理结果」，或上传修正后的文件。
4. 处理完成后下载 `打卡数据汇总统计.xlsx` 及其他结果文件。

**说明**

- 两个功能保留为独立页面；预处理生成的中间结果会自动提供给考勤统计页选择使用。
- 每次处理在独立任务目录中运行，不会和其他同时使用的人互相覆盖文件。
- 任务结果默认保留 24 小时，请及时下载。
"""
)

with st.expander("部署与账号说明"):
    st.markdown(
        """
- 登录账号通过环境变量或 Streamlit secrets 的 `APP_USERNAME`、`APP_PASSWORD`
  （或 `APP_PASSWORD_HASH`）配置；未配置密码时会拒绝登录。仅本地试用可设置
  `ALLOW_DEFAULT_LOGIN=1` 使用演示账号 `admin / admin123`。
- 核心流程不依赖数据库；如后续需要员工管理、历史记录等功能，建议接入外部
  PostgreSQL（如 Neon、Supabase、阿里云 RDS），不要依赖临时磁盘上的 SQLite。
- 部署方式与 Vercel 方案对比见 `unified/README.md` 和根目录 `README.md`。
"""
    )
