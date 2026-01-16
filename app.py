"""
Meeting Transcription JSON Storage API.

A Flask-based REST API for storing and managing meeting transcriptions.

TODO: Add authentication/authorization (JWT, OAuth2)
TODO: Add rate limiting
TODO: Add request validation middleware
TODO: Add logging and monitoring
TODO: Add pagination for large result sets
TODO: Add search/filtering capabilities
"""

import os
from datetime import datetime
from functools import wraps
from typing import Any, Callable, Dict, Tuple

from flask import Flask, jsonify, request, Response

from storage import (
    TranscriptionStore,
    create_store,
    DuplicateIdError,
    MaxRecordsExceededError,
)


# Create Flask application
app = Flask(__name__)

# Configuration with environment variable overrides
app.config['STORAGE_TYPE'] = os.environ.get('STORAGE_TYPE', 'memory')
app.config['STORAGE_FILE'] = os.environ.get(
    'STORAGE_FILE', 'transcriptions.json'
)
app.config['MAX_RECORDS'] = int(os.environ.get('MAX_RECORDS', '500'))

# Initialize storage backend
_store_kwargs = {'max_records': app.config['MAX_RECORDS']}
if app.config['STORAGE_TYPE'] == 'file':
    _store_kwargs['file_path'] = app.config['STORAGE_FILE']

store: TranscriptionStore = create_store(
    storage_type=app.config['STORAGE_TYPE'],
    **_store_kwargs
)

# Required fields for transcription records
REQUIRED_FIELDS = {'id', 'timestamp', 'content'}
OPTIONAL_FIELDS = {'author', 'tags'}
ALL_FIELDS = REQUIRED_FIELDS | OPTIONAL_FIELDS


def json_response(data: Any, status: int = 200) -> Tuple[Response, int]:
    """
    Create a JSON response with the given data and status code.

    Args:
        data: Data to serialize as JSON
        status: HTTP status code (default: 200)

    Returns:
        Tuple of (Response, status_code)
    """
    response = jsonify(data)
    response.headers['Content-Type'] = 'application/json'
    return response, status


def error_response(
    error: str, details: str, status: int = 400
) -> Tuple[Response, int]:
    """
    Create a standardized error response.

    Args:
        error: Short error description
        details: Detailed error message
        status: HTTP status code (default: 400)

    Returns:
        Tuple of (Response, status_code)
    """
    return json_response({'error': error, 'details': details}, status)


def validate_json(f: Callable) -> Callable:
    """
    Decorator to validate that the request contains valid JSON.

    Returns 400 Bad Request if JSON is invalid or missing.
    """
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not request.is_json:
            return error_response(
                'Invalid Content-Type',
                'Request must have Content-Type: application/json',
                400
            )
        try:
            # Attempt to parse JSON
            request.get_json(force=True)
        except Exception as e:
            return error_response(
                'Invalid JSON',
                f'Failed to parse JSON: {str(e)}',
                400
            )
        return f(*args, **kwargs)
    return decorated_function


def validate_transcription_data(
    data: Dict[str, Any], require_all: bool = True
) -> Tuple[bool, str]:
    """
    Validate transcription data.

    Args:
        data: The data to validate
        require_all: If True, all required fields must be present

    Returns:
        Tuple of (is_valid, error_message)
    """
    if not isinstance(data, dict):
        return False, "Request body must be a JSON object"

    if require_all:
        # Check for required fields
        missing = REQUIRED_FIELDS - set(data.keys())
        if missing:
            return False, f"Field `{list(missing)[0]}` is required."

    # Validate field types
    if 'id' in data and not isinstance(data['id'], str):
        return False, "Field 'id' must be a string"

    if 'timestamp' in data:
        if not isinstance(data['timestamp'], str):
            return False, "Field 'timestamp' must be a string"
        # Validate timestamp format (basic check)
        try:
            # Try parsing as ISO format
            datetime.fromisoformat(data['timestamp'].replace('Z', '+00:00'))
        except ValueError:
            return False, "Field 'timestamp' must be ISO 8601 format"

    if 'content' in data and not isinstance(data['content'], str):
        return False, "Field 'content' must be a string"

    if 'author' in data:
        if data['author'] is not None and not isinstance(data['author'], str):
            return False, "Field 'author' must be a string or null"

    if 'tags' in data:
        if data['tags'] is not None:
            if not isinstance(data['tags'], list):
                return False, "Field 'tags' must be an array or null"
            if not all(isinstance(tag, str) for tag in data['tags']):
                return False, "All items in 'tags' must be strings"

    return True, ""


# ============================================================================
# Error Handlers
# ============================================================================

@app.errorhandler(400)
def bad_request(e):
    """Handle 400 Bad Request errors."""
    return error_response('Bad Request', str(e.description), 400)


@app.errorhandler(404)
def not_found(e):
    """Handle 404 Not Found errors."""
    return error_response(
        'Not Found', 'The requested resource was not found', 404
    )


@app.errorhandler(405)
def method_not_allowed(e):
    """Handle 405 Method Not Allowed errors."""
    return error_response(
        'Method Not Allowed',
        'The method is not allowed for this endpoint',
        405
    )


@app.errorhandler(500)
def internal_error(e):
    """Handle 500 Internal Server Error."""
    return error_response(
        'Internal Server Error', 'An unexpected error occurred', 500
    )


