"""
Comprehensive test suite for Meeting Transcription API.

Tests cover:
- All CRUD operations
- All error conditions
- Both storage backends (InMemory and File)
- Edge cases and validation

Run with: pytest --cov=app --cov=storage --cov-report=term-missing --cov-fail-under=95
"""

import json
import os
import tempfile
import pytest
from unittest.mock import patch, MagicMock

# Import application and storage modules
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import app
from storage import (
    InMemoryStore,
    FileStore,
    create_store,
    DuplicateIdError,
    MaxRecordsExceededError,
    RecordNotFoundError,
    StorageError,
)


# ============================================================================
# Fixtures
# ============================================================================

@pytest.fixture
def client():
    """Create a test client with fresh in-memory storage."""
    app.config['TESTING'] = True

    # Reset the store for each test
    from app import store
    store.clear()

    with app.test_client() as client:
        yield client


@pytest.fixture
def memory_store():
    """Create a fresh in-memory store."""
    return InMemoryStore(max_records=500)


@pytest.fixture
def file_store():
    """Create a fresh file-based store with temp file."""
    fd, path = tempfile.mkstemp(suffix='.json')
    os.close(fd)

    store = FileStore(file_path=path, max_records=500)
    yield store

    # Cleanup
    if os.path.exists(path):
        os.unlink(path)


@pytest.fixture
def sample_transcription():
    """Sample valid transcription data."""
    return {
        "id": "meeting-001",
        "timestamp": "2026-01-16T12:00:00Z",
        "content": "This is a test meeting transcription.",
        "author": "Test User",
        "tags": ["test", "meeting"]
    }


@pytest.fixture
def minimal_transcription():
    """Minimal valid transcription data (required fields only)."""
    return {
        "id": "meeting-002",
        "timestamp": "2026-01-16T13:00:00Z",
        "content": "Minimal transcription content."
    }


# ============================================================================
# API Index and Health Tests
# ============================================================================

class TestAPIIndex:
    """Tests for the API root endpoint."""

    def test_index_returns_api_info(self, client):
        """Test that index returns API information."""
        response = client.get('/')
        assert response.status_code == 200

        data = json.loads(response.data)
        assert data['name'] == 'Meeting Transcription API'
        assert data['version'] == '1.0.0'
        assert 'endpoints' in data


class TestHealthCheck:
    """Tests for the health check endpoint."""

    def test_health_check_returns_status(self, client):
        """Test that health check returns healthy status."""
        response = client.get('/health')
        assert response.status_code == 200

        data = json.loads(response.data)
        assert data['status'] == 'healthy'
        assert 'storage_type' in data
        assert 'record_count' in data
        assert 'max_records' in data


# ============================================================================
# CRUD Operation Tests
# ============================================================================

