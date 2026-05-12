"""
Configuration Management Service

Loads configuration from:
1. AWS Systems Manager Parameter Store (production/EC2)
2. Environment variables (development/local)

This module handles secure credential retrieval without hardcoding any secrets.

Usage on EC2:
    The EC2 instance must have an IAM role with ssm:GetParameter permission
    for the /unievent/* parameter path.

Usage locally:
    Set environment variables: API_KEY, API_ENDPOINT, S3_BUCKET
"""

import os
import logging
from typing import Dict, Optional
from functools import lru_cache

logger = logging.getLogger(__name__)

# ==================================================================
# CONFIGURATION DEFAULTS
# ==================================================================

# Default API endpoint for Ticketmaster Discovery API
DEFAULT_API_ENDPOINT = "https://app.ticketmaster.com/discovery/v2/events.json"

# Default S3 bucket naming convention
DEFAULT_S3_BUCKET = "unievent-images"

# Default fetch interval (1 hour in seconds)
DEFAULT_FETCH_INTERVAL = 3600

# AWS region
DEFAULT_REGION = "us-east-1"


# ==================================================================
# SSM PARAMETER STORE FUNCTIONS
# ==================================================================

def _get_ssm_client():
    """
    Get SSM client, importing boto3 only when needed.
    This allows the module to work without boto3 in local dev.
    """
    try:
        import boto3
        from botocore.config import Config
        
        # Configure retry behavior
        config = Config(
            retries={'max_attempts': 3, 'mode': 'standard'},
            connect_timeout=5,
            read_timeout=10
        )
        
        return boto3.client(
            'ssm',
            region_name=os.environ.get('AWS_REGION', DEFAULT_REGION),
            config=config
        )
    except ImportError:
        logger.warning("boto3 not installed - SSM Parameter Store unavailable")
        return None


def get_parameter(parameter_name: str, decrypt: bool = True) -> Optional[str]:
    """
    Retrieve a parameter from AWS Systems Manager Parameter Store.
    
    Args:
        parameter_name: Full parameter name (e.g., '/unievent/api-key')
        decrypt: Whether to decrypt SecureString parameters
    
    Returns:
        Parameter value as string, or None if not found
    
    Example:
        >>> api_key = get_parameter('/unievent/api-key', decrypt=True)
    """
    ssm = _get_ssm_client()
    
    if ssm is None:
        logger.debug(f"SSM unavailable, cannot fetch {parameter_name}")
        return None
    
    try:
        logger.debug(f"Fetching parameter: {parameter_name}")
        response = ssm.get_parameter(
            Name=parameter_name,
            WithDecryption=decrypt
        )
        return response['Parameter']['Value']
    
    except ssm.exceptions.ParameterNotFound:
        logger.warning(f"Parameter not found: {parameter_name}")
        return None
    
    except Exception as e:
        error_code = getattr(e, 'response', {}).get('Error', {}).get('Code', 'Unknown')
        
        if error_code == 'AccessDeniedException':
            logger.error(f"Access denied to parameter: {parameter_name}. Check IAM role permissions.")
        else:
            logger.error(f"Error fetching parameter {parameter_name}: {e}")
        
        return None


# ==================================================================
# MAIN CONFIGURATION FUNCTION
# ==================================================================

def get_config() -> Dict[str, str]:
    """
    Load all configuration values from SSM Parameter Store or environment variables.
    
    Priority:
    1. SSM Parameter Store (for production on EC2)
    2. Environment variables (for local development)
    3. Default values (fallback)
    
    Returns:
        Dictionary with configuration values:
        - api_key: Ticketmaster API key
        - api_endpoint: API base URL
        - s3_bucket: S3 bucket name for images
        - fetch_interval: Seconds between API fetches
        - region: AWS region
        - environment: 'production' or 'development'
    
    Example:
        >>> config = get_config()
        >>> api_key = config['api_key']
    """
    config = {}
    
    # Determine environment
    environment = os.environ.get('ENVIRONMENT', 'development')
    is_production = environment.lower() in ('production', 'prod')
    config['environment'] = environment
    config['region'] = os.environ.get('AWS_REGION', DEFAULT_REGION)
    
    # ==================================================================
    # API KEY (REQUIRED)
    # ==================================================================
    # Priority: SSM > Environment Variable
    api_key = None
    
    if is_production or os.environ.get('USE_SSM', '').lower() == 'true':
        api_key = get_parameter('/unievent/api-key', decrypt=True)
    
    if not api_key:
        api_key = os.environ.get('API_KEY', os.environ.get('TICKETMASTER_API_KEY', ''))
    
    config['api_key'] = api_key
    
    if not api_key:
        logger.warning("API_KEY not configured. Set /unievent/api-key in SSM or API_KEY env var.")
    
    # ==================================================================
    # API ENDPOINT
    # ==================================================================
    api_endpoint = None
    
    if is_production or os.environ.get('USE_SSM', '').lower() == 'true':
        api_endpoint = get_parameter('/unievent/api-endpoint', decrypt=False)
    
    if not api_endpoint:
        api_endpoint = os.environ.get('API_ENDPOINT', DEFAULT_API_ENDPOINT)
    
    config['api_endpoint'] = api_endpoint
    
    # ==================================================================
    # S3 BUCKET
    # ==================================================================
    s3_bucket = None
    
    if is_production or os.environ.get('USE_SSM', '').lower() == 'true':
        s3_bucket = get_parameter('/unievent/s3-bucket', decrypt=False)
    
    if not s3_bucket:
        s3_bucket = os.environ.get('S3_BUCKET', DEFAULT_S3_BUCKET)
    
    config['s3_bucket'] = s3_bucket
    
    # ==================================================================
    # FETCH INTERVAL
    # ==================================================================
    fetch_interval = None
    
    if is_production or os.environ.get('USE_SSM', '').lower() == 'true':
        interval_str = get_parameter('/unievent/fetch-interval', decrypt=False)
        if interval_str:
            try:
                fetch_interval = int(interval_str)
            except ValueError:
                pass
    
    if fetch_interval is None:
        try:
            fetch_interval = int(os.environ.get('FETCH_INTERVAL', DEFAULT_FETCH_INTERVAL))
        except ValueError:
            fetch_interval = DEFAULT_FETCH_INTERVAL
    
    config['fetch_interval'] = fetch_interval
    
    # ==================================================================
    # LOG CONFIGURATION STATUS
    # ==================================================================
    logger.info(f"Configuration loaded for environment: {environment}")
    logger.debug(f"API endpoint: {config['api_endpoint']}")
    logger.debug(f"S3 bucket: {config['s3_bucket']}")
    logger.debug(f"Fetch interval: {config['fetch_interval']}s")
    logger.debug(f"API key configured: {'Yes' if config['api_key'] else 'No'}")
    
    return config


