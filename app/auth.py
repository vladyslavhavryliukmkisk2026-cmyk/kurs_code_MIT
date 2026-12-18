import hashlib
import secrets
import threading
import time
from collections import defaultdict, deque
from typing import Annotated

from fastapi import Depends, Header, HTTPException, Request, Security
from fastapi.security import APIKeyHeader


key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


class RateLimiter:
    def __init__(self, limit: int, window: float = 60.0):
        self.limit = limit
        self.window = window
        self.requests: dict[str, deque[float]] = defaultdict(deque)
        self.lock = threading.Lock()

    def check(self, key_id: str) -> None:
        now = time.monotonic()
        with self.lock:
            hits = self.requests[key_id]
            while hits and hits[0] <= now - self.window:
                hits.popleft()
            if len(hits) >= self.limit:
                retry = max(1, int(self.window - (now - hits[0])) + 1)
                raise HTTPException(
                    429, "Забагато запитів", headers={"Retry-After": str(retry)}
                )
            hits.append(now)


def authenticated_workspace(
    request: Request,
    key: Annotated[str | None, Security(key_header)],
    workspace: Annotated[str | None, Header(alias="X-CookMate-Workspace")] = None,
) -> str:
    expected = request.app.state.settings.api_key
    if not key or not secrets.compare_digest(key.encode(), expected.encode()):
        raise HTTPException(401, "Некоректний або відсутній API-ключ")
    key_id = hashlib.sha256(key.encode()).hexdigest()[:12]
    request.state.key_id = key_id
    request.app.state.limiter.check(key_id)
    workspace_id = workspace or "api"
    if not request.app.state.db.workspace_exists(workspace_id):
        raise HTTPException(404, "Робочий простір не знайдено")
    return workspace_id


Workspace = Annotated[str, Depends(authenticated_workspace)]
