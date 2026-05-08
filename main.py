from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from config import BASE_DIR, NOTES_DIR
from routes_api import router as api_router
from routes_pages import router as pages_router

NOTES_DIR.mkdir(parents=True, exist_ok=True)


@asynccontextmanager
async def lifespan(app: FastAPI):
    from models import init_db
    init_db()
    yield


app = FastAPI(title="Personal Knowledge Base", lifespan=lifespan)

app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")

app.include_router(pages_router)
app.include_router(api_router)


if __name__ == "__main__":
    import webbrowser
    import uvicorn
    webbrowser.open("http://127.0.0.1:8000")
    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)
