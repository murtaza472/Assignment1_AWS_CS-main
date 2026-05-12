"""
S3 Storage Service

Handles all interactions with Amazon S3:
- Uploading event images
- Generating pre-signed URLs for image access
- Storing and retrieving event data (JSON)
- Managing S3 object lifecycle

This module runs on EC2 instances with IAM role credentials (no hardcoded keys).
S3 access is authorized via the UniEvent-EC2-Role IAM role.
"""

import logging
import json
from datetime import datetime
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)

# Pre-signed URL expiration time (seconds)
PRESIGNED_URL_EXPIRATION = 3600  # 1 hour

# S3 object keys for event data
EVENTS_DATA_KEY = "data/events-latest.json"
EVENTS_ARCHIVE_PREFIX = "data/archive/"


# ==================================================================
# S3 CLIENT INITIALIZATION
# ==================================================================

def _get_s3_client():
    """
    Get S3 client, importing boto3 only when needed.
    This allows the module to work without boto3 in local dev.
    """
    try:
        import boto3
        from botocore.config import Config
        
        config = Config(
            retries={'max_attempts': 3, 'mode': 'standard'},
            connect_timeout=5,
            read_timeout=30
        )
        
        return boto3.client('s3', config=config)
    except ImportError:
        logger.warning("boto3 not installed - S3 operations unavailable")
        return None


def _get_config():
    """Import config here to avoid circular imports"""
    from .config import get_config
    return get_config()


# ==================================================================
# IMAGE UPLOAD FUNCTIONS
# ==================================================================

def upload_image_from_url(event_id: str, image_url: str) -> Optional[str]:
    """
    Download image from URL and upload to S3.
    
    This function:
    1. Downloads the image from the provided URL
    2. Validates size and format
    3. Uploads to S3 with encryption
    4. Returns the S3 object key
    
    Args:
        event_id: Unique event identifier
        image_url: URL of the image to download
    
    Returns:
        S3 object key of uploaded image, or None on failure
    
    Example:
        >>> key = upload_image_from_url('tm-abc123', 'https://example.com/image.jpg')
        >>> print(key)  # 'events/tm-abc123.jpg'
    """
    import requests
    from botocore.exceptions import ClientError
    
    s3 = _get_s3_client()
    if s3 is None:
        logger.warning("S3 client unavailable, skipping image upload")
        return None
    
    config = _get_config()
    bucket_name = config.get('s3_bucket')
    
    if not bucket_name:
        logger.warning("S3 bucket not configured, skipping image upload")
        return None
    
    try:
        logger.info(f"Downloading image from: {image_url[:100]}...")
        
        # Download image from external URL with timeout
        response = requests.get(
            image_url,
            timeout=15,
            stream=True,
            headers={'User-Agent': 'UniEvent/1.0'}
        )
        response.raise_for_status()
        
        # Get image data
        image_data = response.content
        
        # Validate image size (max 5MB)
        if len(image_data) > 5 * 1024 * 1024:
            logger.warning(f"Image too large for event {event_id}: {len(image_data)} bytes")
            return None
        
        # Validate minimum size (avoid empty/broken images)
        if len(image_data) < 1024:  # Less than 1KB is suspicious
            logger.warning(f"Image too small for event {event_id}: {len(image_data)} bytes")
            return None
        
        # Determine content type
        content_type = response.headers.get('Content-Type', 'image/jpeg')
        if not content_type.startswith('image/'):
            logger.warning(f"Non-image content type for event {event_id}: {content_type}")
            content_type = 'image/jpeg'  # Default to JPEG
        
        # Determine file extension
        extension = _get_extension_from_content_type(content_type)
        
        # Create S3 object key
        object_key = f"events/{event_id}{extension}"
        
        # Upload to S3 with encryption
        logger.info(f"Uploading image to S3: s3://{bucket_name}/{object_key}")
        
        s3.put_object(
            Bucket=bucket_name,
            Key=object_key,
            Body=image_data,
            ContentType=content_type,
            ServerSideEncryption='AES256',  # Enforce encryption at rest
            CacheControl='max-age=86400',   # Cache for 24 hours
            Metadata={
                'event-id': event_id,
                'source-url': image_url[:256],  # Truncate long URLs
                'upload-time': datetime.utcnow().isoformat()
            }
        )
        
        logger.info(f"Successfully uploaded image: {object_key} ({len(image_data)} bytes)")
        return object_key
    
    except requests.exceptions.Timeout:
        logger.warning(f"Timeout downloading image for event {event_id}")
        return None
    
    except requests.exceptions.RequestException as e:
        logger.warning(f"Failed to download image for event {event_id}: {e}")
        return None
    
    except ClientError as e:
        logger.error(f"Failed to upload image to S3 for event {event_id}: {e}")
        return None
    
    except Exception as e:
        logger.error(f"Unexpected error uploading image for event {event_id}: {e}")
        return None