class TestCreateTranscription:
    """Tests for creating transcriptions (POST /transcriptions)."""

    def test_create_with_all_fields(self, client, sample_transcription):
        """Test creating a transcription with all fields."""
        response = client.post(
            '/transcriptions',
            data=json.dumps(sample_transcription),
            content_type='application/json'
        )

        assert response.status_code == 201
        data = json.loads(response.data)
        assert data['id'] == sample_transcription['id']
        assert data['timestamp'] == sample_transcription['timestamp']
        assert data['content'] == sample_transcription['content']
        assert data['author'] == sample_transcription['author']
        assert data['tags'] == sample_transcription['tags']

    def test_create_with_required_fields_only(self, client, minimal_transcription):
        """Test creating a transcription with only required fields."""
        response = client.post(
            '/transcriptions',
            data=json.dumps(minimal_transcription),
            content_type='application/json'
        )

        assert response.status_code == 201
        data = json.loads(response.data)
        assert data['id'] == minimal_transcription['id']
        assert data['timestamp'] == minimal_transcription['timestamp']
        assert data['content'] == minimal_transcription['content']

    def test_create_missing_id_returns_400(self, client):
        """Test that missing 'id' field returns 400."""
        response = client.post(
            '/transcriptions',
            data=json.dumps({
                "timestamp": "2026-01-16T12:00:00Z",
                "content": "Test content"
            }),
            content_type='application/json'
        )

        assert response.status_code == 400
        data = json.loads(response.data)
        assert 'error' in data
        assert 'id' in data['details']

    def test_create_missing_timestamp_returns_400(self, client):
        """Test that missing 'timestamp' field returns 400."""
        response = client.post(
            '/transcriptions',
            data=json.dumps({
                "id": "test-001",
                "content": "Test content"
            }),
            content_type='application/json'
        )

        assert response.status_code == 400
        data = json.loads(response.data)
        assert 'error' in data
        assert 'timestamp' in data['details']

    def test_create_missing_content_returns_400(self, client):
        """Test that missing 'content' field returns 400."""
        response = client.post(
            '/transcriptions',
            data=json.dumps({
                "id": "test-001",
                "timestamp": "2026-01-16T12:00:00Z"
            }),
            content_type='application/json'
        )

        assert response.status_code == 400
        data = json.loads(response.data)
        assert 'error' in data
        assert 'content' in data['details']

    def test_create_invalid_timestamp_format_returns_400(self, client):
        """Test that invalid timestamp format returns 400."""
        response = client.post(
            '/transcriptions',
            data=json.dumps({
                "id": "test-001",
                "timestamp": "not-a-timestamp",
                "content": "Test content"
            }),
            content_type='application/json'
        )

        assert response.status_code == 400
        data = json.loads(response.data)
        assert 'error' in data
        assert 'timestamp' in data['details']

    def test_create_duplicate_id_returns_409(self, client, sample_transcription):
        """Test that duplicate ID returns 409 Conflict."""
        # Create first transcription
        client.post(
            '/transcriptions',
            data=json.dumps(sample_transcription),
            content_type='application/json'
        )

        # Try to create duplicate
        response = client.post(
            '/transcriptions',
            data=json.dumps(sample_transcription),
            content_type='application/json'
        )

        assert response.status_code == 409
        data = json.loads(response.data)
        assert data['error'] == 'Duplicate transcription ID'

    def test_create_invalid_json_returns_400(self, client):
        """Test that invalid JSON returns 400."""
        response = client.post(
            '/transcriptions',
            data='not valid json',
            content_type='application/json'
        )

        assert response.status_code == 400
        data = json.loads(response.data)
        assert 'error' in data

    def test_create_wrong_content_type_returns_400(self, client, sample_transcription):
        """Test that wrong Content-Type returns 400."""
        response = client.post(
            '/transcriptions',
            data=json.dumps(sample_transcription),
            content_type='text/plain'
        )

        assert response.status_code == 400
        data = json.loads(response.data)
        assert 'Content-Type' in data['details']

    def test_create_invalid_id_type_returns_400(self, client):
        """Test that non-string ID returns 400."""
        response = client.post(
            '/transcriptions',
            data=json.dumps({
                "id": 12345,
                "timestamp": "2026-01-16T12:00:00Z",
                "content": "Test content"
            }),
            content_type='application/json'
        )

        assert response.status_code == 400
        data = json.loads(response.data)
        assert 'id' in data['details']

    def test_create_invalid_tags_type_returns_400(self, client):
        """Test that non-array tags returns 400."""
        response = client.post(
            '/transcriptions',
            data=json.dumps({
                "id": "test-001",
                "timestamp": "2026-01-16T12:00:00Z",
                "content": "Test content",
                "tags": "not-an-array"
            }),
            content_type='application/json'
        )

        assert response.status_code == 400
        data = json.loads(response.data)
        assert 'tags' in data['details']

    def test_create_invalid_tag_items_returns_400(self, client):
        """Test that non-string tag items return 400."""
        response = client.post(
            '/transcriptions',
            data=json.dumps({
                "id": "test-001",
                "timestamp": "2026-01-16T12:00:00Z",
                "content": "Test content",
                "tags": [123, 456]
            }),
            content_type='application/json'
        )

        assert response.status_code == 400
        data = json.loads(response.data)
        assert 'tags' in data['details']

    def test_create_with_null_optional_fields(self, client):
        """Test creating with null optional fields."""
        response = client.post(
            '/transcriptions',
            data=json.dumps({
                "id": "test-001",
                "timestamp": "2026-01-16T12:00:00Z",
                "content": "Test content",
                "author": None,
                "tags": None
            }),
            content_type='application/json'
        )

        assert response.status_code == 201


