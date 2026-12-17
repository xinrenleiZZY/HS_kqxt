"""功能页 2：考勤统计（原 HS_kqxt 的 Excel 处理流程）。"""
from __future__ import annotations

import sys
from pathlib import Path

UNIFIED_DIR = Path(__file__).resolve().parents[1]
if str(UNIFIED_DIR) not in sys.path:
    sys.path.insert(0, str(UNIFIED_DIR))

import streamlit as st

from core.auth import require_login
from core.jobs import PipelineError, preprocess_result_path, run_attendance

USE_PREPROCESSED = "使用上一步预处理结果"
UPLOAD_FILE = "上传新文件"


def _mime_for(filename: str) -> str:
    suffix = Path(filename).suffix.lower()
    if suffix == ".csv":
        return "text/csv"
    if suffix == ".xls":
        return "application/vnd.ms-excel"
    return "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


st.set_page_config(
    page_title="考勤统计",
    layout="wide",
    initial_sidebar_state="expanded",
)
require_login()

st.title("考勤统计")
st.caption(
    "上传预处理后的原始数据（或使用上一步结果），生成打卡数据汇总统计等结果文件。"
)


def _show_logs(logs: str) -> None:
    if logs:
        with st.expander("查看处理日志"):
            st.code(logs[-20000:], language="text")


def _render_saved_result() -> None:
    saved = st.session_state.get("last_attendance")
    if not saved:
        return
    existing = [
        item
        for item in saved.get("outputs", [])
        if Path(item.get("path", "")).is_file()
    ]
    if not existing:
        st.session_state.pop("last_attendance", None)
        st.warning("上一次考勤统计结果已过期，请重新处理。")
        return

    st.subheader("处理结果")
    st.success(f"考勤统计完成，共生成 {len(existing)} 个文件，可分别下载：")
    for item in existing:
        result_path = Path(item["path"])
        size_kb = result_path.stat().st_size / 1024
        st.download_button(
            label=f"下载 {item['name']}（{size_kb:.1f} KB）",
            data=result_path.read_bytes(),
            file_name=item["name"],
            mime=_mime_for(item["name"]),
            key=f"download_attendance_{saved.get('job_id', '')}_{item['name']}",
        )
    st.info(
        "主要结果文件为「打卡数据汇总统计.xlsx」和「全班次处理后的打卡数据.xlsx」；"
        "其余文件为中间产物，可按需下载核对。"
    )
    _show_logs(saved.get("logs", ""))


saved_preprocess = st.session_state.get("last_preprocess")
preprocess_path = None
if saved_preprocess:
    preprocess_path = preprocess_result_path(saved_preprocess.get("job_id", ""))
    if preprocess_path is None:
        st.session_state.pop("last_preprocess", None)
        st.warning("上一次预处理结果已过期，请重新预处理，或直接上传原始数据文件。")

source_options = [UPLOAD_FILE]
if preprocess_path is not None:
    source_options.insert(0, USE_PREPROCESSED)

if st.session_state.get("attendance_source_choice") not in source_options:
    st.session_state["attendance_source_choice"] = source_options[0]

choice = st.radio(
    "选择数据来源",
    source_options,
    horizontal=True,
    key="attendance_source_choice",
)

uploaded_file = None
if choice == UPLOAD_FILE:
    st.caption(
        "上传预处理生成的 `原始数据.xlsx`（如做过人工修正，请上传修正后的版本）。"
    )
    uploaded_file = st.file_uploader(
        "选择原始数据文件（.xlsx）",
        type=["xlsx"],
        key="attendance_upload_file",
    )
else:
    st.info("将使用上一步「数据预处理」生成的结果文件：原始数据.xlsx")
    st.caption(
        "注意：直接使用上一步结果不会包含人工修正。若需要修正，请先下载文件、修正后改用「上传新文件」。"
    )

can_run = (
    (choice == USE_PREPROCESSED and preprocess_path is not None)
    or (choice == UPLOAD_FILE and uploaded_file is not None)
)

if st.button("开始考勤统计", type="primary", disabled=not can_run):
    source_bytes = None
    source_name = ""
    if choice == USE_PREPROCESSED:
        if preprocess_path is None:
            st.error("上一步预处理结果已不存在，请重新预处理或上传文件。")
        else:
            source_name = preprocess_path.name
            source_bytes = preprocess_path.read_bytes()
    else:
        if uploaded_file is None:
            st.error("请先上传原始数据文件。")
        else:
            source_name = uploaded_file.name
            source_bytes = uploaded_file.getvalue()

    if source_bytes is not None:
        with st.spinner("正在处理考勤数据，请稍候..."):
            try:
                result = run_attendance(source_name, source_bytes)
            except PipelineError as exc:
                st.error(f"考勤统计失败：{exc}")
                _show_logs(exc.logs)
            except Exception as exc:  # noqa: BLE001
                st.error(f"考勤统计失败：{exc}")
            else:
                st.session_state["last_attendance"] = {
                    "job_id": result.job_id,
                    "outputs": [
                        {"name": output.name, "path": str(output.path)}
                        for output in result.outputs
                    ],
                    "logs": result.logs,
                }
                st.rerun()

_render_saved_result()