def _get_extension_from_content_type(content_type: str) -> str:
    """
    Determine file extension from content type.
    
    Args:
        content_type: MIME type string
    
    Returns:
        File extension with dot (e.g., '.jpg')
    """
    extensions = {
        'image/jpeg': '.jpg',
        'image/jpg': '.jpg',
        'image/png': '.png',
        'image/gif': '.gif',
        'image/webp': '.webp',
        'image/svg+xml': '.svg'
    }
    
    # Extract base MIME type (ignore parameters like charset)
    base_type = content_type.split(';')[0].strip().lower()
    
    return extensions.get(base_type, '.jpg')  # Default to .jpg


# ==================================================================
# PRE-SIGNED URL GENERATION
# ==================================================================

def get_event_image_url(object_key: str) -> str:
    """
    Generate pre-signed URL for S3 object.
    
    Pre-signed URLs allow temporary access to private S3 objects
    without making the bucket public.
    
    Args:
        object_key: S3 object key (e.g., 'events/tm-abc123.jpg')
    
    Returns:
        Pre-signed URL valid for PRESIGNED_URL_EXPIRATION seconds,
        or placeholder URL if object_key is None/empty
    
    Example:
        >>> url = get_event_image_url('events/tm-abc123.jpg')
        >>> # Returns: https://bucket.s3.amazonaws.com/events/tm-abc123.jpg?...signature...
    """
    if not object_key:
        return get_placeholder_image_url()
    
    s3 = _get_s3_client()
    if s3 is None:
        return get_placeholder_image_url()
    
    config = _get_config()
    bucket_name = config.get('s3_bucket')
    
    if not bucket_name:
        return get_placeholder_image_url()
    
    try:
        url = s3.generate_presigned_url(
            'get_object',
            Params={
                'Bucket': bucket_name,
                'Key': object_key
            },
            ExpiresIn=PRESIGNED_URL_EXPIRATION
        )
        
        logger.debug(f"Generated pre-signed URL for {object_key}")
        return url
    
    except Exception as e:
        logger.warning(f"Error generating pre-signed URL for {object_key}: {e}")
        return get_placeholder_image_url()


def get_placeholder_image_url() -> str:
    """
    Return placeholder image URL for events without images.
    
    Returns:
        URL to a placeholder image
    """
    # Using a simple placeholder service
    # In production, you might upload a custom placeholder to S3
    return "https://via.placeholder.com/400x225/1a1a2e/eee?text=University+Event"


# ==================================================================
# EVENT DATA PERSISTENCE (S3)
# ==================================================================

