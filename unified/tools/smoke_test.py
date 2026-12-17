"""本地冒烟测试：不启动 Streamlit，直接用两份 Excel 跑通完整业务链。

用法：
    python unified/tools/smoke_test.py <月报.xlsx> <员工信息.xlsx>
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

UNIFIED_DIR = Path(__file__).resolve().parents[1]
if str(UNIFIED_DIR) not in sys.path:
    sys.path.insert(0, str(UNIFIED_DIR))

from core.jobs import PipelineError, run_attendance, run_preprocess  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="跑通 数据预处理 → 考勤统计 的冒烟测试")
    parser.add_argument("report", help="原始月报 .xlsx 路径")
    parser.add_argument("employee", help="员工信息 .xlsx 路径（含 姓名/员工ID/部门 列）")
    args = parser.parse_args()

    report = Path(args.report)
    employee = Path(args.employee)
    for label, path in (("月报", report), ("员工信息", employee)):
        if not path.is_file():
            print(f"找不到{label}文件：{path}")
            return 2

    try:
        print("== 第 1 步：数据预处理 ==")
        pre = run_preprocess(
            report.name, report.read_bytes(), employee.name, employee.read_bytes()
        )
        print(pre.logs)
        print(f"预处理任务目录：{pre.job_id}")
        for output in pre.outputs:
            print(f"  [OK] {output.name} -> {output.path}")

        print("\n== 第 2 步：考勤统计（直接使用上一步结果） ==")
        attendance = run_attendance(pre.outputs[0].name, pre.outputs[0].path.read_bytes())
        print(attendance.logs)
        print(f"考勤统计任务目录：{attendance.job_id}")
        for output in attendance.outputs:
            print(f"  [OK] {output.name} -> {output.path}")
    except PipelineError as exc:
        print(f"\n[FAIL] {exc}")
        if exc.logs:
            print("---- 处理日志 ----")
            print(exc.logs)
        return 1

    print("\n全流程成功。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
