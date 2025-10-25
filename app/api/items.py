from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List
from app.core.database import get_db
from app.models.item import Item
from app.api.schemas import ItemCreate, ItemUpdate, ItemResponse
from app.services.cache import get_redis_cache, RedisCache

router = APIRouter()


@router.get("/items", response_model=List[ItemResponse])
async def get_items(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    cache: RedisCache = Depends(get_redis_cache)
):
    """
    Get all items with pagination.

    Demonstrates:
    - GET endpoint with query parameters
    - Database queries with pagination
    - Redis caching for list queries
    """
    cache_key = f"items:list:{skip}:{limit}"

    # Try to get from cache
    cached_items = cache.get(cache_key)
    if cached_items:
        return cached_items

    # Query database
    items = db.query(Item).offset(skip).limit(limit).all()

    # Convert to response models
    response_items = [ItemResponse.model_validate(item) for item in items]

    # Cache the result
    cache.set(cache_key, response_items, ttl=60)

    return response_items


@router.get("/items/{item_id}", response_model=ItemResponse)
async def get_item(
    item_id: int,
    db: Session = Depends(get_db),
    cache: RedisCache = Depends(get_redis_cache)
):
    """
    Get a specific item by ID.

    Demonstrates:
    - GET endpoint with path parameters
    - Single entity retrieval
    - Redis caching for individual items
    - 404 error handling
    """
    cache_key = f"item:{item_id}"

    # Try cache first
    cached_item = cache.get(cache_key)
    if cached_item:
        return cached_item

    # Query database
    item = db.query(Item).filter(Item.id == item_id).first()
    if not item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Item with id {item_id} not found"
        )

    response_item = ItemResponse.model_validate(item)

    # Cache the result
    cache.set(cache_key, response_item)

    return response_item


@router.post("/items", response_model=ItemResponse, status_code=status.HTTP_201_CREATED)
async def create_item(
    item: ItemCreate,
    db: Session = Depends(get_db),
    cache: RedisCache = Depends(get_redis_cache)
):
    """
    Create a new item.

    Demonstrates:
    - POST endpoint with request body
    - Creating database records
    - Cache invalidation on write
    - 201 Created status
    """
    # Create new item
    db_item = Item(**item.model_dump())
    db.add(db_item)
    db.commit()
    db.refresh(db_item)

    # Invalidate list cache (simple strategy - in production, use cache tags or patterns)
    # For now, we'll just let list cache expire naturally

    response_item = ItemResponse.model_validate(db_item)

    # Cache the new item
    cache.set(f"item:{db_item.id}", response_item)

    return response_item


@router.put("/items/{item_id}", response_model=ItemResponse)
async def update_item(
    item_id: int,
    item_update: ItemUpdate,
    db: Session = Depends(get_db),
    cache: RedisCache = Depends(get_redis_cache)
):
    """
    Update an existing item.

    Demonstrates:
    - PUT endpoint with path and body parameters
    - Partial updates (only update provided fields)
    - Cache invalidation
    - 404 error handling
    """
    # Get existing item
    db_item = db.query(Item).filter(Item.id == item_id).first()
    if not db_item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Item with id {item_id} not found"
        )

    # Update only provided fields
    update_data = item_update.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(db_item, field, value)

    db.commit()
    db.refresh(db_item)

    # Invalidate cache for this item
    cache.delete(f"item:{item_id}")

    response_item = ItemResponse.model_validate(db_item)

    # Re-cache the updated item
    cache.set(f"item:{item_id}", response_item)

    return response_item


@router.delete("/items/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_item(
    item_id: int,
    db: Session = Depends(get_db),
    cache: RedisCache = Depends(get_redis_cache)
):
    """
    Delete an item.

    Demonstrates:
    - DELETE endpoint
    - Soft delete pattern (set is_active=False)
    - Cache invalidation
    - 204 No Content response
    """
    db_item = db.query(Item).filter(Item.id == item_id).first()
    if not db_item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Item with id {item_id} not found"
        )

    # Soft delete
    db_item.is_active = False
    db.commit()

    # Invalidate cache
    cache.delete(f"item:{item_id}")

    return None
