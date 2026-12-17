"""把两个 Excel 处理流程封装成独立任务。

每个任务使用 ``unified/work/<uuid>/`` 独立目录，避免多人同时使用时固定文件名
（原始文件.xlsx、月报_xin01_1.xlsx 等）互相覆盖。任务目录默认保留 24 小时。
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import time
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Sequence

UNIFIED_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = UNIFIED_DIR.parent
PREPROCESS_SOURCE_DIR = UNIFIED_DIR / "pipeline" / "preprocess"
ATTENDANCE_SOURCE_DIR = REPO_ROOT / "modules"
WORK_ROOT = Path(os.getenv("UNIFIED_WORK_DIR", str(UNIFIED_DIR / "work")))

PREPROCESS_SCRIPTS = ("新01.py", "新02.py")
ATTENDANCE_SCRIPTS = (
    "1分割.py",
    "2时间预处理.py",
    "3分列时间.py",
    "4全班.py",
    "66.py",
    "6.py",
)
ATTENDANCE_PRIMARY_OUTPUTS = (
    "打卡数据汇总统计.xlsx",
    "全班次处理后的打卡数据.xlsx",
    "员工打卡记录_带补贴时长.xlsx",
)
JOB_ID_RE = re.compile(r"^[0-9a-f]{32}$")
JOB_TTL_HOURS = float(os.getenv("UNIFIED_JOB_TTL_HOURS", "24"))


class PipelineError(RuntimeError):
    """处理脚本失败。``logs`` 保存已收集的命令输出，便于页面展示。"""

    def __init__(self, message: str, logs: str = ""):
        super().__init__(message)
        self.logs = logs


@dataclass
class JobOutput:
    name: str
    path: Path


@dataclass
class JobResult:
    job_id: str
    outputs: List[JobOutput]
    logs: str = ""


def _ensure_work_root() -> None:
    WORK_ROOT.mkdir(parents=True, exist_ok=True)


def _create_job_dir() -> tuple[str, Path]:
    _ensure_work_root()
    job_id = uuid.uuid4().hex
    job_dir = WORK_ROOT / job_id
    job_dir.mkdir()
    return job_id, job_dir


def get_job_dir(job_id: str) -> Optional[Path]:
    """根据任务 ID 取任务目录（只接受 32 位十六进制 ID，避免路径穿越）。"""
    if not isinstance(job_id, str) or not JOB_ID_RE.match(job_id):
        return None
    job_dir = WORK_ROOT / job_id
    return job_dir if job_dir.is_dir() else None


def cleanup_old_jobs(max_age_hours: float = JOB_TTL_HOURS) -> None:
    """清理超过保留期的任务目录；仍在任务中的目录不会被误删。"""
    if not WORK_ROOT.is_dir():
        return
    cutoff = time.time() - max_age_hours * 3600
    for child in WORK_ROOT.iterdir():
        try:
            if child.is_dir() and child.stat().st_mtime < cutoff:
                shutil.rmtree(child, ignore_errors=True)
        except OSError:
            continue


def _require_xlsx(filename: str) -> None:
    if Path(filename).suffix.lower() != ".xlsx":
        raise PipelineError("目前只支持 .xlsx 文件，请先将 Excel 另存为 .xlsx 后重试。")


def _run_command(
    command: Sequence[str],
    cwd: Path,
    logs: List[str],
    label: str,
) -> None:
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"
    logs.append("$ " + " ".join(str(part) for part in command))
    process = subprocess.run(
        list(command),
        cwd=str(cwd),
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if process.stdout:
        logs.append(process.stdout.rstrip())
    if process.stderr:
        logs.append(process.stderr.rstrip())
    logs.append(f"[{label}] 退出码: {process.returncode}")
    if process.returncode != 0:
        raise PipelineError(
            f"{label} 执行失败（退出码 {process.returncode}），请查看处理日志。",
            "\n".join(logs),
        )


def run_preprocess(
    report_name: str,
    report_bytes: bytes,
    employee_name: str,
    employee_bytes: bytes,
) -> JobResult:
    """执行 HS_clexcel 的两步预处理，返回 ``原始数据.xlsx``。"""
    _require_xlsx(report_name)
    _require_xlsx(employee_name)
    cleanup_old_jobs()

    job_id, job_dir = _create_job_dir()
    logs: List[str] = []
    input_dir = job_dir / "input"
    input_dir.mkdir()
    report_path = input_dir / "月报.xlsx"
    employee_path = input_dir / "员工信息.xlsx"
    report_path.write_bytes(report_bytes)
    employee_path.write_bytes(employee_bytes)

    intermediate_path = job_dir / "处理月报.xlsx"
    final_path = job_dir / "原始数据.xlsx"

    try:
        _run_command(
            [
                sys.executable,
                str(PREPROCESS_SOURCE_DIR / "新01.py"),
                str(report_path),
                str(employee_path),
                "",
                str(intermediate_path),
            ],
            job_dir,
            logs,
            "新01.py",
        )
        if not intermediate_path.is_file():
            raise PipelineError(
                "预处理第一步没有生成中间文件。请检查员工信息是否包含 "
                "姓名 / 员工ID / 部门 三列，以及月报是否为系统导出的原始格式。",
                "\n".join(logs),
            )
        _run_command(
            [
                sys.executable,
                str(PREPROCESS_SOURCE_DIR / "新02.py"),
                str(intermediate_path),
                str(final_path),
            ],
            job_dir,
            logs,
            "新02.py",
        )
        if not final_path.is_file():
            raise PipelineError(
                "预处理第二步没有生成结果文件，请查看处理日志。",
                "\n".join(logs),
            )
    except PipelineError:
        shutil.rmtree(job_dir, ignore_errors=True)
        raise
    except Exception as exc:  # noqa: BLE001 - 需要把日志和错误一起交给页面
        shutil.rmtree(job_dir, ignore_errors=True)
        raise PipelineError(f"预处理异常：{exc}", "\n".join(logs)) from exc

    return JobResult(
        job_id=job_id,
        outputs=[JobOutput("原始数据.xlsx", final_path)],
        logs="\n".join(logs),
    )


def preprocess_result_path(job_id: str) -> Optional[Path]:
    """取某次预处理生成的结果文件；不存在时返回 None。"""
    job_dir = get_job_dir(job_id)
    if job_dir is None:
        return None
    result_path = job_dir / "原始数据.xlsx"
    return result_path if result_path.is_file() else None


def _collect_attendance_outputs(temp_dir: Path) -> List[JobOutput]:
    outputs: List[JobOutput] = []
    for name in ATTENDANCE_PRIMARY_OUTPUTS:
        path = temp_dir / name
        if path.is_file():
            outputs.append(JobOutput(name, path))
    extras = sorted(
        path
        for path in temp_dir.iterdir()
        if path.is_file()
        and path.suffix.lower() in {".xlsx", ".xls", ".csv"}
        and path.name != "原始文件.xlsx"
        and path.name not in ATTENDANCE_PRIMARY_OUTPUTS
    )
    outputs.extend(JobOutput(path.name, path) for path in extras)
    return outputs


def run_attendance(source_name: str, source_bytes: bytes) -> JobResult:
    """执行 HS_kqxt 的六步考勤统计，返回生成的全部结果文件。"""
    _require_xlsx(source_name)
    cleanup_old_jobs()

    job_id, job_dir = _create_job_dir()
    logs: List[str] = []
    temp_dir = job_dir / "temp_files"
    modules_dir = job_dir / "modules"
    temp_dir.mkdir()
    modules_dir.mkdir()

    missing = [
        script
        for script in ATTENDANCE_SCRIPTS
        if not (ATTENDANCE_SOURCE_DIR / script).is_file()
    ]
    if missing:
        shutil.rmtree(job_dir, ignore_errors=True)
        raise PipelineError("缺少处理脚本：" + "、".join(missing))

    for script in ATTENDANCE_SCRIPTS:
        shutil.copy2(ATTENDANCE_SOURCE_DIR / script, modules_dir / script)

    # 脚本内使用 ``../temp_files/原始文件.xlsx`` 等相对路径。把脚本复制到
    # 任务目录后再执行，这些相对路径就只指向本任务的 temp_files，不会串数据。
    source_path = temp_dir / "原始文件.xlsx"
    source_path.write_bytes(source_bytes)

    try:
        for script in ATTENDANCE_SCRIPTS:
            _run_command(
                [sys.executable, str(modules_dir / script)],
                job_dir,
                logs,
                script,
            )
        final_path = temp_dir / "打卡数据汇总统计.xlsx"
        if not final_path.is_file():
            raise PipelineError(
                "处理完成但没有生成 打卡数据汇总统计.xlsx，请查看处理日志。",
                "\n".join(logs),
            )
    except PipelineError:
        shutil.rmtree(job_dir, ignore_errors=True)
        raise
    except Exception as exc:  # noqa: BLE001
        shutil.rmtree(job_dir, ignore_errors=True)
        raise PipelineError(f"考勤统计异常：{exc}", "\n".join(logs)) from exc

    return JobResult(
        job_id=job_id,
        outputs=_collect_attendance_outputs(temp_dir),
        logs="\n".join(logs),
    )
