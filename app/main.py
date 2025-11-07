from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.core.config import get_settings
from app.core.database import engine, Base
from app.api import health, items, cache_demo, rate_limit, distributed_rate_limit

settings = get_settings()

# # Create database tables
# Base.metadata.create_all(bind=engine)

# Create FastAPI app
app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="Backend service for Cara interview - Distributed Systems Demo",
    docs_url="/docs",
    redoc_url="/redoc"
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure appropriately for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(health.router, tags=["health"])
app.include_router(items.router, prefix="/api/v1", tags=["items"])
app.include_router(cache_demo.router, prefix="/api/v1", tags=["cache"])
app.include_router(rate_limit.router, prefix="/api/v1", tags=["rate-limit"])
app.include_router(distributed_rate_limit.router, prefix="/api/v1", tags=["distributed-rate-limit"])


@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "message": "Cara Interview Project - Distributed Systems API",
        "version": settings.APP_VERSION,
        "docs": "/docs",
        "health": "/health"
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
