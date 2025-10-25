# Cara Interview Project - Distributed Systems Backend

A production-ready FastAPI backend service demonstrating distributed systems concepts with PostgreSQL, Redis, and Memcached. This project is designed for technical interviews focusing on backend development and distributed systems.

## Features

- **FastAPI** HTTP service with automatic OpenAPI documentation
- **PostgreSQL** for persistent data storage
- **Redis** for distributed caching and session storage
- **Memcached** for high-performance caching
- **Docker Compose** for easy local development
- **Comprehensive API examples** (GET, POST, PUT, DELETE)
- **Health check endpoint** monitoring all services
- **Cache comparison tools** for performance analysis
- **Test suite** with pytest
- **Type hints** and Pydantic schemas for data validation

## Architecture Overview

```
┌─────────────────┐
│   FastAPI App   │
│   (Port 8000)   │
└────────┬────────┘
         │
    ┌────┼────────────────┐
    │    │                │
┌───▼──┐ ┌▼────────┐ ┌───▼───────┐
│Postgres Redis      │Memcached │
│:5432 │ │:6379     │ │:11211    │
└──────┘ └──────────┘ └──────────┘
```

## Quick Start

### Prerequisites

- Docker and Docker Compose
- Python 3.11+ (for local development)
- PyCharm or your preferred IDE

### Option 1: Docker (Recommended)

```bash
# Start all services
docker-compose up --build

# Access the application
# API: http://localhost:8000
# Docs: http://localhost:8000/docs
# Health: http://localhost:8000/health
```

### Option 2: Local Development

```bash
# 1. Start infrastructure services
docker-compose up postgres redis memcached -d

# 2. Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Run the application
uvicorn app.main:app --reload

# 5. Access at http://localhost:8000
```

## API Endpoints

### Health Check
- `GET /health` - Check status of all services

### Items API (CRUD Examples)
- `GET /api/v1/items` - List all items (with pagination)
- `GET /api/v1/items/{id}` - Get specific item
- `POST /api/v1/items` - Create new item
- `PUT /api/v1/items/{id}` - Update item
- `DELETE /api/v1/items/{id}` - Soft delete item

### Cache Demonstration
- `POST /api/v1/cache/redis/set` - Set Redis value
- `GET /api/v1/cache/redis/get/{key}` - Get Redis value
- `DELETE /api/v1/cache/redis/delete/{key}` - Delete Redis value
- `POST /api/v1/cache/memcached/set` - Set Memcached value
- `GET /api/v1/cache/memcached/get/{key}` - Get Memcached value
- `DELETE /api/v1/cache/memcached/delete/{key}` - Delete Memcached value
- `GET /api/v1/cache/compare` - Compare Redis vs Memcached performance

### Interactive Documentation
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

## Example Usage

### Create an Item
```bash
curl -X POST "http://localhost:8000/api/v1/items" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Example Item",
    "description": "This is a test item",
    "price": 2999,
    "is_active": true
  }'
```

### Get All Items
```bash
curl "http://localhost:8000/api/v1/items?skip=0&limit=10"
```

### Test Cache Performance
```bash
curl "http://localhost:8000/api/v1/cache/compare"
```

## Running Tests

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=app --cov-report=html

# Run specific test file
pytest tests/test_items.py