class TestReadTranscription:
    """Tests for reading transcriptions (GET /transcriptions)."""

    def test_list_empty_returns_empty_array(self, client):
        """Test that empty store returns empty array."""
        response = client.get('/transcriptions')

        assert response.status_code == 200
        data = json.loads(response.data)
        assert data == []

    def test_list_returns_all_transcriptions(self, client, sample_transcription, minimal_transcription):
        """Test that list returns all transcriptions."""
        # Create two transcriptions
        client.post('/transcriptions', data=json.dumps(sample_transcription), content_type='application/json')
        client.post('/transcriptions', data=json.dumps(minimal_transcription), content_type='application/json')

        response = client.get('/transcriptions')

        assert response.status_code == 200
        data = json.loads(response.data)
        assert len(data) == 2

    def test_get_existing_transcription(self, client, sample_transcription):
        """Test getting an existing transcription by ID."""
        client.post('/transcriptions', data=json.dumps(sample_transcription), content_type='application/json')

        response = client.get(f'/transcriptions/{sample_transcription["id"]}')

        assert response.status_code == 200
        data = json.loads(response.data)
        assert data['id'] == sample_transcription['id']

    def test_get_nonexistent_returns_404(self, client):
        """Test that getting nonexistent transcription returns 404."""
        response = client.get('/transcriptions/nonexistent-id')

        assert response.status_code == 404
        data = json.loads(response.data)
        assert data['error'] == 'Not Found'


class TestUpdateTranscription:
    """Tests for updating transcriptions (PUT /transcriptions/<id>)."""

    def test_update_existing_transcription(self, client, sample_transcription):
        """Test updating an existing transcription."""
        client.post('/transcriptions', data=json.dumps(sample_transcription), content_type='application/json')

        response = client.put(
            f'/transcriptions/{sample_transcription["id"]}',
            data=json.dumps({"content": "Updated content"}),
            content_type='application/json'
        )

        assert response.status_code == 200
        data = json.loads(response.data)
        assert data['content'] == 'Updated content'
        # Other fields should be preserved
        assert data['timestamp'] == sample_transcription['timestamp']

    def test_update_nonexistent_returns_404(self, client):
        """Test that updating nonexistent transcription returns 404."""
        response = client.put(
            '/transcriptions/nonexistent-id',
            data=json.dumps({"content": "Updated content"}),
            content_type='application/json'
        )

        assert response.status_code == 404

    def test_update_cannot_change_id(self, client, sample_transcription):
        """Test that ID cannot be changed via update."""
        client.post('/transcriptions', data=json.dumps(sample_transcription), content_type='application/json')

        response = client.put(
            f'/transcriptions/{sample_transcription["id"]}',
            data=json.dumps({"id": "new-id", "content": "Updated content"}),
            content_type='application/json'
        )

        assert response.status_code == 400
        data = json.loads(response.data)
        assert 'id' in data['details']

    def test_update_with_invalid_timestamp_returns_400(self, client, sample_transcription):
        """Test that invalid timestamp in update returns 400."""
        client.post('/transcriptions', data=json.dumps(sample_transcription), content_type='application/json')

        response = client.put(
            f'/transcriptions/{sample_transcription["id"]}',
            data=json.dumps({"timestamp": "invalid-timestamp"}),
            content_type='application/json'
        )

        assert response.status_code == 400

    def test_update_invalid_json_returns_400(self, client, sample_transcription):
        """Test that invalid JSON in update returns 400."""
        client.post('/transcriptions', data=json.dumps(sample_transcription), content_type='application/json')

        response = client.put(
            f'/transcriptions/{sample_transcription["id"]}',
            data='not valid json',
            content_type='application/json'
        )

        assert response.status_code == 400

    def test_update_wrong_content_type_returns_400(self, client, sample_transcription):
        """Test that wrong Content-Type in update returns 400."""
        client.post('/transcriptions', data=json.dumps(sample_transcription), content_type='application/json')

        response = client.put(
            f'/transcriptions/{sample_transcription["id"]}',
            data=json.dumps({"content": "Updated"}),
            content_type='text/plain'
        )

        assert response.status_code == 400


