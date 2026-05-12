"""
Event Fetching Service - Ticketmaster Discovery API Integration

Fetches event data from Ticketmaster Discovery API v2,
processes and normalizes the data, and stores images in S3.

API Documentation: https://developer.ticketmaster.com/products-and-docs/apis/discovery-api/v2/

This module is designed to run on EC2 instances in private subnets.
Outbound requests go through NAT Gateway to reach the Ticketmaster API.
"""

import requests
import logging
import os
from datetime import datetime, timedelta
from typing import List, Dict, Optional
from dataclasses import dataclass, asdict
import json
import time

from .config import get_config
from .s3_storage import upload_image_from_url, save_events_to_s3, load_events_from_s3

logger = logging.getLogger(__name__)

# ==================================================================
# CONFIGURATION
# ==================================================================

# Ticketmaster Discovery API base URL
TICKETMASTER_BASE_URL = "https://app.ticketmaster.com/discovery/v2/events.json"

# In-memory cache for events
_events_cache: List[Dict] = []
_cache_timestamp: Optional[datetime] = None

# Cache TTL (Time To Live) in seconds - Default: 1 hour
CACHE_TTL = 3600

# Request timeout in seconds
REQUEST_TIMEOUT = 15

# Maximum retries for API requests
MAX_RETRIES = 3
RETRY_DELAY = 2  # seconds between retries


# ==================================================================
# DATA MODEL
# ==================================================================

@dataclass
class Event:
    """
    Normalized event data structure.
    All events are converted to this format regardless of source API.
    """
    id: str
    title: str
    date: str                    # YYYY-MM-DD format
    time: Optional[str]          # HH:MM format (24-hour)
    venue: str
    city: str
    description: str
    image_url: Optional[str]     # Original image URL from API
    image_key: Optional[str]     # S3 object key after upload
    category: str
    source: str                  # "ticketmaster" | "eventbrite" | etc.
    url: Optional[str]           # Link to original event page
    
    def to_dict(self) -> Dict:
        """Convert to dictionary for JSON serialization"""
        return asdict(self)


# ==================================================================
# MAIN API FUNCTIONS
# ==================================================================

def fetch_events_from_api(
    city: str = "New York",
    classification: str = "music",
    size: int = 30
) -> List[Dict]:
    """
    Fetch events from Ticketmaster Discovery API.
    
    This function:
    1. Makes authenticated request to Ticketmaster API
    2. Parses the nested JSON response
    3. Normalizes data into clean Event objects
    4. Optionally uploads images to S3
    5. Updates the in-memory cache
    
    Args:
        city: City name for filtering events (default: "New York")
        classification: Event category - music, sports, arts, etc.
        size: Number of events to fetch (max 200)
    
    Returns:
        List of normalized event dictionaries
    
    Raises:
        APIKeyError: If API key is invalid or missing
        RateLimitError: If rate limit exceeded
        requests.RequestException: For network errors
    
    Example:
        >>> events = fetch_events_from_api(city="Boston", size=20)
        >>> print(f"Fetched {len(events)} events")
    """
    config = get_config()
    api_key = config.get('api_key', '')
    
    # Validate API key exists
    if not api_key:
        logger.error("API key not configured")
        raise APIKeyError("Ticketmaster API key not found in configuration")
    
    # Build request parameters
    # See: https://developer.ticketmaster.com/products-and-docs/apis/discovery-api/v2/
    params = {
        'apikey': api_key,
        'size': min(size, 200),  # API max is 200
        'city': city,
        'classificationName': classification,
        'sort': 'date,asc',
        # Only fetch future events (starting from today)
        'startDateTime': datetime.utcnow().strftime('%Y-%m-%dT%H:%M:%SZ'),
        # Limit to events in next 90 days
        'endDateTime': (datetime.utcnow() + timedelta(days=90)).strftime('%Y-%m-%dT%H:%M:%SZ'),
    }
    
    headers = {
        'User-Agent': 'UniEvent/1.0 (University Event Management System)',
        'Accept': 'application/json'
    }
    
    logger.info(f"Fetching events from Ticketmaster: city={city}, classification={classification}")
    
    # Make request with retry logic
    response = _make_request_with_retry(
        url=TICKETMASTER_BASE_URL,
        params=params,
        headers=headers
    )
    
    # Parse response
    try:
        data = response.json()
    except json.JSONDecodeError as e:
        logger.error(f"Invalid JSON response from Ticketmaster: {e}")
        raise MalformedResponseError("API returned invalid JSON")
    
    # Extract events from nested response
    # Ticketmaster nests events under _embedded.events
    raw_events = data.get('_embedded', {}).get('events', [])
    
    if not raw_events:
        logger.warning("No events found in API response")
        page_info = data.get('page', {})
        logger.info(f"Page info: {page_info}")
        return []
    
    logger.info(f"Retrieved {len(raw_events)} raw events from Ticketmaster")
    
    # Process and normalize events
    processed_events = []
    for raw_event in raw_events:
        try:
            event = _normalize_ticketmaster_event(raw_event)
            processed_events.append(event.to_dict())
        except Exception as e:
            logger.warning(f"Failed to process event: {e}")
            continue  # Skip malformed events
    
    logger.info(f"Successfully processed {len(processed_events)} events")
    
    # Update cache
    _update_cache(processed_events)
    
    # Optionally save to S3 for persistence across instance restarts
    try:
        save_events_to_s3(processed_events)
        logger.info("Events saved to S3")
    except Exception as e:
        logger.warning(f"Failed to save events to S3: {e}")
    
    return processed_events


