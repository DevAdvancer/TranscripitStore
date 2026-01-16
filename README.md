# Meeting Transcription JSON Storage API

A production-quality Flask REST API for storing and managing meeting transcriptions with in-memory or file-based persistence.

## Features

- **RESTful CRUD API**: Full Create, Read, Update, Delete operations
- **Dual Storage Backends**: In-memory (for development) or file-based (for persistence)
- **Atomic File Writes**: Safe file operations with temp file + rename pattern
- **File Locking**: Exclusive locks during write operations prevent corruption
- **Comprehensive Validation**: Request validation with detailed error messages
- **JSON Error Responses**: Standardized error format across all endpoints
- **High Test Coverage**: ≥95% code coverage with pytest

## Quick Start

### Prerequisites

- Python 3.7 or higher
- pip (Python package manager)

### Installation

1. Clone or download this repository:
   ```bash
   cd TranscripitStore
   ```

2. Create a virtual environment (recommended):
   ```bash
   python3 -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

### Running the API

**Development mode (in-memory storage):**
```bash
python app.py
```

**With file-based storage:**
```bash
STORAGE_TYPE=file STORAGE_FILE=data.json python app.py
```

**Custom configuration:**
```bash
HOST=0.0.0.0 PORT=8080 MAX_RECORDS=1000 DEBUG=true python app.py
```

The API will be available at `http://localhost:3000` by default.

## Configuration

| Environment Variable | Default | Description |
|---------------------|---------|-------------|
| `HOST` | `0.0.0.0` | Server host address |
| `PORT` | `3000` | Server port |
| `DEBUG` | `false` | Enable debug mode |
| `STORAGE_TYPE` | `memory` | Storage backend: `memory` or `file` |
| `STORAGE_FILE` | `transcriptions.json` | Path to JSON storage file |
| `MAX_RECORDS` | `500` | Maximum number of records |

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/` | API information |
| GET | `/health` | Health check |
| GET | `/transcriptions` | List all transcriptions |
| GET | `/transcriptions/<id>` | Get single transcription |
| POST | `/transcriptions` | Create new transcription |
| PUT | `/transcriptions/<id>` | Update transcription |
| DELETE | `/transcriptions/<id>` | Delete transcription |

### Example: Create a Transcription

```bash
curl -X POST http://localhost:3000/transcriptions \
  -H "Content-Type: application/json" \
  -d '{
    "id": "meeting-001",
    "timestamp": "2026-01-16T12:00:00Z",
    "content": "This is the meeting transcription...",
    "author": "John Doe",
    "tags": ["quarterly", "sales"]
  }'
```

### Example: List All Transcriptions

```bash
curl http://localhost:3000/transcriptions
```

For complete API documentation, see [docs/api.md](docs/api.md).

## Testing

**Run all tests:**
```bash
pytest
```

**Run with coverage report:**
```bash
pytest --cov=app --cov=storage --cov-report=term-missing
```

**Run with coverage threshold enforcement:**
```bash
pytest --cov=app --cov=storage --cov-report=term-missing --cov-fail-under=95
```

**Run specific test class:**
```bash
pytest tests/test_app.py::TestCreateTranscription -v
```

### Manual Testing Checklist

Use these curl commands to manually verify API functionality:

```bash
# 1. Health Check
curl http://localhost:3000/health

# 2. Create Transcription (should return 201)
curl -X POST http://localhost:3000/transcriptions \
  -H "Content-Type: application/json" \
  -d '{"id":"test-001","timestamp":"2026-01-16T12:00:00Z","content":"Test."}'

# 3. Create Duplicate (should return 409)
curl -X POST http://localhost:3000/transcriptions \
  -H "Content-Type: application/json" \
  -d '{"id":"test-001","timestamp":"2026-01-16T12:00:00Z","content":"Dup."}'

# 4. Create Invalid (missing field, should return 400)
curl -X POST http://localhost:3000/transcriptions \
  -H "Content-Type: application/json" \
  -d '{"id":"test-002","timestamp":"2026-01-16T12:00:00Z"}'

# 5. Create Malformed JSON (should return 400)
curl -X POST http://localhost:3000/transcriptions \
  -H "Content-Type: application/json" \
  -d 'not valid json'

# 6. Get by ID (should return 200)
curl http://localhost:3000/transcriptions/test-001

# 7. Get Missing (should return 404)
curl http://localhost:3000/transcriptions/nonexistent

# 8. List All (should return 200)
curl http://localhost:3000/transcriptions

# 9. Update (should return 200)
curl -X PUT http://localhost:3000/transcriptions/test-001 \
  -H "Content-Type: application/json" \
  -d '{"content":"Updated content."}'

# 10. Update Missing (should return 404)
curl -X PUT http://localhost:3000/transcriptions/nonexistent \
  -H "Content-Type: application/json" \
  -d '{"content":"Test"}'

# 11. Delete (should return 200 with result JSON)
curl -X DELETE http://localhost:3000/transcriptions/test-001

# 12. Delete Missing (should return 404)
curl -X DELETE http://localhost:3000/transcriptions/nonexistent
```

## Project Structure

```
├── app.py              # Flask application and API endpoints
├── storage.py          # Storage backends (InMemory, File)
├── requirements.txt    # Python dependencies
├── README.md           # This file
├── docs/
│   └── api.md          # Detailed API documentation
├── openapi.yaml        # OpenAPI 3.0 specification
└── tests/
    └── test_app.py     # Comprehensive test suite
```

## Data Model

### Transcription Record

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `id` | string | Yes | Unique identifier |
| `timestamp` | string (ISO 8601) | Yes | When the meeting occurred |
| `content` | string | Yes | Transcription text |
| `author` | string | No | Who created the transcription |
| `tags` | array of strings | No | Categorization tags |

### Error Response

All errors return JSON with this structure:
```json
{
  "error": "Error Type",
  "details": "Detailed error message"
}
```

## Upgrade Path

This API is designed for easy migration to production-grade infrastructure:

### Database Migration
<!-- TODO: Implement database backend -->
- Add PostgreSQL backend using SQLAlchemy
- Add MongoDB backend using pymongo
- Implement migration scripts for data transfer

### Authentication & Authorization
<!-- TODO: Implement authentication -->
- Add JWT-based authentication
- Add role-based access control (RBAC)
- Integrate with OAuth2 providers

### Scaling
<!-- TODO: Implement scaling features -->
- Add Redis caching layer
- Implement pagination for large datasets
- Add search/filtering capabilities
- Deploy with Gunicorn/uWSGI for production
- Add load balancing support

### Monitoring
<!-- TODO: Implement observability -->
- Add structured logging (JSON logs)
- Add metrics endpoint (Prometheus)
- Add distributed tracing (OpenTelemetry)

## Development

### Code Style

This project follows PEP 8 guidelines. Run linting with:
```bash
pip install flake8
flake8 app.py storage.py
```

### Type Checking

The code includes type hints. Run type checking with:
```bash
pip install mypy
mypy app.py storage.py
```

## License

MIT License - see LICENSE file for details.