class TestDeleteTranscription:
    """Tests for deleting transcriptions (DELETE /transcriptions/<id>)."""

    def test_delete_existing_transcription(self, client, sample_transcription):
        """Test deleting an existing transcription."""
        client.post('/transcriptions', data=json.dumps(sample_transcription), content_type='application/json')

        response = client.delete(f'/transcriptions/{sample_transcription["id"]}')

        assert response.status_code == 200
        data = json.loads(response.data)
        assert data['result'] == 'deleted'
        assert data['id'] == sample_transcription['id']

        # Verify it's deleted
        get_response = client.get(f'/transcriptions/{sample_transcription["id"]}')
        assert get_response.status_code == 404

    def test_delete_nonexistent_returns_404(self, client):
        """Test that deleting nonexistent transcription returns 404."""
        response = client.delete('/transcriptions/nonexistent-id')

        assert response.status_code == 404


# ============================================================================
# Max Records Limit Tests
# ============================================================================

class TestMaxRecordsLimit:
    """Tests for the maximum records limit."""

    def test_create_exceeds_max_records(self, client):
        """Test that exceeding max records returns 400."""
        # Patch max_records on the store
        from app import store
        original_max = store.max_records
        store.max_records = 2

        try:
            # Create max records
            for i in range(2):
                response = client.post(
                    '/transcriptions',
                    data=json.dumps({
                        "id": f"test-{i}",
                        "timestamp": "2026-01-16T12:00:00Z",
                        "content": f"Content {i}"
                    }),
                    content_type='application/json'
                )
                assert response.status_code == 201

            # Try to create one more
            response = client.post(
                '/transcriptions',
                data=json.dumps({
                    "id": "test-overflow",
                    "timestamp": "2026-01-16T12:00:00Z",
                    "content": "Overflow content"
                }),
                content_type='application/json'
            )

            assert response.status_code == 400
            data = json.loads(response.data)
            assert 'Limit Exceeded' in data['error']
        finally:
            store.max_records = original_max
            store.clear()


# ============================================================================
# Error Handler Tests
# ============================================================================

class TestErrorHandlers:
    """Tests for error handlers."""

    def test_method_not_allowed(self, client):
        """Test 405 Method Not Allowed."""
        response = client.patch('/transcriptions')

        assert response.status_code == 405
        data = json.loads(response.data)
        assert data['error'] == 'Method Not Allowed'

    def test_not_found_endpoint(self, client):
        """Test 404 for nonexistent endpoint."""
        response = client.get('/nonexistent-endpoint')

        assert response.status_code == 404


# ============================================================================
# InMemoryStore Tests
# ============================================================================

