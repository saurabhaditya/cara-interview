from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.config import get_settings
from app.services.cache import get_redis_cache, get_memcache
from app.api.schemas import HealthCheck

router = APIRouter()
settings = get_settings()


@router.get("/health", response_model=HealthCheck)
async def health_check(
    db: Session = Depends(get_db),
    redis_cache=Depends(get_redis_cache),
    memcache=Depends(get_memcache)
):
    """
    Health check endpoint that verifies all services are operational.

    This endpoint checks:
    - Database connectivity
    - Redis connectivity
    - Memcached connectivity
    """
    # Check database
    try:
        db.execute(text("SELECT 1"))
        db_status = "healthy"
    except Exception as e:
        db_status = f"unhealthy: {str(e)}"

    # Check Redis
    redis_status = "healthy" if redis_cache.ping() else "unhealthy"

    # Check Memcached
    try:
        memcache.set("health_check", "ok", ttl=10)
        result = memcache.get("health_check")
        memcache_status = "healthy" if result == "ok" else "unhealthy"
    except Exception as e:
        memcache_status = f"unhealthy: {str(e)}"

    return HealthCheck(
        status="healthy" if all(
            s == "healthy" for s in [db_status, redis_status, memcache_status]
        ) else "degraded",
        version=settings.APP_VERSION,
        database=db_status,
        redis=redis_status,
        memcached=memcache_status
    )