def _normalize_ticketmaster_event(raw: Dict) -> Event:
    """
    Normalize a raw Ticketmaster event into our standard Event format.
    
    Ticketmaster response structure is deeply nested:
    - dates.start.localDate, dates.start.localTime
    - _embedded.venues[0].name, .city.name
    - images[].url (array of different sizes)
    - classifications[].segment.name
    
    Args:
        raw: Raw event dictionary from Ticketmaster API
    
    Returns:
        Normalized Event object
    """
    # Extract event ID
    event_id = raw.get('id', f"tm-{datetime.utcnow().timestamp()}")
    
    # Extract title
    title = raw.get('name', 'Untitled Event')
    
    # Extract date and time
    dates = raw.get('dates', {}).get('start', {})
    date = dates.get('localDate', '')  # YYYY-MM-DD
    time = dates.get('localTime', '')  # HH:MM:SS
    if time:
        time = time[:5]  # Convert HH:MM:SS to HH:MM
    
    # Extract venue information (nested under _embedded)
    venues = raw.get('_embedded', {}).get('venues', [])
    if venues:
        venue = venues[0].get('name', 'Venue TBA')
        city = venues[0].get('city', {}).get('name', '')
        state = venues[0].get('state', {}).get('stateCode', '')
        if state:
            city = f"{city}, {state}"
    else:
        venue = 'Venue TBA'
        city = ''
    
    # Extract description (Ticketmaster uses 'info' or 'pleaseNote')
    description = raw.get('info', '') or raw.get('pleaseNote', '')
    if not description:
        description = f"Event: {title}"
    # Limit description length
    description = description[:500]
    
    # Extract best image (prefer 16:9 ratio, largest size)
    image_url = _extract_best_image(raw.get('images', []))
    
    # Extract category from classifications
    classifications = raw.get('classifications', [])
    if classifications:
        category = classifications[0].get('segment', {}).get('name', 'General')
    else:
        category = 'General'
    
    # Event URL
    url = raw.get('url', '')
    
    return Event(
        id=event_id,
        title=title,
        date=date,
        time=time,
        venue=venue,
        city=city,
        description=description,
        image_url=image_url,
        image_key=None,  # Will be set after S3 upload
        category=category,
        source='ticketmaster',
        url=url
    )