class TestInMemoryStore:
    """Tests for InMemoryStore implementation."""

    def test_create_and_get(self, memory_store, sample_transcription):
        """Test creating and getting a record."""
        created = memory_store.create(sample_transcription)
        assert created['id'] == sample_transcription['id']

        retrieved = memory_store.get_by_id(sample_transcription['id'])
        assert retrieved == created

    def test_get_all(self, memory_store, sample_transcription, minimal_transcription):
        """Test getting all records."""
        memory_store.create(sample_transcription)
        memory_store.create(minimal_transcription)

        all_records = memory_store.get_all()
        assert len(all_records) == 2

    def test_update(self, memory_store, sample_transcription):
        """Test updating a record."""
        memory_store.create(sample_transcription)

        updated = memory_store.update(sample_transcription['id'], {"content": "Updated"})
        assert updated['content'] == 'Updated'
        assert updated['id'] == sample_transcription['id']

    def test_update_nonexistent_returns_none(self, memory_store):
        """Test that updating nonexistent record returns None."""
        result = memory_store.update("nonexistent", {"content": "Test"})
        assert result is None

    def test_delete(self, memory_store, sample_transcription):
        """Test deleting a record."""
        memory_store.create(sample_transcription)

        deleted = memory_store.delete(sample_transcription['id'])
        assert deleted is True
        assert memory_store.get_by_id(sample_transcription['id']) is None

    def test_delete_nonexistent_returns_false(self, memory_store):
        """Test that deleting nonexistent record returns False."""
        result = memory_store.delete("nonexistent")
        assert result is False

    def test_count(self, memory_store, sample_transcription):
        """Test counting records."""
        assert memory_store.count() == 0

        memory_store.create(sample_transcription)
        assert memory_store.count() == 1

    def test_clear(self, memory_store, sample_transcription):
        """Test clearing all records."""
        memory_store.create(sample_transcription)
        assert memory_store.count() == 1

        memory_store.clear()
        assert memory_store.count() == 0

    def test_duplicate_id_raises_error(self, memory_store, sample_transcription):
        """Test that duplicate ID raises DuplicateIdError."""
        memory_store.create(sample_transcription)

        with pytest.raises(DuplicateIdError):
            memory_store.create(sample_transcription)

    def test_max_records_exceeded_raises_error(self, sample_transcription):
        """Test that exceeding max_records raises MaxRecordsExceededError."""
        store = InMemoryStore(max_records=1)
        store.create(sample_transcription)

        with pytest.raises(MaxRecordsExceededError):
            store.create({
                "id": "another-id",
                "timestamp": "2026-01-16T12:00:00Z",
                "content": "Content"
            })

    def test_create_without_id_raises_error(self, memory_store):
        """Test that creating without ID raises ValueError."""
        with pytest.raises(ValueError):
            memory_store.create({"content": "No ID"})


# ============================================================================
# FileStore Tests
# ============================================================================

class TestFileStore:
    """Tests for FileStore implementation."""

    def test_create_and_get(self, file_store, sample_transcription):
        """Test creating and getting a record."""
        created = file_store.create(sample_transcription)
        assert created['id'] == sample_transcription['id']

        retrieved = file_store.get_by_id(sample_transcription['id'])
        assert retrieved == created

    def test_get_all(self, file_store, sample_transcription, minimal_transcription):
        """Test getting all records."""
        file_store.create(sample_transcription)
        file_store.create(minimal_transcription)

        all_records = file_store.get_all()
        assert len(all_records) == 2

    def test_update(self, file_store, sample_transcription):
        """Test updating a record."""
        file_store.create(sample_transcription)

        updated = file_store.update(sample_transcription['id'], {"content": "Updated"})
        assert updated['content'] == 'Updated'
        assert updated['id'] == sample_transcription['id']

    def test_update_nonexistent_returns_none(self, file_store):
        """Test that updating nonexistent record returns None."""
        result = file_store.update("nonexistent", {"content": "Test"})
        assert result is None

    def test_delete(self, file_store, sample_transcription):
        """Test deleting a record."""
        file_store.create(sample_transcription)

        deleted = file_store.delete(sample_transcription['id'])
        assert deleted is True
        assert file_store.get_by_id(sample_transcription['id']) is None

    def test_delete_nonexistent_returns_false(self, file_store):
        """Test that deleting nonexistent record returns False."""
        result = file_store.delete("nonexistent")
        assert result is False

    def test_count(self, file_store, sample_transcription):
        """Test counting records."""
        assert file_store.count() == 0

        file_store.create(sample_transcription)
        assert file_store.count() == 1

    def test_clear(self, file_store, sample_transcription):
        """Test clearing all records."""
        file_store.create(sample_transcription)
        assert file_store.count() == 1

        file_store.clear()
        assert file_store.count() == 0

    def test_duplicate_id_raises_error(self, file_store, sample_transcription):
        """Test that duplicate ID raises DuplicateIdError."""
        file_store.create(sample_transcription)

        with pytest.raises(DuplicateIdError):
            file_store.create(sample_transcription)

    def test_max_records_exceeded_raises_error(self, sample_transcription):
        """Test that exceeding max_records raises MaxRecordsExceededError."""
        fd, path = tempfile.mkstemp(suffix='.json')
        os.close(fd)

        try:
            store = FileStore(file_path=path, max_records=1)
            store.create(sample_transcription)

            with pytest.raises(MaxRecordsExceededError):
                store.create({
                    "id": "another-id",
                    "timestamp": "2026-01-16T12:00:00Z",
                    "content": "Content"
                })
        finally:
            if os.path.exists(path):
                os.unlink(path)

    def test_create_without_id_raises_error(self, file_store):
        """Test that creating without ID raises ValueError."""
        with pytest.raises(ValueError):
            file_store.create({"content": "No ID"})

    def test_persistence(self, sample_transcription):
        """Test that data persists across store instances."""
        fd, path = tempfile.mkstemp(suffix='.json')
        os.close(fd)

        try:
            # Create data with first instance
            store1 = FileStore(file_path=path)
            store1.create(sample_transcription)

            # Read with second instance
            store2 = FileStore(file_path=path)
            retrieved = store2.get_by_id(sample_transcription['id'])

            assert retrieved['id'] == sample_transcription['id']
        finally:
            if os.path.exists(path):
                os.unlink(path)

    def test_handles_corrupted_file(self):
        """Test that corrupted JSON file is handled gracefully."""
        fd, path = tempfile.mkstemp(suffix='.json')

        try:
            # Write corrupted JSON
            with os.fdopen(fd, 'w') as f:
                f.write('not valid json{{{')

            store = FileStore(file_path=path)

            # Should return empty list, not crash
            assert store.get_all() == []
            assert store.count() == 0
        finally:
            if os.path.exists(path):
                os.unlink(path)

    def test_handles_missing_file(self):
        """Test that missing file is handled gracefully."""
        path = '/tmp/nonexistent_test_file_12345.json'

        # Ensure file doesn't exist
        if os.path.exists(path):
            os.unlink(path)

        try:
            store = FileStore(file_path=path)

            # File should be created
            assert os.path.exists(path)
            assert store.get_all() == []
        finally:
            if os.path.exists(path):
                os.unlink(path)


