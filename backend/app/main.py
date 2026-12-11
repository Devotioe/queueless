"""
main.py —— 整個後端的入口。

啟動指令（在 backend/ 資料夾裡、啟用 venv 之後）：
    uvicorn app.main:app --reload
意思是：「去 app/main.py 找一個叫 app 的變數，把它當成網站跑起來」，
--reload 代表你改了程式碼，伺服器會自動重新啟動。

啟動後打開 http://localhost:8000/docs 可以看到自動產生的 API 文件，還能直接在網頁上測試！
"""

import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.database import create_db_and_tables
from app.routers import admin, auth, preferences, store, student


@asynccontextmanager
async def lifespan(app: FastAPI):
    """伺服器啟動時先執行 yield 之前的程式（建立資料表），關閉時執行 yield 之後的程式。"""
    create_db_and_tables()
    yield


app = FastAPI(
    title="Queueless 政大午餐分流 API",
    description="像麥當勞一樣：線上預購和現場櫃台共用同一組取餐號碼，系統依號碼佇列估計等待時間（紅綠燈）；取餐後回饋「比預估早 / 晚幾分鐘」賺點數。",
    version="0.3.0",
    lifespan=lifespan,
)

# ---------------------------------------------------------------------------
# CORS（跨來源資源共用）
# 瀏覽器有個安全規則：網頁（例如 http://localhost:5173）預設不能呼叫
# 「不同網址」的 API（http://localhost:8000）。我們要明確告訴瀏覽器：這兩個前端是被允許的。
# 可以用環境變數 CORS_ORIGINS 覆蓋，多個網址用逗號分隔。
# ---------------------------------------------------------------------------
default_origins = (
    "http://localhost:5173,http://localhost:5174,http://localhost:5175,"
    "http://127.0.0.1:5173,http://127.0.0.1:5174,http://127.0.0.1:5175"
)
origins = [o.strip() for o in os.getenv("CORS_ORIGINS", default_origins).split(",") if o.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    # 用手機連同一個 Wi-Fi 的電腦 demo 時，前端網址會是區網 IP（192.168.x.x / 10.x.x.x / 172.16-31.x.x）
    allow_origin_regex=r"http://(192\.168\.\d+\.\d+|10\.\d+\.\d+\.\d+|172\.(1[6-9]|2\d|3[01])\.\d+\.\d+):517[345]",
    allow_methods=["*"],  # 允許 GET、POST、PATCH...
    allow_headers=["*"],
)

# 把學生端和店家端的 API 掛上來
app.include_router(student.router)
app.include_router(store.router)
app.include_router(auth.router)  # 註冊 / 登入 / 登出
app.include_router(preferences.router)  # 學生口味偏好（註冊小問卷）
app.include_router(admin.router)  # 管理端（只有管理員）


@app.get("/health", tags=["系統"])
def health():
    """健康檢查：確認伺服器有在跑。"""
    return {"status": "ok"}
