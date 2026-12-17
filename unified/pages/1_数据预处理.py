"""功能页 1：数据预处理（原 HS_clexcel 的 app.py 流程）。"""
from __future__ import annotations

import sys
from pathlib import Path

UNIFIED_DIR = Path(__file__).resolve().parents[1]
if str(UNIFIED_DIR) not in sys.path:
    sys.path.insert(0, str(UNIFIED_DIR))

import streamlit as st

from core.auth import require_login
from core.jobs import PipelineError, run_preprocess

XLSX_MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"

st.set_page_config(
    page_title="数据预处理",
    layout="wide",
    initial_sidebar_state="expanded",
)
require_login()

st.title("数据预处理")
st.caption("上传月报和员工信息，生成供考勤统计使用的原始数据文件。")


def _show_logs(logs: str) -> None:
    if logs:
        with st.expander("查看处理日志"):
            st.code(logs[-20000:], language="text")


def _render_saved_result() -> None:
    saved = st.session_state.get("last_preprocess")
    if not saved:
        return
    result_path = Path(saved.get("path", ""))
    if not result_path.is_file():
        st.session_state.pop("last_preprocess", None)
        st.warning("上一次预处理结果已过期，请重新处理。")
        return

    st.subheader("处理结果")
    st.success(f"预处理完成：{result_path.name}")
    st.download_button(
        label=f"下载 {result_path.name}",
        data=result_path.read_bytes(),
        file_name=result_path.name,
        mime=XLSX_MIME,
        key=f"download_preprocess_{saved.get('job_id', '')}",
    )
    st.info(
        "下一步：进入左侧「考勤统计」页，选择「使用上一步预处理结果」继续。"
        "如果原始数据需要人工核对、修正，请先下载修正后，再在考勤统计页上传修正版。"
    )
    _show_logs(saved.get("logs", ""))


report_file = st.file_uploader(
    "选择需要处理的月报文件（.xlsx）",
    type=["xlsx"],
    key="preprocess_report_file",
    help="系统导出的月度打卡报表，需保持原始表结构。",
)
employee_file = st.file_uploader(
    "选择员工信息文件（.xlsx，需包含 姓名 / 员工ID / 部门 列）",
    type=["xlsx"],
    key="preprocess_employee_file",
)

if st.button(
    "开始预处理",
    type="primary",
    disabled=not (report_file and employee_file),
):
    with st.spinner("正在预处理，请稍候..."):
        try:
            result = run_preprocess(
                report_file.name,
                report_file.getvalue(),
                employee_file.name,
                employee_file.getvalue(),
            )
        except PipelineError as exc:
            st.error(f"预处理失败：{exc}")
            _show_logs(exc.logs)
        except Exception as exc:  # noqa: BLE001 - 页面上展示失败原因
            st.error(f"预处理失败：{exc}")
        else:
            output = result.outputs[0]
            st.session_state["last_preprocess"] = {
                "job_id": result.job_id,
                "path": str(output.path),
                "logs": result.logs,
            }
            st.rerun()

_render_saved_result()
