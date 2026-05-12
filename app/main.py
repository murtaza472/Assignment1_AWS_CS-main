"""
UniEvent Flask Application
Main application entry point

This application fetches university events from the Ticketmaster Discovery API,
stores event images in S3, and displays them to users through a web interface.

Designed to run on EC2 instances in private subnets behind an Application Load Balancer.
Configuration is loaded from AWS SSM Parameter Store (production) or environment variables (development).
"""

from flask import Flask, render_template, jsonify, request
from datetime import datetime
import logging
import os

# Configure logging (before importing services)
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Import custom services
from services.config import get_config, validate_config
from services.fetch_events import (
    fetch_events_from_api,
    get_cached_events,
    clear_cache,
    APIKeyError,
    RateLimitError
)
from services.s3_storage import get_event_image_url

# Initialize Flask app
app = Flask(__name__)
app.config['SECRET_KEY'] = os.environ.get('FLASK_SECRET_KEY', 'dev-secret-change-in-production')

# Load configuration
try:
    config = get_config()
    logger.info(f"Application starting in {config.get('environment', 'unknown')} mode")
except Exception as e:
    logger.error(f"Failed to load configuration: {e}")
    config = {}


# ==================================================================
# ROUTES - User-Facing Pages
# ==================================================================

@app.route('/')
def index():
    """
    Main page - displays university events.
    
    This is the primary user-facing page. Events are:
    1. Retrieved from cache (or fetched from API if cache is stale)
    2. Enhanced with pre-signed S3 URLs for images
    3. Rendered using the index.html template
    """
    try:
        # Get events from cache or API (returns list of Event dataclass instances)
        events = get_cached_events()
        
        # Convert Event objects to dictionaries for template rendering
        events_data = [event.to_dict() if hasattr(event, 'to_dict') else event for event in events]
        
        # Add pre-signed S3 URLs for event images
        for event in events_data:
            image_key = event.get('image_key')
            if image_key:
                event['s3_image_url'] = get_event_image_url(image_key)
            # Keep original image_url as fallback
        
        logger.info(f"Rendering index with {len(events_data)} events")
        
        return render_template(
            'index.html',
            events=events_data,
            event_count=len(events_data),
            current_year=datetime.now().year,
            last_updated=datetime.now().strftime('%Y-%m-%d %H:%M UTC')
        )
    
    except Exception as e:
        logger.error(f"Error rendering index page: {e}")
        return render_template(
            'index.html',
            events=[],
            event_count=0,
            error="Unable to load events. Please try again later.",
            current_year=datetime.now().year
        )


@app.route('/about')
def about():
    """
    About page with system information.
    Displays architecture details for educational purposes.
    """
    system_info = {
        'app_name': 'UniEvent',
        'version': '1.0.0',
        'description': 'University Event Management System',
        'architecture': 'AWS Cloud-Native',
        'services': {
            'Compute': 'EC2 (Private Subnets)',
            'Load Balancing': 'Application Load Balancer',
            'Storage': 'S3 (Images & Data)',
            'Networking': 'VPC with NAT Gateway',
            'Security': 'IAM Roles, Security Groups'
        },
        'data_source': 'Ticketmaster Discovery API',
        'environment': config.get('environment', 'unknown')
    }
    
    return render_template('about.html', info=system_info, current_year=datetime.now().year)



# ==================================================================
# ROUTES - Health Check (Critical for ALB)
# ==================================================================

@app.route('/health')
def health():
    """
    Health check endpoint for Application Load Balancer.
    
    CRITICAL: This endpoint must return 200 OK for the ALB to consider
    this instance healthy and route traffic to it.
    
    ALB Configuration:
    - Protocol: HTTP
    - Path: /health
    - Interval: 30 seconds
    - Healthy threshold: 2 successes
    - Unhealthy threshold: 3 failures
    
    Returns:
        200 OK if application is running
        503 Service Unavailable if dependencies are down (optional enhancement)
    """
    health_status = {
        'status': 'healthy',
        'timestamp': datetime.utcnow().isoformat() + 'Z',
        'version': '1.0.0',
        'application': 'UniEvent',
        'instance_id': os.environ.get('INSTANCE_ID', 'local')
    }
    
    # Optional: Add dependency checks for more comprehensive health status
    # Uncomment to enable (may increase response time slightly)
    # try:
    #     # Check if we have cached events (basic functionality check)
    #     events = get_cached_events()
    #     health_status['cache_status'] = 'ok' if events else 'empty'
    # except Exception as e:
    #     health_status['cache_status'] = 'error'
    #     # Still return 200 - cache issues shouldn't mark instance unhealthy
    
    return jsonify(health_status), 200


@app.route('/ready')
def ready():
    """
    Readiness check endpoint (optional, for Kubernetes-style deployments).
    More comprehensive than /health - checks if app is ready to serve traffic.
    """
    try:
        # Verify configuration is valid
        validate_config(config)
        
        return jsonify({
            'status': 'ready',
            'timestamp': datetime.utcnow().isoformat() + 'Z'
        }), 200
    
    except Exception as e:
        return jsonify({
            'status': 'not_ready',
            'error': str(e),
            'timestamp': datetime.utcnow().isoformat() + 'Z'
        }), 503


