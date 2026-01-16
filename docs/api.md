# Meeting Transcription API Documentation

This document provides detailed information about the Meeting Transcription API endpoints, request/response formats, and error handling.

## Base URL

```
http://localhost:3000
```

## Content Type

All requests and responses use `application/json` content type.

---

## Endpoints

### Root

#### GET /

Returns basic API information.

**Response 200:**
```json
{
  "name": "Meeting Transcription API",
  "version": "1.0.0",
  "endpoints": {
    "transcriptions": "/transcriptions",
    "health": "/health"
  }
}
```

---

### Health Check

#### GET /health

Returns the current health status of the API.

**Response 200:**
```json
{
  "status": "healthy",
  "storage_type": "memory",
  "record_count": 42,
  "max_records": 500
}
```

---

### Transcriptions

#### GET /transcriptions

List all transcriptions.

**Response 200:**
```json
[
  {
    "id": "meeting-001",
    "timestamp": "2026-01-16T12:00:00Z",
    "content": "Meeting transcription text...",
    "author": "John Doe",
    "tags": ["quarterly", "sales"]
  },
  {
    "id": "meeting-002",
    "timestamp": "2026-01-16T14:00:00Z",
    "content": "Another meeting transcription..."
  }
]
```

**Empty response:**
```json
[]
```

---

#### GET /transcriptions/{id}

Get a single transcription by ID.

**Parameters:**
| Name | Type | In | Required | Description |
|------|------|-----|----------|-------------|
| id | string | path | Yes | Transcription ID |

**Response 200:**
```json
{
  "id": "meeting-001",
  "timestamp": "2026-01-16T12:00:00Z",
  "content": "Meeting transcription text...",
  "author": "John Doe",
  "tags": ["quarterly", "sales"]
}
```

**Response 404:**
```json
{
  "error": "Not Found",
  "details": "No transcription found with id 'meeting-001'."
}
```

---

#### POST /transcriptions

Create a new transcription.

**Request Body:**
```json
{
  "id": "meeting-001",
  "timestamp": "2026-01-16T12:00:00Z",
  "content": "Meeting transcription text...",
  "author": "John Doe",
  "tags": ["quarterly", "sales"]
}
```

**Required Fields:**
| Field | Type | Description |
|-------|------|-------------|
| id | string | Unique identifier for the transcription |
| timestamp | string | ISO 8601 formatted date/time |
| content | string | The transcription text |

**Optional Fields:**
| Field | Type | Description |
|-------|------|-------------|
| author | string | Name of the person who created the transcription |
| tags | array | List of string tags for categorization |

**Response 201:**
```json
{
  "id": "meeting-001",
  "timestamp": "2026-01-16T12:00:00Z",
  "content": "Meeting transcription text...",
  "author": "John Doe",
  "tags": ["quarterly", "sales"]
}
```

**Response 400 (Validation Error):**
```json
{
  "error": "Missing required fields",
  "details": "Field `content` is required."
}
```

**Response 400 (Invalid Timestamp):**
```json
{
  "error": "Validation Error",
  "details": "Field 'timestamp' must be a valid ISO 8601 timestamp"
}
```

**Response 400 (Max Records):**
```json
{
  "error": "Limit Exceeded",
  "details": "Maximum number of records (500) exceeded"
}
```

**Response 409 (Duplicate ID):**
```json
{
  "error": "Duplicate transcription ID",
  "details": "A transcription with id 'meeting-001' already exists."
}
```

---

#### PUT /transcriptions/{id}

Update an existing transcription.

**Parameters:**
| Name | Type | In | Required | Description |
|------|------|-----|----------|-------------|
| id | string | path | Yes | Transcription ID |

**Request Body:**
Partial update supported - only include fields you want to change.

```json
{
  "content": "Updated transcription text...",
  "tags": ["updated", "tags"]
}
```

> **Note:** The `id` field cannot be changed via update.

**Response 200:**
```json
{
  "id": "meeting-001",
  "timestamp": "2026-01-16T12:00:00Z",
  "content": "Updated transcription text...",
  "author": "John Doe",
  "tags": ["updated", "tags"]
}
```

**Response 400 (ID Change Attempt):**
```json
{
  "error": "Validation Error",
  "details": "Cannot change the 'id' field"
}
```

**Response 404:**
```json
{
  "error": "Not Found",
  "details": "No transcription found with id 'meeting-001'."
}
```

---

#### DELETE /transcriptions/{id}

Delete a transcription.

**Parameters:**
| Name | Type | In | Required | Description |
|------|------|-----|----------|-------------|
| id | string | path | Yes | Transcription ID |

**Response 200:**
```json
{
  "result": "deleted",
  "id": "meeting-001"
}
```

**Response 404:**
```json
{
  "error": "Not Found",
  "details": "No transcription found with id 'meeting-001'."
}
```

---

## Error Codes

| HTTP Code | Error Type | Description |
|-----------|------------|-------------|
| 400 | Bad Request | Invalid request data or format |
| 400 | Validation Error | Missing or invalid field values |
| 400 | Limit Exceeded | Maximum record limit reached |
| 404 | Not Found | Resource not found |
| 405 | Method Not Allowed | HTTP method not supported |
| 409 | Conflict | Resource already exists (duplicate ID) |
| 500 | Internal Server Error | Unexpected server error |

---

## Usage Examples

### Create a Transcription

```bash
curl -X POST http://localhost:3000/transcriptions \
  -H "Content-Type: application/json" \
  -d '{
    "id": "meeting-2026-01-16",
    "timestamp": "2026-01-16T10:00:00Z",
    "content": "Today we discussed the Q1 roadmap...",
    "author": "Jane Smith",
    "tags": ["roadmap", "q1", "planning"]
  }'
```

### List All Transcriptions

```bash
curl http://localhost:3000/transcriptions
```

### Get a Specific Transcription

```bash
curl http://localhost:3000/transcriptions/meeting-2026-01-16
```

### Update a Transcription

```bash
curl -X PUT http://localhost:3000/transcriptions/meeting-2026-01-16 \
  -H "Content-Type: application/json" \
  -d '{
    "content": "Updated: Today we discussed the Q1 roadmap with additional details...",
    "tags": ["roadmap", "q1", "planning", "updated"]
  }'
```

### Delete a Transcription

```bash
curl -X DELETE http://localhost:3000/transcriptions/meeting-2026-01-16
```

### Check API Health

```bash
curl http://localhost:3000/health
```

---

## Pagination (TODO)

> **Note:** Pagination is not yet implemented. All records are returned in a single response.

Future implementation will support:
- `?limit=N` - Maximum number of records to return
- `?offset=N` - Number of records to skip
- `?sort=field` - Sort by field (asc/desc)

---

## Filtering (TODO)

> **Note:** Filtering is not yet implemented.

Future implementation will support:
- `?author=name` - Filter by author
- `?tags=tag1,tag2` - Filter by tags
- `?from=date&to=date` - Filter by date range

---

## Rate Limiting (TODO)

> **Note:** Rate limiting is not yet implemented.

Future implementation will include:
- Request rate limits per client
- `X-RateLimit-*` response headers