def _extract_best_image(images: List[Dict]) -> Optional[str]:
    """
    Extract the best quality image URL from Ticketmaster images array.
    
    Ticketmaster provides multiple image sizes:
    - ratio: "16_9", "4_3", "3_2"
    - width: varies from 100px to 2048px
    
    We prefer 16:9 ratio at ~1024px width for good quality without excessive size.
    
    Args:
        images: List of image dictionaries from API
    
    Returns:
        URL of the best image, or None if no images available
    """
    if not images:
        return None
    
    # Score images by preference
    best_image = None
    best_score = -1
    
    for img in images:
        url = img.get('url')
        if not url:
            continue
        
        ratio = img.get('ratio', '')
        width = img.get('width', 0)
        
        # Calculate preference score
        score = 0
        
        # Prefer 16:9 ratio (best for web display)
        if ratio == '16_9':
            score += 100
        elif ratio == '4_3':
            score += 50
        
        # Prefer medium-large size (around 1024px)
        if 800 <= width <= 1200:
            score += 50
        elif 500 <= width < 800:
            score += 30
        elif width > 1200:
            score += 20  # Too large, but usable
        
        if score > best_score:
            best_score = score
            best_image = url
    
    # Fallback to first image if no good match
    if not best_image and images:
        best_image = images[0].get('url')
    
    return best_image


# ==================================================================
# HTTP REQUEST HANDLING
# ==================================================================

def _make_request_with_retry(
    url: str,
    params: Dict,
    headers: Dict
) -> requests.Response:
    """
    Make HTTP request with retry logic and comprehensive error handling.
    
    Implements:
    - Configurable retry count with exponential backoff
    - Specific handling for 401 (auth), 429 (rate limit)
    - Timeout handling
    - Detailed logging for debugging
    
    Args:
        url: API endpoint URL
        params: Query parameters
        headers: HTTP headers
    
    Returns:
        requests.Response object
    
    Raises:
        APIKeyError: For 401 Unauthorized
        RateLimitError: For 429 Too Many Requests
        requests.RequestException: For other HTTP errors
    """
    last_exception = None
    
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            logger.debug(f"API request attempt {attempt}/{MAX_RETRIES}")
            
            response = requests.get(
                url,
                params=params,
                headers=headers,
                timeout=REQUEST_TIMEOUT
            )
            
            # Handle specific HTTP status codes
            if response.status_code == 200:
                return response
            
            elif response.status_code == 401:
                logger.error("Ticketmaster API: Invalid API key (401 Unauthorized)")
                raise APIKeyError("Invalid or expired API key")
            
            elif response.status_code == 429:
                logger.warning("Ticketmaster API: Rate limit exceeded (429)")
                # Rate limited - wait longer before retry
                if attempt < MAX_RETRIES:
                    wait_time = RETRY_DELAY * (2 ** attempt)  # Exponential backoff
                    logger.info(f"Waiting {wait_time}s before retry...")
                    time.sleep(wait_time)
                    continue
                raise RateLimitError("API rate limit exceeded")
            
            elif response.status_code == 400:
                logger.error(f"Bad request: {response.text}")
                raise ValueError(f"Invalid request parameters: {response.text}")
            
            elif response.status_code >= 500:
                logger.warning(f"Server error ({response.status_code}), will retry...")
                last_exception = requests.HTTPError(f"Server error: {response.status_code}")
            
            else:
                response.raise_for_status()
        
        except requests.exceptions.Timeout:
            logger.warning(f"Request timeout on attempt {attempt}")
            last_exception = requests.exceptions.Timeout("API request timed out")
        
        except requests.exceptions.ConnectionError as e:
            logger.warning(f"Connection error on attempt {attempt}: {e}")
            last_exception = e
        
        # Wait before retry (except on last attempt)
        if attempt < MAX_RETRIES:
            time.sleep(RETRY_DELAY * attempt)
    
    # All retries exhausted
    logger.error(f"All {MAX_RETRIES} API request attempts failed")
    if last_exception:
        raise last_exception
    raise requests.RequestException("API request failed after all retries")


# ==================================================================
# CACHING
# ==================================================================

def _update_cache(events: List[Dict]) -> None:
    """Update the in-memory events cache"""
    global _events_cache, _cache_timestamp
    _events_cache = events
    _cache_timestamp = datetime.utcnow()
    logger.info(f"Cache updated with {len(events)} events")


