import asyncio
import logging
import secrets
from pathlib import Path

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Form, Depends
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse, RedirectResponse
from starlette.middleware.sessions import SessionMiddleware
from sqlalchemy import select

from app.config import TELEGRAM_API_ID, TELEGRAM_API_HASH

APP_DIR = Path(__file__).resolve().parent

from app.database import init_db, async_session
from app.models import AdminUser
from app.routes import router
from app.grabber import grabber_loop, stop_grabber

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

grabber_task: asyncio.Task | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global grabber_task

    await init_db()
    logger.info("Database initialized")

    if TELEGRAM_API_ID and TELEGRAM_API_HASH:
        grabber_task = asyncio.create_task(grabber_loop())
        logger.info("Grabber background task started")
    else:
        logger.warning(
            "TELEGRAM_API_ID / TELEGRAM_API_HASH not set. "
            "Grabber will not start automatically."
        )

    yield

    stop_grabber()
    if grabber_task:
        grabber_task.cancel()
        try:
            await grabber_task
        except asyncio.CancelledError:
            pass
    logger.info("Shutdown complete")


app = FastAPI(title="Telegram News Grabber", lifespan=lifespan)
app.add_middleware(SessionMiddleware, secret_key=secrets.token_hex(32))
app.include_router(router)
app.mount("/static", StaticFiles(directory=str(APP_DIR / "static")), name="static")

templates = Jinja2Templates(directory=str(APP_DIR / "templates"))


def is_authenticated(request: Request) -> bool:
    return request.session.get("user_id") is not None


@app.get("/login", response_class=HTMLResponse)
async def login_page(request: Request):
    if is_authenticated(request):
        return RedirectResponse("/", status_code=302)
    return templates.TemplateResponse(request, "login.html", {"error": None})


@app.post("/login")
async def login(request: Request, username: str = Form(), password: str = Form()):
    async with async_session() as session:
        result = await session.execute(
            select(AdminUser).where(AdminUser.username == username)
        )
        user = result.scalar_one_or_none()

        if user and user.check_password(password):
            request.session["user_id"] = user.id
            request.session["username"] = user.username
            return RedirectResponse("/", status_code=302)

    return templates.TemplateResponse(
        request, "login.html", {"error": "Неверный логин или пароль"}
    )


@app.get("/logout")
async def logout(request: Request):
    request.session.clear()
    return RedirectResponse("/login", status_code=302)


@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    if not is_authenticated(request):
        return RedirectResponse("/login", status_code=302)
    return templates.TemplateResponse(
        request, "index.html", {"username": request.session.get("username", "")}
    )


@app.get("/settings", response_class=HTMLResponse)
async def settings_page(request: Request):
    if not is_authenticated(request):
        return RedirectResponse("/login", status_code=302)
    return templates.TemplateResponse(
        request, "settings.html",
        {"username": request.session.get("username", ""), "message": None, "error": None},
    )


@app.post("/settings")
async def update_settings(
    request: Request,
    new_username: str = Form(),
    new_password: str = Form(),
    confirm_password: str = Form(),
):
    if not is_authenticated(request):
        return RedirectResponse("/login", status_code=302)

    user_id = request.session.get("user_id")

    if not new_username.strip():
        return templates.TemplateResponse(
            request, "settings.html",
            {"username": request.session.get("username", ""), "message": None, "error": "Логин не может быть пустым"},
        )

    if new_password and new_password != confirm_password:
        return templates.TemplateResponse(
            request, "settings.html",
            {"username": request.session.get("username", ""), "message": None, "error": "Пароли не совпадают"},
        )

    async with async_session() as session:
        result = await session.execute(
            select(AdminUser).where(AdminUser.id == user_id)
        )
        user = result.scalar_one_or_none()
        if not user:
            return RedirectResponse("/login", status_code=302)

        user.username = new_username.strip()
        if new_password:
            user.set_password(new_password)

        await session.commit()
        request.session["username"] = user.username

    return templates.TemplateResponse(
        request, "settings.html",
        {"username": user.username, "message": "Настройки сохранены", "error": None},
    )