def validate_config(config: Dict[str, str]) -> bool:
    """
    Validate that all required configuration values are present and valid.
    
    Args:
        config: Configuration dictionary from get_config()
    
    Returns:
        True if valid
    
    Raises:
        ValueError: If required configuration is missing
    """
    errors = []
    
    # Check required fields
    if not config.get('api_key'):
        errors.append("API_KEY is not configured")
    
    if not config.get('api_endpoint'):
        errors.append("API_ENDPOINT is not configured")
    
    if not config.get('s3_bucket'):
        errors.append("S3_BUCKET is not configured")
    
    # Validate API endpoint format
    api_endpoint = config.get('api_endpoint', '')
    if api_endpoint and not api_endpoint.startswith('https://'):
        logger.warning("API endpoint should use HTTPS for security")
    
    # Validate fetch interval
    fetch_interval = config.get('fetch_interval', 0)
    if fetch_interval < 60:
        logger.warning(f"Fetch interval {fetch_interval}s is very short - may hit rate limits")
    
    if errors:
        error_msg = "Configuration validation failed: " + "; ".join(errors)
        logger.error(error_msg)
        raise ValueError(error_msg)
    
    logger.info("Configuration validation passed")
    return True


# ==================================================================
# DEVELOPMENT HELPER FUNCTIONS
# ==================================================================

def print_config_status():
    """
    Print current configuration status (for debugging).
    Safe to call - does not expose sensitive values.
    """
    config = get_config()
    
    print("\n=== UniEvent Configuration Status ===")
    print(f"Environment:    {config['environment']}")
    print(f"AWS Region:     {config['region']}")
    print(f"API Endpoint:   {config['api_endpoint']}")
    print(f"S3 Bucket:      {config['s3_bucket']}")
    print(f"Fetch Interval: {config['fetch_interval']}s")
    print(f"API Key:        {'✅ Configured' if config['api_key'] else '❌ Missing'}")
    print("=====================================\n")


def create_sample_env_file():
    """
    Create a sample .env file for local development.
    """
    env_content = """# UniEvent Local Development Configuration
# Copy this to .env and fill in your values

# Ticketmaster API Key (get from https://developer.ticketmaster.com/)
API_KEY=your_ticketmaster_api_key_here

# API Endpoint (default is Ticketmaster Discovery API)
API_ENDPOINT=https://app.ticketmaster.com/discovery/v2/events.json

# S3 Bucket for images (optional for local dev)
S3_BUCKET=unievent-images-dev

# Fetch interval in seconds
FETCH_INTERVAL=3600

# Environment
ENVIRONMENT=development

# AWS Region
AWS_REGION=us-east-1

# Set to 'true' to use SSM Parameter Store even in development
USE_SSM=false
"""
    
    with open('.env.sample', 'w') as f:
        f.write(env_content)
    
    print("Created .env.sample - copy to .env and add your API key")


# ==================================================================
# EXAMPLE USAGE AND CLI
# ==================================================================

if __name__ == '__main__':
    # Configure logging for CLI
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(levelname)s - %(message)s'
    )
    
    print("UniEvent Configuration Manager")
    print("=" * 40)
    
    # Print configuration status
    print_config_status()
    
    # Validate
    try:
        config = get_config()
        validate_config(config)
        print("✅ Configuration is valid")
    except ValueError as e:
        print(f"❌ Configuration error: {e}")
        print("\nTo fix:")
        print("1. For local dev: Set API_KEY environment variable")
        print("2. For EC2: Configure /unievent/api-key in SSM Parameter Store")