# ============================================================================
# API Endpoints
# ============================================================================

@app.route('/', methods=['GET'])
def index():
    """
    API root endpoint.

    Returns basic API information.
    """
    return json_response({
        'name': 'Meeting Transcription API',
        'version': '1.0.0',
        'endpoints': {
            'transcriptions': '/transcriptions',
            'health': '/health'
        }
    })


@app.route('/health', methods=['GET'])
def health_check():
    """
    Health check endpoint.

    Returns the current status of the API.

    TODO: Add storage backend health check
    TODO: Add external dependency checks
    """
    return json_response({
        'status': 'healthy',
        'storage_type': app.config['STORAGE_TYPE'],
        'record_count': store.count(),
        'max_records': app.config['MAX_RECORDS']
    })


@app.route('/transcriptions', methods=['GET'])
def list_transcriptions():
    """
    List all transcriptions.

    Returns:
        JSON array of all transcription records

    TODO: Add pagination (limit, offset)
    TODO: Add sorting options
    TODO: Add filtering by date range, author, tags
    """
    try:
        transcriptions = store.get_all()
        return json_response(transcriptions)
    except Exception as e:
        return error_response('Storage Error', str(e), 500)


@app.route('/transcriptions/<record_id>', methods=['GET'])
def get_transcription(record_id: str):
    """
    Get a single transcription by ID.

    Args:
        record_id: The unique identifier of the transcription

    Returns:
        JSON object of the transcription record

    Errors:
        404: Transcription not found
    """
    try:
        transcription = store.get_by_id(record_id)
        if transcription is None:
            return error_response(
                'Not Found',
                f"No transcription found with id '{record_id}'.",
                404
            )
        return json_response(transcription)
    except Exception as e:
        return error_response('Storage Error', str(e), 500)


@app.route('/transcriptions', methods=['POST'])
@validate_json
def create_transcription():
    """
    Create a new transcription.

    Request Body:
        {
            "id": "unique-id",
            "timestamp": "2026-01-16T12:00:00Z",
            "content": "Meeting transcription text...",
            "author": "John Doe" (optional),
            "tags": ["tag1", "tag2"] (optional)
        }

    Returns:
        201: Created transcription record

    Errors:
        400: Invalid data or max records exceeded
        409: Duplicate ID
    """
    try:
        data = request.get_json()

        # Validate data
        is_valid, error_msg = validate_transcription_data(
            data, require_all=True
        )
        if not is_valid:
            return error_response('Missing required fields', error_msg, 400)

        # Create the record
        transcription = store.create(data)
        return json_response(transcription, 201)

    except DuplicateIdError:
        record_id = data.get('id', 'unknown')
        return error_response(
            'Duplicate transcription ID',
            f"A transcription with id '{record_id}' already exists.",
            409
        )
    except MaxRecordsExceededError as e:
        return error_response('Limit Exceeded', str(e), 400)
    except Exception as e:
        return error_response('Storage Error', str(e), 500)


@app.route('/transcriptions/<record_id>', methods=['PUT'])
@validate_json
def update_transcription(record_id: str):
    """
    Update an existing transcription.

    Args:
        record_id: The unique identifier of the transcription

    Request Body:
        Partial or full transcription data (id cannot be changed)

    Returns:
        200: Updated transcription record

    Errors:
        400: Invalid data
        404: Transcription not found
    """
    try:
        data = request.get_json()

        # Validate data (don't require all fields for update)
        is_valid, error_msg = validate_transcription_data(
            data, require_all=False
        )
        if not is_valid:
            return error_response('Validation Error', error_msg, 400)

        # Prevent ID change attempt
        if 'id' in data and data['id'] != record_id:
            return error_response(
                'Validation Error',
                "Cannot change the 'id' field",
                400
            )

        # Update the record
        transcription = store.update(record_id, data)
        if transcription is None:
            return error_response(
                'Not Found',
                f"No transcription found with id '{record_id}' .",
                404
            )

        return json_response(transcription)

    except Exception as e:
        return error_response('Storage Error', str(e), 500)


@app.route('/transcriptions/<record_id>', methods=['DELETE'])
def delete_transcription(record_id: str):
    """
    Delete a transcription.

    Args:
        record_id: The unique identifier of the transcription

    Returns:
        200: JSON with result and deleted id

    Errors:
        404: Transcription not found
    """
    try:
        deleted = store.delete(record_id)
        if not deleted:
            return error_response(
                'Not Found',
                f"No transcription found with id '{record_id}'",
                404
            )

        return json_response({'result': 'deleted', 'id': record_id})

    except Exception as e:
        return error_response('Storage Error', str(e), 500)


# ============================================================================
# Application Entry Point
# ============================================================================

if __name__ == '__main__':
    # TODO: Use production WSGI server (gunicorn, uWSGI)
    # TODO: Enable HTTPS in production
    # TODO: Configure logging

    print("Starting Meeting Transcription API...")
    print(f"Storage Type: {app.config['STORAGE_TYPE']}")
    print(f"Max Records: {app.config['MAX_RECORDS']}")

    app.run(
        host=os.environ.get('HOST', '0.0.0.0'),
        port=int(os.environ.get('PORT', '3000')),
        debug=os.environ.get('DEBUG', 'false').lower() == 'true'
    )
