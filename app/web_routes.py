import re
import secrets
from pathlib import Path
from urllib.parse import urlsplit

import httpx
from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import FileResponse


WEB_DIR = Path(__file__).parent / "web"
COOKIE = "cookmate_workspace"
WORKSPACE_PATTERN = re.compile(r"^[A-Za-z0-9_-]{32}$")
PATH_PATTERN = re.compile(r"^[a-z][a-z0-9-]*(?:/[a-z0-9-]+){0,2}$")
ALLOWED_ROOTS = {"pantry", "catalog", "recommendations", "recipes", "favorites", "shopping-list"}

router = APIRouter(include_in_schema=False)


def guest_workspace(request: Request) -> str | None:
    token = request.cookies.get(COOKIE, "")
    if WORKSPACE_PATTERN.fullmatch(token) and request.app.state.db.workspace_exists(token):
        return token
    return None


@router.get("/")
def home(request: Request):
    workspace = guest_workspace(request)
    response = FileResponse(WEB_DIR / "index.html", headers={"Cache-Control": "no-store"})
    if workspace is None:
        workspace = secrets.token_urlsafe(24)
        with request.app.state.db.connection(write=True) as conn:
            conn.execute("INSERT INTO workspaces(id) VALUES (?)", (workspace,))
        response.set_cookie(
            COOKIE, workspace, httponly=True, secure=request.app.state.settings.secure_cookie,
            samesite="lax", max_age=30 * 24 * 3600,
            path=request.scope.get("root_path") or "/",
        )
    return response


@router.api_route("/web/{path:path}", methods=["GET", "POST", "PATCH", "DELETE"])
async def web_api(path: str, request: Request):
    if not PATH_PATTERN.fullmatch(path) or path.split("/")[0] not in ALLOWED_ROOTS:
        raise HTTPException(404, "Маршрут не знайдено")

    workspace = guest_workspace(request)
    if workspace is None:
        raise HTTPException(401, "Оновіть сторінку CookMate")

    if request.method != "GET":
        url = urlsplit(str(request.url))
        origin = f"{url.scheme}://{url.netloc}"
        if request.headers.get("origin") != origin:
            raise HTTPException(403, "Запит з іншого сайту заборонено")

    body = await request.body()
    if len(body) > 128 * 1024:
        raise HTTPException(413, "Завеликий розмір запиту")

    headers = {
        "X-API-Key": request.app.state.settings.api_key,
        "X-CookMate-Workspace": workspace,
        "Content-Type": "application/json",
    }
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=request.app),
        base_url="http://cookmate.internal",
    ) as client:
        result = await client.request(
            request.method, f"/{path}",
            params=list(request.query_params.multi_items()), content=body, headers=headers,
        )
    response_headers = {}
    for name in ("content-type", "retry-after"):
        if name in result.headers:
            response_headers[name] = result.headers[name]
    return Response(
        content=result.content, status_code=result.status_code,
        headers=response_headers,
    )
