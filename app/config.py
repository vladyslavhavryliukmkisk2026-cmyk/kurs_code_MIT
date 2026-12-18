import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    api_key: str
    database: Path
    mealdb_key: str = "1"
    rate_limit: int = 120
    secure_cookie: bool = False

    @classmethod
    def from_env(cls) -> "Settings":
        api_key = os.environ.get("COOKMATE_API_KEY", "").strip()
        if not api_key:
            raise RuntimeError("COOKMATE_API_KEY має бути заданий у середовищі")
        rate_limit = int(os.environ.get("COOKMATE_RATE_LIMIT", "120"))
        if rate_limit < 1:
            raise ValueError("COOKMATE_RATE_LIMIT має бути додатним")
        return cls(
            api_key=api_key,
            database=Path(os.environ.get("COOKMATE_DATABASE", "data/cookmate.sqlite3")),
            mealdb_key=os.environ.get("THEMEALDB_API_KEY", "1").strip() or "1",
            rate_limit=rate_limit,
            secure_cookie=os.environ.get("COOKMATE_SECURE_COOKIE", "false").lower()
            in {"1", "true", "yes"},
        )