# Run with verbose output
pytest -v
```

## Project Structure

```
cara/
├── app/
│   ├── __init__.py
│   ├── main.py              # FastAPI application entry point
│   ├── api/                 # API routes
│   │   ├── health.py        # Health check endpoint
│   │   ├── items.py         # CRUD operations example
│   │   ├── cache_demo.py    # Cache demonstration endpoints
│   │   └── schemas.py       # Pydantic models
│   ├── core/                # Core configuration
│   │   ├── config.py        # Settings management
│   │   └── database.py      # Database connection
│   ├── models/              # SQLAlchemy models
│   │   └── item.py
│   └── services/            # Business logic
│       └── cache.py         # Redis & Memcached services
├── tests/                   # Test suite
│   ├── test_health.py
│   └── test_items.py
├── docker-compose.yml       # Docker orchestration
├── Dockerfile              # App container definition
├── requirements.txt        # Python dependencies
└── README.md
```

## PyCharm Configuration

### Setting up the Project

1. Open PyCharm and select **Open**
2. Navigate to the `cara` directory and click **OK**
3. PyCharm will detect the project structure automatically

### Configure Python Interpreter

1. Go to **PyCharm** → **Preferences** → **Project: cara** → **Python Interpreter**
2. Click the gear icon → **Add**
3. Select **Virtualenv Environment** → **New environment**
4. Set location to `./venv`
5. Base interpreter: Python 3.11+
6. Click **OK**

### Install Dependencies

1. Open terminal in PyCharm (bottom toolbar)
2. Run: `pip install -r requirements.txt`

### Run Configuration

Create a new run configuration:
1. **Run** → **Edit Configurations**
2. Click **+** → **Python**
3. Name: `Run FastAPI`
4. Script path: Select `app/main.py`
5. Working directory: Project root
6. Click **OK**

### Running Tests in PyCharm

1. Right-click on `tests` folder
2. Select **Run 'pytest in tests'**
3. Or use **Ctrl+Shift+R** (Mac: **Cmd+Shift+R**)

### Docker Integration

1. Ensure Docker Desktop is running
2. In PyCharm, go to **Services** tab (bottom)
3. Click **+** → **Docker** → **Docker**
4. Right-click `docker-compose.yml`
5. Select **Run 'docker-compose.yml'**

## Distributed Systems Concepts Demonstrated

### 1. Caching Strategies
- **Redis**: Persistent cache with pub/sub capabilities
- **Memcached**: High-performance ephemeral cache
- Cache-aside pattern implementation
- TTL-based expiration

### 2. Database Connection Pooling
- SQLAlchemy connection pool configuration
- Health check with `pool_pre_ping`
- Configurable pool size and overflow

### 3. Service Health Monitoring
- Comprehensive health check endpoint
- Degraded state detection
- Service dependency management

### 4. API Design Patterns
- RESTful endpoint design
- Request/response validation with Pydantic
- Proper HTTP status codes
- Pagination support

### 5. Data Consistency
- Soft delete pattern
- Cache invalidation on writes
- Atomic database operations

### 6. Error Handling
- Graceful degradation
- Proper exception handling
- Meaningful error messages

## Environment Variables

Create a `.env` file in the project root to override defaults:

```env
# Application
APP_NAME=Cara Interview Project
APP_VERSION=1.0.0
DEBUG=True

# Database
DATABASE_URL=postgresql://cara_user:cara_pass@localhost:5432/cara_db

# Redis
REDIS_URL=redis://localhost:6379

# Memcached
MEMCACHED_HOST=localhost
MEMCACHED_PORT=11211

# Cache TTL (seconds)
CACHE_TTL=300
```

## Interview Preparation Tips

### Key Topics to Review

1. **HTTP Methods**: GET, POST, PUT, DELETE semantics
2. **Status Codes**: 200, 201, 204, 404, 422, 500
3. **CAP Theorem**: Consistency, Availability, Partition tolerance
4. **Caching**: Cache-aside, write-through, write-back patterns
5. **Database**: ACID properties, connection pooling, indexing
6. **Concurrency**: Race conditions, locks, transactions
7. **Scalability**: Horizontal vs vertical scaling, load balancing
8. **Observability**: Logging, metrics, tracing

### Potential Interview Tasks

- Add rate limiting middleware
- Implement distributed locking with Redis
- Add database migrations with Alembic
- Create a message queue consumer
- Implement circuit breaker pattern
- Add request tracing/correlation IDs
- Optimize query performance
- Handle concurrent updates
- Design a sharding strategy
- Implement eventual consistency

### Questions to Prepare For

- How would you handle cache stampede?
- What's your strategy for database connection failures?
- How do you ensure data consistency across services?
- How would you scale this to handle 10x traffic?
- What monitoring/alerting would you add?
- How do you handle backwards compatibility?
- What's your deployment strategy?

## Troubleshooting

### Port Already in Use
```bash
# Find and kill process using port 8000
lsof -ti:8000 | xargs kill -9

# Or change port in docker-compose.yml
```

### Database Connection Issues
```bash
# Check if PostgreSQL is running
docker-compose ps

# View logs
docker-compose logs postgres

# Reset database
docker-compose down -v
docker-compose up -d
```

### Redis/Memcached Connection Issues
```bash
# Test Redis connection
docker exec -it cara-redis redis-cli ping

# Test Memcached connection
docker exec -it cara-memcached sh -c "echo 'stats' | nc localhost 11211"
```

## Extending the Project

Ideas for expansion during the interview:

1. **Add Message Queue**: Implement Celery with Redis/RabbitMQ
2. **Authentication**: Add JWT or OAuth2 authentication
3. **Rate Limiting**: Implement request rate limiting
4. **Metrics**: Add Prometheus metrics endpoint
5. **Tracing**: Integrate OpenTelemetry
6. **API Versioning**: Demonstrate versioning strategy
7. **WebSockets**: Add real-time capabilities
8. **GraphQL**: Implement GraphQL endpoint alongside REST

## Resources

- [FastAPI Documentation](https://fastapi.tiangolo.com/)
- [SQLAlchemy Documentation](https://docs.sqlalchemy.org/)
- [Redis Documentation](https://redis.io/documentation)
- [PostgreSQL Documentation](https://www.postgresql.org/docs/)
- [Designing Data-Intensive Applications](https://dataintensive.net/)

## License

This project is for interview preparation purposes.

---

**Good luck with your Cara interview!** Remember to think out loud, ask clarifying questions, and discuss trade-offs in your solutions.
