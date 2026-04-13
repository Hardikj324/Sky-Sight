from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.gzip import GZipMiddleware
from backend.api import auth, weather, alerts, news, chat, world_pulse
from backend.database import Base, engine
from backend.services.cache_service import init_redis, close_redis
import httpx
import os

# ── Shared HTTP Client (reused across all requests) ───────────
# Avoids the massive overhead of creating a new connection pool per request.
shared_http_client: httpx.AsyncClient = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize heavy resources once at startup, clean up at shutdown."""
    global shared_http_client

    # 1. Initialize Redis cache
    from backend.config import settings
    await init_redis(settings.REDIS_URL)

    # 2. Create a persistent HTTP client with optimized connection pooling
    limits = httpx.Limits(
        max_keepalive_connections=50,
        max_connections=100,
        keepalive_expiry=30,
    )
    shared_http_client = httpx.AsyncClient(
        limits=limits,
        timeout=httpx.Timeout(15.0, connect=5.0),
    )
    print("✅ Shared HTTP client initialized.")

    # Store on app state so services can access it
    app.state.http_client = shared_http_client

    yield  # App is running

    # Shutdown cleanup
    await shared_http_client.aclose()
    await close_redis()
    print("✅ Resources cleaned up.")


app = FastAPI(title="Sky Sight App", lifespan=lifespan)

# ── Middleware ─────────────────────────────────────────────────
# GZip compresses API responses — reduces bandwidth by ~70%
app.add_middleware(GZipMiddleware, minimum_size=500)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Database Setup ─────────────────────────────────────────────
Base.metadata.create_all(bind=engine)

# ── Static Files ───────────────────────────────────────────────
upload_path = os.path.join(os.getcwd(), "backend", "uploads")
os.makedirs(upload_path, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=upload_path), name="uploads")

# ── Routers ────────────────────────────────────────────────────
app.include_router(auth.router, prefix="/api")
app.include_router(weather.router, prefix="/api")
app.include_router(alerts.router, prefix="/api")
app.include_router(news.router, prefix="/api")
app.include_router(chat.router, prefix="/api")
app.include_router(world_pulse.router, prefix="/api")


@app.get("/")
def root():
    return {"message": "Welcome to Sky Sight App"}


@app.get("/health")
def health_check():
    return {"status": "healthy"}