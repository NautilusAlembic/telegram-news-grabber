"""Entry point for running the application."""
import uvicorn
from app.config import WEB_HOST, WEB_PORT

if __name__ == "__main__":
    uvicorn.run(
        "app.main:app",
        host=WEB_HOST,
        port=WEB_PORT,
        reload=False,
        log_level="info",
    )