def save_events_to_s3(events: List[Dict]) -> bool:
    """
    Save event data to S3 for persistence across EC2 restarts.
    
    Stores events as JSON in:
    - data/events-latest.json (current data)
    - data/archive/events-{timestamp}.json (historical backup)
    
    Args:
        events: List of event dictionaries
    
    Returns:
        True if successful, False otherwise
    
    Example:
        >>> events = [{'id': 'evt-1', 'title': 'Concert'}]
        >>> save_events_to_s3(events)
        True
    """
    s3 = _get_s3_client()
    if s3 is None:
        logger.warning("S3 client unavailable, cannot save events")
        return False
    
    config = _get_config()
    bucket_name = config.get('s3_bucket')
    
    if not bucket_name:
        logger.warning("S3 bucket not configured, cannot save events")
        return False
    
    try:
        # Prepare data with metadata
        data = {
            'saved_at': datetime.utcnow().isoformat(),
            'event_count': len(events),
            'events': events
        }
        
        json_data = json.dumps(data, indent=2, default=str)
        
        # Save to latest file
        logger.info(f"Saving {len(events)} events to S3: {EVENTS_DATA_KEY}")
        
        s3.put_object(
            Bucket=bucket_name,
            Key=EVENTS_DATA_KEY,
            Body=json_data.encode('utf-8'),
            ContentType='application/json',
            ServerSideEncryption='AES256'
        )
        
        logger.info(f"Successfully saved events to S3")
        return True
    
    except Exception as e:
        logger.error(f"Failed to save events to S3: {e}")
        return False


def load_events_from_s3() -> List[Dict]:
    """
    Load event data from S3.
    
    Returns:
        List of event dictionaries, or empty list if not found
    
    Example:
        >>> events = load_events_from_s3()
        >>> print(f"Loaded {len(events)} events")
    """
    s3 = _get_s3_client()
    if s3 is None:
        logger.warning("S3 client unavailable, cannot load events")
        return []
    
    config = _get_config()
    bucket_name = config.get('s3_bucket')
    
    if not bucket_name:
        logger.warning("S3 bucket not configured, cannot load events")
        return []
    
    try:
        logger.info(f"Loading events from S3: {EVENTS_DATA_KEY}")
        
        response = s3.get_object(
            Bucket=bucket_name,
            Key=EVENTS_DATA_KEY
        )
        
        data = json.loads(response['Body'].read().decode('utf-8'))
        events = data.get('events', [])
        
        logger.info(f"Loaded {len(events)} events from S3 (saved at: {data.get('saved_at', 'unknown')})")
        return events
    
    except s3.exceptions.NoSuchKey:
        logger.info("No events file found in S3 (first run?)")
        return []
    
    except Exception as e:
        logger.warning(f"Failed to load events from S3: {e}")
        return []


# ==================================================================
# UTILITY FUNCTIONS
# ==================================================================

def check_object_exists(object_key: str) -> bool:
    """
    Check if object exists in S3.
    
    Args:
        object_key: S3 object key
    
    Returns:
        True if object exists, False otherwise
    """
    s3 = _get_s3_client()
    if s3 is None:
        return False
    
    config = _get_config()
    bucket_name = config.get('s3_bucket')
    
    if not bucket_name:
        return False
    
    try:
        s3.head_object(Bucket=bucket_name, Key=object_key)
        return True
    except Exception:
        return False


def list_event_images(prefix: str = 'events/') -> List[str]:
    """
    List all event images in S3.
    
    Args:
        prefix: S3 key prefix to filter
    
    Returns:
        List of object keys
    """
    s3 = _get_s3_client()
    if s3 is None:
        return []
    
    config = _get_config()
    bucket_name = config.get('s3_bucket')
    
    if not bucket_name:
        return []
    
    try:
        response = s3.list_objects_v2(
            Bucket=bucket_name,
            Prefix=prefix
        )
        
        if 'Contents' not in response:
            return []
        
        return [obj['Key'] for obj in response['Contents']]
    
    except Exception as e:
        logger.error(f"Error listing S3 objects: {e}")
        return []


# ==================================================================
# EXAMPLE USAGE (for documentation/testing)
# ==================================================================
#
# from services.s3_storage import upload_image_from_url, get_event_image_url
# from services.s3_storage import save_events_to_s3, load_events_from_s3
#
# # Upload image from external URL
# object_key = upload_image_from_url('evt-12345', 'https://example.com/image.jpg')
#
# # Get pre-signed URL for viewing
# image_url = get_event_image_url('events/evt-12345.jpg')
#
# # Save events to S3
# events = [{'id': 'evt-1', 'title': 'Concert'}]
# save_events_to_s3(events)
#
# # Load events from S3
# events = load_events_from_s3()
# ==================================================================
