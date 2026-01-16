"""
Storage backends for Meeting Transcription API.

This module provides abstract and concrete storage implementations
for persisting meeting transcriptions.

TODO: Add database backend support (PostgreSQL, MongoDB)
TODO: Add cloud storage support (S3, GCS)
TODO: Add caching layer (Redis)
"""

import json
import os
import tempfile
import threading
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional

# Platform-specific file locking
try:
    import fcntl
    HAS_FCNTL = True
except ImportError:
    # Windows fallback
    HAS_FCNTL = False


class StorageError(Exception):
    """Base exception for storage operations."""
    pass


class DuplicateIdError(StorageError):
    """Raised when attempting to create a record with an existing ID."""
    pass


class RecordNotFoundError(StorageError):
    """Raised when a record is not found."""
    pass


class MaxRecordsExceededError(StorageError):
    """Raised when the maximum number of records is exceeded."""
    pass


class TranscriptionStore(ABC):
    """
    Abstract base class for transcription storage backends.

    All storage implementations must inherit from this class and
    implement the abstract methods.
    """

    def __init__(self, max_records: int = 500):
        """
        Initialize the store.

        Args:
            max_records: Maximum number of records allowed (default: 500)
        """
        self.max_records = max_records

    @abstractmethod
    def get_all(self) -> List[Dict[str, Any]]:
        """
        Retrieve all transcriptions.

        Returns:
            List of all transcription records
        """
        pass

    @abstractmethod
    def get_by_id(self, record_id: str) -> Optional[Dict[str, Any]]:
        """
        Retrieve a transcription by ID.

        Args:
            record_id: The unique identifier of the transcription

        Returns:
            The transcription record if found, None otherwise
        """
        pass

    @abstractmethod
    def create(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Create a new transcription.

        Args:
            data: The transcription data (must include 'id')

        Returns:
            The created transcription record

        Raises:
            DuplicateIdError: If a record with the same ID exists
            MaxRecordsExceededError: If max_records limit is reached
        """
        pass

    @abstractmethod
    def update(
        self, record_id: str, data: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        """
        Update an existing transcription.

        Args:
            record_id: The unique identifier of the transcription
            data: The updated transcription data

        Returns:
            The updated transcription record if found, None otherwise
        """
        pass

    @abstractmethod
    def delete(self, record_id: str) -> bool:
        """
        Delete a transcription.

        Args:
            record_id: The unique identifier of the transcription

        Returns:
            True if the record was deleted, False if not found
        """
        pass

    @abstractmethod
    def count(self) -> int:
        """
        Get the total number of transcriptions.

        Returns:
            The count of transcription records
        """
        pass

    @abstractmethod
    def clear(self) -> None:
        """
        Remove all transcriptions.

        Used primarily for testing purposes.
        """
        pass


class InMemoryStore(TranscriptionStore):
    """
    In-memory storage backend using Python dictionary.

    Thread-safe implementation suitable for development and testing.
    Data is lost when the application restarts.

    TODO: Add TTL/expiration for records
    TODO: Add LRU eviction when approaching max_records
    """

    def __init__(self, max_records: int = 500):
        """
        Initialize the in-memory store.

        Args:
            max_records: Maximum number of records allowed (default: 500)
        """
        super().__init__(max_records)
        self._data: Dict[str, Dict[str, Any]] = {}
        self._lock = threading.RLock()

    def get_all(self) -> List[Dict[str, Any]]:
        """Retrieve all transcriptions."""
        with self._lock:
            return list(self._data.values())

    def get_by_id(self, record_id: str) -> Optional[Dict[str, Any]]:
        """Retrieve a transcription by ID."""
        with self._lock:
            return self._data.get(record_id)

    def create(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Create a new transcription."""
        record_id = data.get('id')
        if not record_id:
            raise ValueError("Record must have an 'id' field")

        with self._lock:
            if record_id in self._data:
                raise DuplicateIdError(
                    f"Record with id '{record_id}' already exists"
                )

            if len(self._data) >= self.max_records:
                raise MaxRecordsExceededError(
                    f"Maximum number of records ({self.max_records}) exceeded"
                )

            self._data[record_id] = data.copy()
            return self._data[record_id]

    def update(
        self, record_id: str, data: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        """Update an existing transcription."""
        with self._lock:
            if record_id not in self._data:
                return None

            # Merge existing data with updates (preserve id)
            updated = self._data[record_id].copy()
            updated.update(data)
            updated['id'] = record_id  # Ensure ID cannot be changed
            self._data[record_id] = updated
            return self._data[record_id]

    def delete(self, record_id: str) -> bool:
        """Delete a transcription."""
        with self._lock:
            if record_id in self._data:
                del self._data[record_id]
                return True
            return False

    def count(self) -> int:
        """Get the total number of transcriptions."""
        with self._lock:
            return len(self._data)

    def clear(self) -> None:
        """Remove all transcriptions."""
        with self._lock:
            self._data.clear()


class FileStore(TranscriptionStore):
    """
    File-based storage backend using JSON file.

    Provides atomic writes using temp file + rename pattern.
    Uses exclusive file locking during write operations.

    TODO: Add backup/recovery mechanism
    TODO: Add compression for large files
    TODO: Add file integrity verification (checksums)
    """

    def __init__(
        self, file_path: str = "transcriptions.json", max_records: int = 500
    ):
        """
        Initialize the file-based store.

        Args:
            file_path: Path to the JSON storage file
            max_records: Maximum number of records allowed (default: 500)
        """
        super().__init__(max_records)
        self.file_path = file_path
        self._lock = threading.RLock()
        self._ensure_file_exists()

    def _ensure_file_exists(self) -> None:
        """Create the storage file if it doesn't exist."""
        if not os.path.exists(self.file_path):
            self._write_data({})

    def _read_data(self) -> Dict[str, Dict[str, Any]]:
        """
        Read data from the JSON file.

        Returns:
            Dictionary of transcription records keyed by ID
        """
        try:
            with open(self.file_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
                return data if isinstance(data, dict) else {}
        except (json.JSONDecodeError, FileNotFoundError):
            return {}

    def _write_data(self, data: Dict[str, Dict[str, Any]]) -> None:
        """
        Write data to the JSON file atomically.

        Uses temp file + rename pattern for atomic writes.
        Applies exclusive file locking during the operation.

        Args:
            data: Dictionary of transcription records to write
        """
        # Get the directory of the target file
        dir_path = os.path.dirname(self.file_path) or '.'

        # Create temp file in the same directory for atomic rename
        fd, temp_path = tempfile.mkstemp(
            suffix='.json',
            prefix='transcriptions_',
            dir=dir_path
        )

        try:
            with os.fdopen(fd, 'w', encoding='utf-8') as f:
                # Apply exclusive lock if available (Unix/Linux/macOS)
                if HAS_FCNTL:
                    fcntl.flock(f.fileno(), fcntl.LOCK_EX)

                try:
                    json.dump(data, f, indent=2, ensure_ascii=False)
                    f.flush()
                    os.fsync(f.fileno())
                finally:
                    # Release lock
                    if HAS_FCNTL:
                        fcntl.flock(f.fileno(), fcntl.LOCK_UN)

            # Atomic rename
            os.replace(temp_path, self.file_path)
        except Exception:
            # Clean up temp file on failure
            if os.path.exists(temp_path):
                os.unlink(temp_path)
            raise

    def get_all(self) -> List[Dict[str, Any]]:
        """Retrieve all transcriptions."""
        with self._lock:
            data = self._read_data()
            return list(data.values())

    def get_by_id(self, record_id: str) -> Optional[Dict[str, Any]]:
        """Retrieve a transcription by ID."""
        with self._lock:
            data = self._read_data()
            return data.get(record_id)

    def create(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Create a new transcription."""
        record_id = data.get('id')
        if not record_id:
            raise ValueError("Record must have an 'id' field")

        with self._lock:
            existing = self._read_data()

            if record_id in existing:
                raise DuplicateIdError(
                    f"Record with id '{record_id}' already exists"
                )

            if len(existing) >= self.max_records:
                raise MaxRecordsExceededError(
                    f"Maximum number of records ({self.max_records}) exceeded"
                )

            existing[record_id] = data.copy()
            self._write_data(existing)
            return existing[record_id]

    def update(
        self, record_id: str, data: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        """Update an existing transcription."""
        with self._lock:
            existing = self._read_data()

            if record_id not in existing:
                return None

            # Merge existing data with updates (preserve id)
            updated = existing[record_id].copy()
            updated.update(data)
            updated['id'] = record_id  # Ensure ID cannot be changed
            existing[record_id] = updated
            self._write_data(existing)
            return existing[record_id]

    def delete(self, record_id: str) -> bool:
        """Delete a transcription."""
        with self._lock:
            existing = self._read_data()

            if record_id in existing:
                del existing[record_id]
                self._write_data(existing)
                return True
            return False

    def count(self) -> int:
        """Get the total number of transcriptions."""
        with self._lock:
            data = self._read_data()
            return len(data)

    def clear(self) -> None:
        """Remove all transcriptions."""
        with self._lock:
            self._write_data({})


def create_store(storage_type: str = "memory", **kwargs) -> TranscriptionStore:
    """
    Factory function to create a storage backend.

    Args:
        storage_type: Type of storage ("memory" or "file")
        **kwargs: Additional arguments passed to the store constructor

    Returns:
        A TranscriptionStore instance

    Raises:
        ValueError: If an unknown storage type is specified

    TODO: Add support for additional storage types (redis, postgres, mongodb)
    """
    if storage_type == "memory":
        return InMemoryStore(**kwargs)
    elif storage_type == "file":
        return FileStore(**kwargs)
    else:
        raise ValueError(f"Unknown storage type: {storage_type}")
