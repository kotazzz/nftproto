from fastapi import FastAPI, Query
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from pathlib import Path
from typing import Optional
import os
from dotenv import load_dotenv

from database import db

load_dotenv()

# Получаем ADMIN_ID из переменных окружения
ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))

app = FastAPI()

# Настройка CORS для Telegram WebApp
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Подключение статических файлов
static_path = Path(__file__).parent / "static"
app.mount("/static", StaticFiles(directory=str(static_path)), name="static")


@app.get("/")
async def root():
    """Главная страница - веб-приложение для Telegram"""
    html_file = Path(__file__).parent / "templates" / "index.html"
    return FileResponse(html_file)


@app.get("/api/health")
async def health():
    """Проверка работоспособности API"""
    return {"status": "ok", "message": "NFT Proto API is running"}


@app.get("/api/gifts")
async def get_gifts():
    """Получить подарки админа (витрина)"""
    try:
        # Всегда возвращаем подарки админа
        gifts = db.get_user_gifts(ADMIN_ID)
        
        print(f"API: Loading gifts for ADMIN_ID={ADMIN_ID}, found {len(gifts)} gifts")
        
        return JSONResponse(content={
            "success": True,
            "gifts": gifts,
            "total": len(gifts)
        })
    except Exception as e:
        print(f"Error in get_gifts: {e}")
        import traceback
        traceback.print_exc()
        return JSONResponse(
            status_code=500,
            content={"success": False, "error": str(e)}
        )


@app.get("/api/gift/{gift_id}")
async def get_gift_detail(gift_id: int, user_id: Optional[int] = Query(None)):
    """Получить детальную информацию о подарке (только из профиля админа)"""
    try:
        # Всегда получаем подарки админа
        gifts = db.get_user_gifts(ADMIN_ID)
        gift = next((g for g in gifts if g["id"] == gift_id), None)
        
        if not gift:
            return JSONResponse(
                status_code=404,
                content={"success": False, "error": "Gift not found"}
            )
        
        return JSONResponse(content={"success": True, "gift": gift})
    except Exception as e:
        print(f"Error in get_gift_detail: {e}")
        return JSONResponse(
            status_code=500,
            content={"success": False, "error": str(e)}
        )


@app.get("/api/profile")
async def get_profile():
    """Получить профиль администратора"""
    try:
        profile = db.get_user_profile(ADMIN_ID)
        
        if not profile:
            # Возвращаем профиль по умолчанию
            return JSONResponse(content={
                "success": True,
                "profile": {
                    "username": None,
                    "first_name": "NFT Gift Collection",
                    "avatar_url": None
                }
            })
        
        return JSONResponse(content={
            "success": True,
            "profile": {
                "username": profile.get("username"),
                "first_name": profile.get("first_name", "NFT Gift Collection"),
                "avatar_url": profile.get("avatar_url")
            }
        })
    except Exception as e:
        print(f"Error in get_profile: {e}")
        return JSONResponse(
            status_code=500,
            content={"success": False, "error": str(e)}
        )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=8000
    )