# ============================================================================
# Storage Factory Tests
# ============================================================================

class TestStorageFactory:
    """Tests for the storage factory function."""

    def test_create_memory_store(self):
        """Test creating in-memory store via factory."""
        store = create_store("memory")
        assert isinstance(store, InMemoryStore)

    def test_create_file_store(self):
        """Test creating file store via factory."""
        fd, path = tempfile.mkstemp(suffix='.json')
        os.close(fd)

        try:
            store = create_store("file", file_path=path)
            assert isinstance(store, FileStore)
        finally:
            if os.path.exists(path):
                os.unlink(path)

    def test_create_with_max_records(self):
        """Test creating store with custom max_records."""
        store = create_store("memory", max_records=100)
        assert store.max_records == 100

    def test_unknown_type_raises_error(self):
        """Test that unknown storage type raises ValueError."""
        with pytest.raises(ValueError):
            create_store("unknown_type")


# ============================================================================
# Storage Error Classes Tests
# ============================================================================

class TestStorageErrors:
    """Tests for custom storage error classes."""

    def test_storage_error_is_exception(self):
        """Test that StorageError is an Exception."""
        error = StorageError("Test error")
        assert isinstance(error, Exception)

    def test_duplicate_id_error_message(self):
        """Test DuplicateIdError message."""
        error = DuplicateIdError("Duplicate ID: test-id")
        assert "test-id" in str(error)

    def test_record_not_found_error_message(self):
        """Test RecordNotFoundError message."""
        error = RecordNotFoundError("Record not found: test-id")
        assert "test-id" in str(error)

    def test_max_records_exceeded_error_message(self):
        """Test MaxRecordsExceededError message."""
        error = MaxRecordsExceededError("Max 500 exceeded")
        assert "500" in str(error)


# ============================================================================
# Additional Edge Case Tests
# ============================================================================

