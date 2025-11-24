import sys
from pathlib import Path

# Add parent directory to path for shared module imports
sys.path.insert(0, str(Path(__file__).parent.parent))

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.routes import router
from shared.cache import cache
from shared.config import config
from shared.db import db

# Create FastAPI app
app = FastAPI(
    title="Weather Bot API",
    description="API for Telegram Weather Bot WebApp",
    version="1.0.0",
)

# CORS middleware for WebApp
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, specify exact origin
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routes
app.include_router(router, prefix="/api")


@app.on_event("startup")
async def startup():
    """Initialize database and cache connections"""
    await db.connect()
    await cache.connect()


@app.on_event("shutdown")
async def shutdown():
    """Close database and cache connections"""
    await db.close()
    await cache.close()


@app.get("/")
async def root():
    """Health check endpoint"""
    return {"status": "ok", "service": "Weather Bot API"}


if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
