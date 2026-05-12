# ==================================================================
# Gunicorn Configuration for UniEvent
# ==================================================================
# Production WSGI server configuration
#
# Usage:
#   gunicorn --config deploy/gunicorn.conf.py main:app
# ==================================================================

import multiprocessing
import os

# ==================================================================
# Server Socket
# ==================================================================

# Bind to all interfaces on port 5000
# ALB will forward traffic to this port
bind = f"0.0.0.0:{os.environ.get('APP_PORT', '5000')}"

# Backlog: Maximum number of pending connections
backlog = 2048

# ==================================================================
# Worker Processes
# ==================================================================

# Number of worker processes
# Formula: (2 * CPU cores) + 1
workers = int(os.environ.get('WORKERS', multiprocessing.cpu_count() * 2 + 1))

# Worker class (sync, gevent, eventlet, etc.)
# Use 'sync' for CPU-bound tasks, 'gevent' for I/O-bound
worker_class = 'sync'

# Maximum number of requests a worker will process before restarting
# Prevents memory leaks
max_requests = 1000
max_requests_jitter = 50  # Randomize restart to avoid all workers restarting at once

# Worker timeout in seconds
# Increase if API calls take longer than 30 seconds
timeout = int(os.environ.get('TIMEOUT', '120'))

# Graceful timeout for workers during shutdown
graceful_timeout = 30

# Keep-alive connections
keepalive = 5

# ==================================================================
# Logging
# ==================================================================

# Access log: "-" for stdout, or file path
accesslog = os.environ.get('ACCESS_LOG', '-')

# Error log: "-" for stderr, or file path
errorlog = os.environ.get('ERROR_LOG', '-')

# Log level: debug, info, warning, error, critical
loglevel = os.environ.get('LOG_LEVEL', 'info').lower()

# Access log format
access_log_format = '%(h)s %(l)s %(u)s %(t)s "%(r)s" %(s)s %(b)s "%(f)s" "%(a)s" %(D)s'

# ==================================================================
# Process Naming
# ==================================================================

# Name of Gunicorn process (shows in ps/top)
proc_name = 'unievent'

# ==================================================================
# Server Mechanics
# ==================================================================

# Daemon mode (run in background)
# Set to False when using systemd
daemon = False

# PID file (useful for monitoring)
pidfile = os.environ.get('PIDFILE', '/tmp/unievent.pid')

# User and group to run workers as (requires root to start)
# user = 'ec2-user'
# group = 'ec2-user'

# Temp directory for worker heartbeat
worker_tmp_dir = '/dev/shm'  # Use RAM for better performance

# ==================================================================
# SSL (if terminating SSL at application level)
# ==================================================================
# In this architecture, ALB handles SSL termination
# Uncomment if you need SSL at Gunicorn level

# keyfile = '/path/to/ssl/key.pem'
# certfile = '/path/to/ssl/cert.pem'

# ==================================================================
# Hooks
# ==================================================================

def on_starting(server):
    """
    Called just before the master process is initialized.
    """
    server.log.info("=" * 60)
    server.log.info("UniEvent starting...")
    server.log.info(f"Workers: {workers}")
    server.log.info(f"Bind: {bind}")
    server.log.info(f"Timeout: {timeout}s")
    server.log.info("=" * 60)


def on_reload(server):
    """
    Called when configuration is reloaded.
    """
    server.log.info("Configuration reloaded")


def when_ready(server):
    """
    Called just after the server is started.
    """
    server.log.info("✓ UniEvent is ready to accept connections")


def worker_int(worker):
    """
    Called when a worker receives INT or QUIT signal.
    """
    worker.log.info(f"Worker {worker.pid} shutting down...")


def pre_fork(server, worker):
    """
    Called just before a worker is forked.
    """
    pass


def post_fork(server, worker):
    """
    Called just after a worker is forked.
    """
    server.log.info(f"Worker spawned (pid: {worker.pid})")


def pre_request(worker, req):
    """
    Called just before a request is processed.
    """
    # Useful for logging or request tracking
    pass


def post_request(worker, req, environ, resp):
    """
    Called after a request is processed.
    """
    # Useful for cleanup or metrics
    pass


def worker_exit(server, worker):
    """
    Called when a worker is exited.
    """
    server.log.info(f"Worker exited (pid: {worker.pid})")


# ==================================================================
# AWS-Specific Notes
# ==================================================================
# 
# This configuration is optimized for EC2 instances behind ALB:
#
# 1. ALB Health Checks:
#    - Target: HTTP:5000/health
#    - Interval: 30 seconds
#    - Timeout must be less than interval
#
# 2. ALB Connection Draining:
#    - Set ALB deregistration delay to match graceful_timeout
#    - Default: 30 seconds
#
# 3. Worker Count:
#    - For t2.micro (1 vCPU): 3 workers
#    - For t2.small (1 vCPU): 3 workers
#    - For t2.medium (2 vCPU): 5 workers
#
# 4. Timeouts:
#    - Keep timeout > longest API call duration
#    - Ticketmaster API typically responds in <3 seconds
#    - Set to 120s to handle occasional slowness
#
# ==================================================================