class TestEdgeCases:
    """Tests for edge cases and boundary conditions."""

    def test_create_with_empty_content(self, client):
        """Test creating transcription with empty content."""
        response = client.post(
            '/transcriptions',
            data=json.dumps({
                "id": "empty-content",
                "timestamp": "2026-01-16T12:00:00Z",
                "content": ""
            }),
            content_type='application/json'
        )

        assert response.status_code == 201

    def test_create_with_special_characters_in_id(self, client):
        """Test creating transcription with special characters in ID."""
        response = client.post(
            '/transcriptions',
            data=json.dumps({
                "id": "test-!@#$%^&*()_+-={}[]|:;<>,.?/~`",
                "timestamp": "2026-01-16T12:00:00Z",
                "content": "Special ID test"
            }),
            content_type='application/json'
        )

        assert response.status_code == 201

    def test_create_with_unicode_content(self, client):
        """Test creating transcription with unicode content."""
        response = client.post(
            '/transcriptions',
            data=json.dumps({
                "id": "unicode-test",
                "timestamp": "2026-01-16T12:00:00Z",
                "content": "Unicode: 日本語 中文 한국어 العربية 🎉🚀"
            }),
            content_type='application/json'
        )

        assert response.status_code == 201
        data = json.loads(response.data)
        assert "日本語" in data['content']

    def test_create_with_very_long_content(self, client):
        """Test creating transcription with very long content."""
        long_content = "x" * 100000
        response = client.post(
            '/transcriptions',
            data=json.dumps({
                "id": "long-content",
                "timestamp": "2026-01-16T12:00:00Z",
                "content": long_content
            }),
            content_type='application/json'
        )

        assert response.status_code == 201

    def test_update_preserves_unmentioned_fields(self, client, sample_transcription):
        """Test that update preserves fields not in the request."""
        client.post('/transcriptions', data=json.dumps(sample_transcription), content_type='application/json')

        response = client.put(
            f'/transcriptions/{sample_transcription["id"]}',
            data=json.dumps({"content": "Only updating content"}),
            content_type='application/json'
        )

        assert response.status_code == 200
        data = json.loads(response.data)
        assert data['content'] == 'Only updating content'
        assert data['author'] == sample_transcription['author']
        assert data['tags'] == sample_transcription['tags']

    def test_timestamp_with_timezone(self, client):
        """Test creating transcription with timezone-aware timestamp."""
        response = client.post(
            '/transcriptions',
            data=json.dumps({
                "id": "timezone-test",
                "timestamp": "2026-01-16T12:00:00+05:30",
                "content": "Timezone test"
            }),
            content_type='application/json'
        )

        assert response.status_code == 201

    def test_validation_with_non_dict_body(self, client):
        """Test validation when body is not a dict."""
        response = client.post(
            '/transcriptions',
            data=json.dumps(["not", "a", "dict"]),
            content_type='application/json'
        )

        assert response.status_code == 400
        data = json.loads(response.data)
        assert 'object' in data['details'].lower()


# ============================================================================
# Additional Coverage Tests
# ============================================================================

class TestAdditionalValidation:
    """Additional validation tests for better coverage."""

    def test_create_invalid_timestamp_type(self, client):
        """Test that non-string timestamp returns 400."""
        response = client.post(
            '/transcriptions',
            data=json.dumps({
                "id": "test-001",
                "timestamp": 12345678,
                "content": "Test content"
            }),
            content_type='application/json'
        )

        assert response.status_code == 400
        data = json.loads(response.data)
        assert 'timestamp' in data['details']
        assert 'string' in data['details']

    def test_create_invalid_content_type_field(self, client):
        """Test that non-string content returns 400."""
        response = client.post(
            '/transcriptions',
            data=json.dumps({
                "id": "test-001",
                "timestamp": "2026-01-16T12:00:00Z",
                "content": 12345
            }),
            content_type='application/json'
        )

        assert response.status_code == 400
        data = json.loads(response.data)
        assert 'content' in data['details']

    def test_create_invalid_author_type(self, client):
        """Test that non-string author returns 400."""
        response = client.post(
            '/transcriptions',
            data=json.dumps({
                "id": "test-001",
                "timestamp": "2026-01-16T12:00:00Z",
                "content": "Test content",
                "author": 12345
            }),
            content_type='application/json'
        )

        assert response.status_code == 400
        data = json.loads(response.data)
        assert 'author' in data['details']


