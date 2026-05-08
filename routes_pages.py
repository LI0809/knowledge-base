from fastapi import APIRouter
from fastapi.responses import FileResponse
from config import BASE_DIR

router = APIRouter()


@router.get("/")
def index():
    return FileResponse(BASE_DIR / "templates" / "index.html")