# ==================================================================
# ROUTES - API Endpoints
# ==================================================================

@app.route('/api/events')
def api_events():
    """
    JSON API endpoint for events.
    Returns event data as JSON for AJAX/API consumers.
    """
    try:
        events = get_cached_events()
        
        # Convert to dictionaries
        events_data = [event.to_dict() if hasattr(event, 'to_dict') else event for event in events]
        
        # Add image URLs
        for event in events_data:
            if event.get('image_key'):
                event['s3_image_url'] = get_event_image_url(event['image_key'])
        
        return jsonify({
            'status': 'success',
            'count': len(events_data),
            'events': events_data,
            'timestamp': datetime.utcnow().isoformat() + 'Z'
        }), 200
    
    except Exception as e:
        logger.error(f"API error: {e}")
        return jsonify({
            'status': 'error',
            'error': str(e),
            'timestamp': datetime.utcnow().isoformat() + 'Z'
        }), 500


@app.route('/api/fetch', methods=['POST'])
def api_fetch():
    """
    Manually trigger event fetching (admin/testing).
    
    WARNING: This endpoint should be protected in production!
    Consider adding authentication or removing in production deployment.
    """
    # Simple protection - require a header
    if request.headers.get('X-Admin-Key') != os.environ.get('ADMIN_KEY', 'dev-admin-key'):
        return jsonify({'error': 'Unauthorized'}), 401
    
    try:
        # Get optional parameters
        city = request.args.get('city', 'New York')
        size = int(request.args.get('size', 30))
        
        events = fetch_events_from_api(city=city, size=size)
        
        return jsonify({
            'status': 'success',
            'events_fetched': len(events),
            'city': city,
            'timestamp': datetime.utcnow().isoformat() + 'Z'
        }), 200
    
    except APIKeyError:
        return jsonify({
            'status': 'error',
            'error': 'API key not configured or invalid'
        }), 500
    
    except RateLimitError:
        return jsonify({
            'status': 'error',
            'error': 'API rate limit exceeded, try again later'
        }), 429
    
    except Exception as e:
        logger.error(f"Fetch error: {e}")
        return jsonify({
            'status': 'error',
            'error': str(e)
        }), 500


@app.route('/api/cache/clear', methods=['POST'])
def api_clear_cache():
    """
    Clear the events cache (admin/testing).
    Protected endpoint.
    """
    if request.headers.get('X-Admin-Key') != os.environ.get('ADMIN_KEY', 'dev-admin-key'):
        return jsonify({'error': 'Unauthorized'}), 401
    
    clear_cache()
    return jsonify({
        'status': 'success',
        'message': 'Cache cleared',
        'timestamp': datetime.utcnow().isoformat() + 'Z'
    }), 200


# ==================================================================
# ERROR HANDLERS
# ==================================================================

@app.errorhandler(404)
def not_found(error):
    """Handle 404 errors"""
    if request.path.startswith('/api/'):
        return jsonify({'error': 'Not found', 'status': 404}), 404
    return render_template('error.html', error_code=404, error_message="Page not found"), 404


@app.errorhandler(500)
def internal_error(error):
    """Handle 500 errors"""
    logger.error(f"Internal server error: {error}")
    if request.path.startswith('/api/'):
        return jsonify({'error': 'Internal server error', 'status': 500}), 500
    return render_template('error.html', error_code=500, error_message="Internal server error"), 500


# ==================================================================
# MAIN ENTRY POINT
# ==================================================================

if __name__ == '__main__':
    """
    Development server entry point.
    
    ⚠️  WARNING: Do NOT use Flask's built-in server in production!
    
    For production deployment on EC2, use Gunicorn:
        gunicorn --bind 0.0.0.0:5000 --workers 2 main:app
    
    Or with systemd service:
        ExecStart=/usr/local/bin/gunicorn --bind 0.0.0.0:5000 --workers 2 main:app
    """
    logger.info("=" * 60)
    logger.info("Starting UniEvent Flask application")
    logger.info("=" * 60)
    logger.warning("⚠️  Using Flask development server - NOT for production!")
    logger.info(f"Environment: {config.get('environment', 'development')}")
    logger.info(f"API Endpoint: {config.get('api_endpoint', 'not configured')}")
    logger.info("=" * 60)
    
    # Use port from environment variable or default to 8000 (5000 is often used by macOS AirPlay)
    port = int(os.environ.get('APP_PORT', '8000'))
    
    app.run(
        host='0.0.0.0',  # Listen on all interfaces (required for Docker/EC2)
        port=port,        # Application port (configurable via APP_PORT env var)
        debug=os.environ.get('FLASK_DEBUG', 'false').lower() == 'true',
        threaded=True     # Handle multiple concurrent requests
    )