class TestStorageExceptions:
    """Tests for storage exception handling in API endpoints."""

    def test_list_storage_exception(self, client):
        """Test that storage exceptions in list are handled."""
        from app import store
        original_get_all = store.get_all

        def mock_get_all():
            raise Exception("Storage failure")

        store.get_all = mock_get_all
        try:
            response = client.get('/transcriptions')
            assert response.status_code == 500
            data = json.loads(response.data)
            assert data['error'] == 'Storage Error'
        finally:
            store.get_all = original_get_all

    def test_get_storage_exception(self, client):
        """Test that storage exceptions in get are handled."""
        from app import store
        original_get_by_id = store.get_by_id

        def mock_get_by_id(record_id):
            raise Exception("Storage failure")

        store.get_by_id = mock_get_by_id
        try:
            response = client.get('/transcriptions/test-id')
            assert response.status_code == 500
            data = json.loads(response.data)
            assert data['error'] == 'Storage Error'
        finally:
            store.get_by_id = original_get_by_id

    def test_create_storage_exception(self, client):
        """Test that storage exceptions in create are handled."""
        from app import store
        original_create = store.create

        def mock_create(data):
            raise Exception("Storage failure")

        store.create = mock_create
        try:
            response = client.post(
                '/transcriptions',
                data=json.dumps({
                    "id": "test-001",
                    "timestamp": "2026-01-16T12:00:00Z",
                    "content": "Test content"
                }),
                content_type='application/json'
            )
            assert response.status_code == 500
            data = json.loads(response.data)
            assert data['error'] == 'Storage Error'
        finally:
            store.create = original_create

    def test_update_storage_exception(self, client, sample_transcription):
        """Test that storage exceptions in update are handled."""
        # First create a record
        client.post('/transcriptions', data=json.dumps(sample_transcription), content_type='application/json')

        from app import store
        original_update = store.update

        def mock_update(record_id, data):
            raise Exception("Storage failure")

        store.update = mock_update
        try:
            response = client.put(
                f'/transcriptions/{sample_transcription["id"]}',
                data=json.dumps({"content": "Updated content"}),
                content_type='application/json'
            )
            assert response.status_code == 500
            data = json.loads(response.data)
            assert data['error'] == 'Storage Error'
        finally:
            store.update = original_update

    def test_delete_storage_exception(self, client, sample_transcription):
        """Test that storage exceptions in delete are handled."""
        # First create a record
        client.post('/transcriptions', data=json.dumps(sample_transcription), content_type='application/json')

        from app import store
        original_delete = store.delete

        def mock_delete(record_id):
            raise Exception("Storage failure")

        store.delete = mock_delete
        try:
            response = client.delete(f'/transcriptions/{sample_transcription["id"]}')
            assert response.status_code == 500
            data = json.loads(response.data)
            assert data['error'] == 'Storage Error'
        finally:
            store.delete = original_delete


class TestFileStoreEdgeCases:
    """Additional tests for FileStore edge cases."""

    def test_file_store_with_non_dict_json(self):
        """Test that FileStore handles JSON file with array instead of dict."""
        fd, path = tempfile.mkstemp(suffix='.json')

        try:
            # Write an array instead of dict
            with os.fdopen(fd, 'w') as f:
                json.dump(["not", "a", "dict"], f)

            store = FileStore(file_path=path)

            # Should return empty list
            assert store.get_all() == []
            assert store.count() == 0
        finally:
            if os.path.exists(path):
                os.unlink(path)


class TestFileStorageConfig:
    """Tests for file storage configuration."""

    def test_file_storage_type_config(self):
        """Test that file storage type works with config."""
        fd, path = tempfile.mkstemp(suffix='.json')
        os.close(fd)

        try:
            store = FileStore(file_path=path, max_records=100)
            assert store.max_records == 100
            assert store.file_path == path
        finally:
            if os.path.exists(path):
                os.unlink(path)