def get_cached_events() -> List[Dict]:
    """
    Get events from cache, or fetch from API if cache is stale.
    
    Cache strategy:
    1. If cache is fresh (< CACHE_TTL), return cached data
    2. If cache is stale, try to fetch from API
    3. If API fails, return stale cache (graceful degradation)
    4. If no cache exists, try to load from S3
    5. If all fails, return empty list
    
    Returns:
        List of event dictionaries
    """
    global _events_cache, _cache_timestamp
    
    # Check if cache is valid
    if _cache_timestamp:
        cache_age = (datetime.utcnow() - _cache_timestamp).total_seconds()
        
        if cache_age < CACHE_TTL:
            logger.info(f"Returning {len(_events_cache)} events from cache (age: {cache_age:.0f}s)")
            return _events_cache
        else:
            logger.info(f"Cache is stale (age: {cache_age:.0f}s)")
    
    # Cache is stale or empty - try to fetch new data
    logger.info("Fetching fresh events from API")
    try:
        return fetch_events_from_api()
    except Exception as e:
        logger.error(f"Failed to fetch events from API: {e}")
        
        # Try to use stale cache
        if _events_cache:
            logger.warning("Returning stale cache due to API error")
            return _events_cache
        
        # Try to load from S3 (persisted data)
        try:
            logger.info("Attempting to load events from S3")
            events = load_events_from_s3()
            if events:
                _events_cache = events
                _cache_timestamp = datetime.utcnow() - timedelta(seconds=CACHE_TTL - 300)  # Mark as slightly stale
                return events
        except Exception as s3_error:
            logger.warning(f"Failed to load from S3: {s3_error}")
        
        # No data available
        logger.warning("No cached events available, returning empty list")
        return []


def clear_cache() -> None:
    """Clear the events cache (for testing/debugging)"""
    global _events_cache, _cache_timestamp
    _events_cache = []
    _cache_timestamp = None
    logger.info("Events cache cleared")


# ==================================================================
# CUSTOM EXCEPTIONS
# ==================================================================

class APIKeyError(Exception):
    """Raised when API key is invalid or missing"""
    pass


class RateLimitError(Exception):
    """Raised when API rate limit is exceeded"""
    pass


class MalformedResponseError(Exception):
    """Raised when API returns invalid/unexpected data"""
    pass


# ==================================================================
# SCHEDULED TASK SUPPORT
# ==================================================================

def scheduled_fetch():
    """
    Entry point for scheduled event fetching (cron job).
    
    This function is designed to be called by a cron job on EC2:
    
    Example crontab entry (fetch every hour):
        0 * * * * /usr/bin/python3 /home/ec2-user/unievent-app/services/fetch_events.py
    
    The function:
    1. Fetches events from API
    2. Uploads images to S3
    3. Saves event data to S3
    4. Logs results
    """
    logger.info("Starting scheduled event fetch")
    
    try:
        # Fetch with multiple cities for variety
        all_events = []
        
        cities = ['New York', 'Boston', 'Los Angeles', 'Chicago']
        for city in cities:
            try:
                events = fetch_events_from_api(city=city, size=10)
                all_events.extend(events)
                logger.info(f"Fetched {len(events)} events from {city}")
            except Exception as e:
                logger.warning(f"Failed to fetch events from {city}: {e}")
        
        # Remove duplicates by ID
        seen_ids = set()
        unique_events = []
        for event in all_events:
            if event['id'] not in seen_ids:
                seen_ids.add(event['id'])
                unique_events.append(event)
        
        logger.info(f"Scheduled fetch complete: {len(unique_events)} unique events")
        return unique_events
    
    except Exception as e:
        logger.error(f"Scheduled fetch failed: {e}")
        raise


# ==================================================================
# CLI ENTRY POINT (for cron jobs)
# ==================================================================

if __name__ == '__main__':
    # Configure logging for CLI execution
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    print("UniEvent - Scheduled Event Fetch")
    print("=" * 40)
    
    try:
        events = scheduled_fetch()
        print(f"\n✅ Successfully fetched {len(events)} events")
        
        # Print sample event
        if events:
            print("\nSample event:")
            sample = events[0]
            print(f"  Title: {sample.get('title', 'N/A')}")
            print(f"  Date: {sample.get('date', 'N/A')}")
            print(f"  Venue: {sample.get('venue', 'N/A')}")
            print(f"  City: {sample.get('city', 'N/A')}")
    
    except APIKeyError:
        print("\n❌ Error: Invalid API key. Check SSM Parameter Store configuration.")
        exit(1)
    except RateLimitError:
        print("\n❌ Error: API rate limit exceeded. Try again later.")
        exit(1)
    except Exception as e:
        print(f"\n❌ Error: {e}")
        exit(1)
