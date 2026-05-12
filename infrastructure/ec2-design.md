# EC2 Design and Configuration

## Overview

This document details the EC2 instance configuration for the UniEvent system, including instance sizing, deployment strategy, application runtime, and resilience mechanisms.

---

## 1. EC2 Instance Specifications

### 1.1 Instance Type Selection

**Selected Type:** `t2.micro`

**Specifications:**
- **vCPUs:** 1
- **Memory:** 1 GB
- **Network Performance:** Low to Moderate
- **EBS-Optimized:** Not available
- **Cost:** Free Tier eligible (750 hours/month first 12 months)

**Justification:**

| Criterion | t2.micro | t2.small | t3.micro |
|-----------|----------|----------|----------|
| vCPUs | 1 | 1 | 2 |
| Memory | 1 GB | 2 GB | 1 GB |
| Free Tier | ✅ Yes | ❌ No | ❌ No |
| Cost/month | $0-8.50 | ~$17 | ~$7.50 |
| Flask App Fit | ✅ Sufficient | Overkill | Good but not free |
| **Decision** | ✅ **Selected** | | |

**Decision Rationale:**
- Flask app is lightweight (minimal dependencies)
- Low-moderate traffic expected (educational project)
- Free Tier makes it cost-effective
- Can upgrade to t2.small if performance inadequate

### 1.2 Operating System

**Selected AMI:** Amazon Linux 2

**AMI Details:**
- **Base:** Amazon Linux 2 AMI (HVM), SSD Volume Type
- **Architecture:** x86_64
- **Virtualization:** HVM
- **Provider:** Amazon

**Why Amazon Linux 2:**

| Feature | Amazon Linux 2 | Ubuntu 20.04 | Red Hat |
|---------|----------------|--------------|---------|
| AWS Integration | Excellent | Good | Good |
| Package Manager | yum/amazon-linux-extras | apt | yum |
| Support | AWS-managed | Community | Commercial |
| Free Tier | ✅ Yes | ✅ Yes | ❌ No |
| Python 3 | ✅ Available | ✅ Available | ✅ Available |
| **Decision** | ✅ **Selected** | | |

**Benefits:**
- Optimized for AWS (pre-installed AWS CLI, boto3 support)
- Regular security updates from AWS
- Stable and well-documented
- Long-term support until June 2025

---

## 2. Multi-Instance Deployment

### 2.1 Deployment Strategy

**Configuration:**
- **Instance Count:** 2 (minimum)
- **Distribution:** 1 instance per Availability Zone
- **Scaling:** Manual (Auto Scaling Group optional enhancement)

**Instance Allocation:**
| Instance Name | AZ | Subnet | Private IP (example) |
|---------------|-----|---------|----------------------|
| UniEvent-App-1 | us-east-1a | Private-1a | 10.0.10.10 |
| UniEvent-App-2 | us-east-1b | Private-1b | 10.0.20.10 |

### 2.2 Fault Tolerance Design

**Requirement:** System must continue operating if one instance fails.

**Implementation:**
```
Normal State:
ALB → [ Instance 1 (healthy) | Instance 2 (healthy) ]
      50% traffic each

Instance 1 Fails:
ALB → [ Instance 1 (unhealthy) | Instance 2 (healthy) ]
      0% traffic              100% traffic
System remains available ✅

Instance 1 Recovers:
ALB → [ Instance 1 (healthy) | Instance 2 (healthy) ]
      50% traffic each
Back to normal ✅
```

**Key Requirements:**
- Application must be **stateless** (no local session storage)
- Event data either cached in-memory or persisted to S3 (shared storage)
- No dependency on specific instance

### 2.3 Stateless Application Design

**What is Stateless:**
- No user session data stored locally on EC2
- No request-specific state between calls
- All persistent data in S3
- Can handle requests on any instance

**Implementation:**
```python
# GOOD: Stateless design
@app.route('/events')
def get_events():
    events = fetch_from_s3()  # Shared storage
    return render_template('index.html', events=events)

# BAD: Stateful design (avoid)
# user_sessions = {}  # Local to instance
# @app.route('/events')
# def get_events():
#     session_id = request.cookies.get('session_id')
#     user_data = user_sessions.get(session_id)  # Problem: not shared across instances
```

