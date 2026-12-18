import subprocess
from pathlib import Path

from fastapi import APIRouter


router = APIRouter(tags=["Службові"])


def git_version() -> str:
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=Path(__file__).resolve().parents[2],
            text=True,
            stderr=subprocess.DEVNULL,
            timeout=3,
        ).strip()
    except (OSError, subprocess.SubprocessError):
        return "unknown"


@router.get("/health", summary="Стан сервісу")
def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/version", summary="Версія застосунку")
def version() -> dict[str, str]:
    return {"version": "1.0.0", "git": git_version()}


@router.get("/info", summary="Відомості про автора")
def info() -> dict[str, str]:
    return {"name": "Гаврилюк Владислав Михайлович", "group": "КІСК-11"}
