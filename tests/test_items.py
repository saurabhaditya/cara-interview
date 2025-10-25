import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.main import app
from app.core.database import Base, get_db
from app.models.item import Item

# Create test database
SQLALCHEMY_DATABASE_URL = "sqlite:///./test.db"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def override_get_db():
    """Override database dependency for testing"""
    try:
        db = TestingSessionLocal()
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db

client = TestClient(app)


@pytest.fixture(autouse=True)
def setup_database():
    """Create tables before each test and drop after"""
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


def test_create_item():
    """Test creating a new item"""
    response = client.post(
        "/api/v1/items",
        json={"name": "Test Item", "description": "Test Description", "price": 1000, "is_active": True}
    )
    assert response.status_code == 201
    data = response.json()
    assert data["name"] == "Test Item"
    assert data["description"] == "Test Description"
    assert data["price"] == 1000
    assert data["is_active"] is True
    assert "id" in data
    assert "created_at" in data


def test_get_item():
    """Test retrieving a specific item"""
    # Create an item first
    create_response = client.post(
        "/api/v1/items",
        json={"name": "Test Item", "description": "Test Description", "price": 1000}
    )
    item_id = create_response.json()["id"]

    # Get the item
    response = client.get(f"/api/v1/items/{item_id}")
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == item_id
    assert data["name"] == "Test Item"


def test_get_nonexistent_item():
    """Test retrieving an item that doesn't exist"""
    response = client.get("/api/v1/items/9999")
    assert response.status_code == 404


def test_get_items():
    """Test retrieving all items"""
    # Create multiple items
    for i in range(3):
        client.post(
            "/api/v1/items",
            json={"name": f"Item {i}", "description": f"Description {i}", "price": 1000 * (i + 1)}
        )

    # Get all items
    response = client.get("/api/v1/items")
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 3


def test_update_item():
    """Test updating an item"""
    # Create an item
    create_response = client.post(
        "/api/v1/items",
        json={"name": "Original Name", "description": "Original Description", "price": 1000}
    )
    item_id = create_response.json()["id"]

    # Update the item
    response = client.put(
        f"/api/v1/items/{item_id}",
        json={"name": "Updated Name", "price": 2000}
    )
    assert response.status_code == 200
    data = response.json()
    assert data["name"] == "Updated Name"
    assert data["price"] == 2000
    assert data["description"] == "Original Description"  # Should remain unchanged


def test_update_nonexistent_item():
    """Test updating an item that doesn't exist"""
    response = client.put(
        "/api/v1/items/9999",
        json={"name": "Updated Name"}
    )
    assert response.status_code == 404


def test_delete_item():
    """Test deleting (soft delete) an item"""
    # Create an item
    create_response = client.post(
        "/api/v1/items",
        json={"name": "To Delete", "description": "Will be deleted", "price": 1000}
    )
    item_id = create_response.json()["id"]

    # Delete the item
    response = client.delete(f"/api/v1/items/{item_id}")
    assert response.status_code == 204

    # Verify item is soft deleted
    db = TestingSessionLocal()
    item = db.query(Item).filter(Item.id == item_id).first()
    assert item is not None
    assert item.is_active is False
    db.close()


def test_delete_nonexistent_item():
    """Test deleting an item that doesn't exist"""
    response = client.delete("/api/v1/items/9999")
    assert response.status_code == 404


def test_pagination():
    """Test pagination parameters"""
    # Create 5 items
    for i in range(5):
        client.post(
            "/api/v1/items",
            json={"name": f"Item {i}", "description": f"Description {i}", "price": 1000}
        )

    # Test with limit
    response = client.get("/api/v1/items?limit=2")
    assert response.status_code == 200
    assert len(response.json()) == 2

    # Test with skip and limit
    response = client.get("/api/v1/items?skip=2&limit=2")
    assert response.status_code == 200
    assert len(response.json()) == 2


def test_invalid_item_creation():
    """Test creating an item with invalid data"""
    # Missing required field
    response = client.post(
        "/api/v1/items",
        json={"name": "Test Item"}  # Missing price
    )
    assert response.status_code == 422

    # Invalid price (negative)
    response = client.post(
        "/api/v1/items",
        json={"name": "Test Item", "price": -100}
    )
    assert response.status_code == 422