---

## 3. Instance Configuration

### 3.1 Network Settings

**VPC:** UniEvent-VPC  
**Subnet:** Private subnet (no public IP)  
**Private IP:** Auto-assigned from subnet CIDR  
**Public IP:** None (instances in private subnet)

**Security Group:** UniEvent-App-SG
- Inbound: Port 5000 from ALB-SG only
- Outbound: HTTPS (443) for API calls, S3, SSM

**ENI (Elastic Network Interface):**
- Primary ENI auto-created
- Source/Destination Check: Enabled
- IPv6: Not configured

### 3.2 Storage Configuration

**Root Volume (EBS):**
- **Type:** General Purpose SSD (gp3)
- **Size:** 8 GB (default, sufficient for OS + app)
- **Encryption:** Enabled (recommended, not required)
- **Delete on Termination:** Yes (ephemeral for educational project)

**Additional Volumes:** None (S3 used for persistent storage)

**Why No Additional EBS:**
- Application data stored in S3 (shared across instances)
- No database on EC2
- Root volume sufficient for OS and code

### 3.3 IAM Role Assignment

**Instance Profile:** UniEvent-EC2-Profile  
**Role:** UniEvent-EC2-Role

**Permissions Granted:**
- S3: GetObject, PutObject, ListBucket (unievent-images bucket)
- SSM: GetParameter (/ unievent/* parameters)
- KMS: Decrypt (for SSM SecureString)

**Metadata Service:**
- **Version:** IMDSv2 (recommended)
- **Requirement:** Requires session token for metadata access
- **Security:** Prevents SSRF attacks

```bash
# Configure IMDSv2 requirement
aws ec2 modify-instance-metadata-options \
  --instance-id i-xxxxxxxxx \
  --http-tokens required \
  --http-put-response-hop-limit 1
```

---

## 4. Application Runtime

### 4.1 Application Stack

**Language:** Python 3.8+  
**Framework:** Flask 2.x  
**WSGI Server:** Gunicorn (production) or Flask dev server (testing)

**Directory Structure on EC2:**
```
/home/ec2-user/
└── unievent-app/
    ├── main.py
    ├── requirements.txt
    ├── services/
    │   ├── config.py
    │   ├── fetch_events.py
    │   └── s3_storage.py
    ├── templates/
    │   └── index.html
    └── static/
        └── style.css
```

### 4.2 Application Startup

**Method 1: User Data Script (Automated)**
```bash
#!/bin/bash
# Update system
yum update -y

# Install Python 3 and pip
yum install -y python3 python3-pip git

# Clone application (or download from S3)
cd /home/ec2-user
git clone https://github.com/yourusername/unievent-app.git
cd unievent-app

# Install dependencies
pip3 install -r requirements.txt

# Start application with Gunicorn
nohup gunicorn --bind 0.0.0.0:5000 --workers 2 main:app > /var/log/unievent.log 2>&1 &
```

**Method 2: Systemd Service (Recommended for Production)**
```ini
# /etc/systemd/system/unievent.service
[Unit]
Description=UniEvent Flask Application
After=network.target

[Service]
Type=simple
User=ec2-user
WorkingDirectory=/home/ec2-user/unievent-app
ExecStart=/usr/bin/python3 -m gunicorn --bind 0.0.0.0:5000 --workers 2 main:app
Restart=on-failure
RestartSec=5s

[Install]
WantedBy=multi-user.target
```

**Start and enable:**
```bash
sudo systemctl daemon-reload
sudo systemctl start unievent
sudo systemctl enable unievent  # Auto-start on boot
```

### 4.3 Port Configuration

**Application Port:** 5000  
**Protocol:** HTTP (internal only, not exposed to internet)

**Why Port 5000:**
- Flask default development port
- Non-privileged port (can run as non-root user)
- ALB forwards to this port

**TLS/HTTPS:**
- Not required between ALB and EC2 (internal VPC traffic)
- ALB terminates TLS (if configured with ACM certificate)

---

## 5. Deployment Automation

### 5.1 User Data Script (Complete)

```bash
#!/bin/bash
set -e  # Exit on error

# Log output
exec > >(tee /var/log/user-data.log)
exec 2>&1

echo "Starting UniEvent deployment..."

# Update system packages
echo "Updating system packages..."
yum update -y

# Install required packages
echo "Installing Python 3, pip, git..."
yum install -y python3 python3-pip git

# Create application directory
echo "Setting up application directory..."
mkdir -p /home/ec2-user/unievent-app
cd /home/ec2-user/unievent-app

# Download application code (choose one method)
# Method 1: Git clone
# git clone https://github.com/yourusername/unievent-app.git .

# Method 2: Download from S3
aws s3 cp s3://your-deployment-bucket/unievent-app.zip . 
unzip unievent-app.zip

# Install Python dependencies
echo "Installing Python dependencies..."
pip3 install -r requirements.txt

# Set permissions
chown -R ec2-user:ec2-user /home/ec2-user/unievent-app

# Create systemd service
cat > /etc/systemd/system/unievent.service << 'EOF'
[Unit]
Description=UniEvent Flask Application
After=network.target

[Service]
Type=simple
User=ec2-user
WorkingDirectory=/home/ec2-user/unievent-app
ExecStart=/usr/local/bin/gunicorn --bind 0.0.0.0:5000 --workers 2 main:app
Restart=on-failure
RestartSec=5s

[Install]
WantedBy=multi-user.target
EOF

# Start application
echo "Starting application..."
systemctl daemon-reload
systemctl start unievent
systemctl enable unievent

# Setup cron job for periodic event fetching (hourly)
echo "0 * * * * /usr/bin/python3 /home/ec2-user/unievent-app/services/fetch_events.py" | crontab -u ec2-user -

echo "UniEvent deployment complete!"
```

### 5.2 Deployment Verification

**Check application status:**
```bash
# SSH into instance (via Session Manager)
sudo systemctl status unievent

# Check if application is listening
sudo netstat -tlnp | grep 5000

# Test locally
curl http://localhost:5000/health
```

---

## 6. Health Checks

### 6.1 Health Check Endpoint

**Endpoint:** `/health`  
**Method:** GET  
**Response:** 200 OK

**Implementation:**
```python
@app.route('/health')
def health_check():
    # Basic health check
    return {'status': 'healthy', 'timestamp': datetime.utcnow().isoformat()}, 200

# Advanced health check (optional)
@app.route('/health')
def health_check():
    checks = {
        's3_access': check_s3_connection(),
        'ssm_access': check_ssm_connection(),
        'api_access': check_external_api()
    }
    
    if all(checks.values()):
        return {'status': 'healthy', 'checks': checks}, 200
    else:
        return {'status': 'unhealthy', 'checks': checks}, 503
```

### 6.2 ALB Health Check Configuration

**Settings:**
- **Protocol:** HTTP
- **Path:** `/health`
- **Port:** 5000
- **Interval:** 30 seconds
- **Timeout:** 5 seconds
- **Healthy Threshold:** 2 consecutive successes
- **Unhealthy Threshold:** 3 consecutive failures (90 seconds total)
- **Success Codes:** 200

**Behavior:**
1. ALB sends `GET /health` every 30 seconds
2. Instance must respond with 200 within 5 seconds
3. 2 successes → instance marked healthy (starts receiving traffic)
4. 3 failures → instance marked unhealthy (removed from rotation)

---

## 7. Monitoring and Logging

### 7.1 CloudWatch Metrics

**Default EC2 Metrics (5-minute intervals):**
- CPUUtilization
- DiskReadBytes / DiskWriteBytes
- NetworkIn / NetworkOut
- StatusCheckFailed
- StatusCheckFailed_Instance
- StatusCheckFailed_System

**Custom Application Metrics (Optional):**
```python
import boto3

cloudwatch = boto3.client('cloudwatch')

# Log custom metric
cloudwatch.put_metric_data(
    Namespace='UniEvent',
    MetricData=[{
        'MetricName': 'EventsFetched',
        'Value': len(events),
        'Unit': 'Count'
    }]
)
```

### 7.2 Application Logging

**CloudWatch Logs Agent (Optional but Recommended):**

**Installation:**
```bash
yum install -y amazon-cloudwatch-agent

# Configure agent
cat > /opt/aws/amazon-cloudwatch-agent/etc/config.json << 'EOF'
{
  "logs": {
    "logs_collected": {
      "files": {
        "collect_list": [{
          "file_path": "/var/log/unievent.log",
          "log_group_name": "/aws/ec2/unievent",
          "log_stream_name": "{instance_id}"
        }]
      }
    }
  }
}
EOF

# Start agent
/opt/aws/amazon-cloudwatch-agent/bin/amazon-cloudwatch-agent-ctl \
  -a fetch-config \
  -m ec2 \
  -c file:/opt/aws/amazon-cloudwatch-agent/etc/config.json \
  -s
```

---

## 8. Scaling Considerations

### 8.1 Current Limitations

- **Manual Scaling:** Must manually launch instances
- **Fixed Capacity:** No automatic adjustment to demand
- **Single Instance Type:** t2.micro may be insufficient for high load

### 8.2 Auto Scaling Group (Future Enhancement)

**Configuration:**
```yaml
Auto Scaling Group:
  MinSize: 2
  MaxSize: 4
  DesiredCapacity: 2
  HealthCheckType: ELB
  HealthCheckGracePeriod: 300 seconds
  
Scaling Policies:
  ScaleUp:
    Metric: CPUUtilization
    Threshold: > 70%
    Action: Add 1 instance
  ScaleDown:
    Metric: CPUUtilization
    Threshold: < 30%
    Action: Remove 1 instance
```

**Benefits:**
- Automatic instance replacement on failure
- Dynamic scaling based on demand
- Consistent instance configuration via Launch Template

---

## 9. Security Hardening

### 9.1 OS-Level Security

**SSH Access:**
- ❌ Disable password authentication
- ❌ Disable root login
- ✅ Use AWS Systems Manager Session Manager (no SSH required)

**Firewall:**
```bash
# Optional: iptables rules (security groups already provide protection)
sudo iptables -A INPUT -p tcp --dport 5000 -j ACCEPT
sudo iptables -A INPUT -p tcp --dport 22 -j DROP  # Block SSH from all except Session Manager
```

**Regular Updates:**
```bash
# Automated security updates
yum install -y yum-cron
sudo systemctl enable yum-cron
```

### 9.2 Application Security

**Run as Non-Root:**
- ✅ Application runs as `ec2-user` (not root)
- ✅ Gunicorn worker processes drop privileges

**Dependency Security:**
```bash
# Scan for vulnerabilities
pip3 install pip-audit
pip-audit

# Update vulnerable packages
pip3 list --outdated
pip3 install --upgrade <package>
```

---

## 10. Backup and Recovery

### 10.1 AMI Snapshots

**Purpose:** Create image of configured instance for easy redeployment

**Process:**
```bash
# Create AMI from running instance
aws ec2 create-image \
  --instance-id i-xxxxxxxxx \
  --name "UniEvent-App-v1.0" \
  --description "Configured UniEvent application instance"
```

**Use Case:**
- Quick instance replacement
- Horizontal scaling (launch identical instances)
- Disaster recovery

### 10.2 Data Backup

**Application Code:** Stored in Git repository (version controlled)  
**Event Data:** Stored in S3 (versioning enabled)  
**Configuration:** SSM Parameter Store (versioned)  
**No Local Data:** All important data persisted externally

**Recovery Time Objective (RTO):** < 15 minutes  
**Recovery Point Objective (RPO):** 0 (no data loss, S3 is source of truth)

---

## Summary

The UniEvent EC2 design provides:

- ✅ **Cost-Effective:** Free Tier eligible t2.micro instances
- ✅ **Resilient:** Multi-instance, multi-AZ deployment
- ✅ **Secure:** Private subnets, IAM roles, no SSH exposure
- ✅ **Scalable:** Stateless design supports horizontal scaling
- ✅ **Monitored:** Health checks, CloudWatch metrics, logging

**Key Decisions:**
1. t2.micro for cost (Free Tier)
2. Amazon Linux 2 for AWS integration
3. Stateless design for fault tolerance
4. Gunicorn for production WSGI serving
5. Systemd for process management

---

<!-- TODO: Update instance IDs after deployment -->
<!-- TODO: Test health check endpoint before deployment -->
<!-- TODO: Verify IMDSv2 configuration -->
