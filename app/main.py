import asyncio
import logging
from pathlib import Path

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse

from app.config import TELEGRAM_API_ID, TELEGRAM_API_HASH

APP_DIR = Path(__file__).resolve().parent
from app.database import init_db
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
app.include_router(router)
app.mount("/static", StaticFiles(directory=str(APP_DIR / "static")), name="static")

templates = Jinja2Templates(directory=str(APP_DIR / "templates"))


@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    return templates.TemplateResponse(request, "index.html")
