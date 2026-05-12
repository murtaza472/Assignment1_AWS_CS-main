# UniEvent Deployment Notes

This document explains the deployment files and how they support AWS EC2 deployment.

## 📁 Deployment Files Overview

| File | Purpose | When to Use |
|------|---------|-------------|
| `ec2-setup.sh` | Initial EC2 instance setup | Once per instance (first time) |
| `run-app.sh` | Start application with Gunicorn | Development or manual testing |
| `.env.example` | Environment variables template | Copy to `.env` and configure |
| `gunicorn.conf.py` | Production WSGI server config | Automatic (used by systemd) |
| `nginx-unievent.conf` | Reverse proxy config (optional) | If using Nginx in front of Gunicorn |
| `systemd-unievent.service` | System service definition | Production deployment |
| `deployment-notes.md` | This file | Reference documentation |

---

## 🏗️ Architecture Patterns

### Pattern A: ALB → Gunicorn (Recommended)

**Simplest production deployment:**

```
Internet
    ↓
Application Load Balancer (ALB)
    ↓ Port 80/443 → Port 5000
EC2 Instance (Private Subnet)
    ↓
Gunicorn (0.0.0.0:5000)
    ↓
Flask Application
```

**Configuration:**
- ALB target group: Port 5000, HTTP
- Gunicorn binds to `0.0.0.0:5000`
- No Nginx needed
- Simplest setup for student projects

**Files needed:**
- `ec2-setup.sh` (one-time)
- `.env` (from `.env.example`)
- `systemd-unievent.service`
- `gunicorn.conf.py`

---

### Pattern B: ALB → Nginx → Gunicorn (Advanced)

**With Nginx reverse proxy:**

```
Internet
    ↓
Application Load Balancer (ALB)
    ↓ Port 80/443 → Port 80
EC2 Instance (Private Subnet)
    ↓
Nginx (:80)
    ↓ 127.0.0.1:5000
Gunicorn (127.0.0.1:5000)
    ↓
Flask Application
```

**Benefits:**
- Static file caching (CSS, JS, images)
- Additional request buffering
- Rate limiting (if needed)
- Extra layer of security

**Configuration:**
- ALB target group: Port 80, HTTP
- Nginx listens on `0.0.0.0:80`
- Gunicorn binds to `127.0.0.1:5000`

**Files needed:**
- All files from Pattern A
- `nginx-unievent.conf`

---

## 📋 Deployment Workflows

### Local Development (Your Laptop)

**Setup:**
```bash
# 1. Navigate to app directory
cd app

# 2. Create virtual environment
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Create .env file
cp .env.sample .env
nano .env  # Edit with your API key

# 5. Run development server
python main.py
```

**Access:** http://localhost:5000

**Files used:**
- `.env.sample` → `.env`
- `requirements.txt`
- `main.py`

---

### Single EC2 Instance Deployment

**Initial Setup (once):**
```bash
# 1. SSH into EC2
ssh -i your-key.pem ec2-user@ec2-XX-XXX-XXX-XXX.compute-1.amazonaws.com

# 2. Download/clone your code
sudo mkdir -p /opt/unievent
sudo chown ec2-user:ec2-user /opt/unievent
cd /opt/unievent
git clone <your-repo> .

# 3. Run setup script
chmod +x deploy/ec2-setup.sh
sudo bash deploy/ec2-setup.sh

# 4. Configure environment (IMPORTANT!)
cp deploy/.env.example .env
nano .env  # Set API_KEY, S3_BUCKET, etc.

# Or use SSM Parameter Store (better for production)
# aws ssm put-parameter --name /unievent/api-key --value "YOUR_KEY" --type SecureString

# 5. Install systemd service
sudo cp deploy/systemd-unievent.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable unievent
sudo systemctl start unievent

# 6. Check status
sudo systemctl status unievent
sudo journalctl -u unievent -f
```

**Updating Code:**
```bash
cd /opt/unievent
git pull
source app/venv/bin/activate
pip install -r app/requirements.txt
sudo systemctl restart unievent
```

---

### Multi-Instance Deployment (High Availability)

**Same as single instance, but:**

1. **Launch 2+ EC2 instances** (in different Availability Zones)
2. **Run setup on each instance** (same steps as above)
3. **ALB distributes traffic** across all healthy instances
4. **Stateless design** - no session data on instances (uses S3 for shared state)

**Key Differences:**
- Events are cached per-instance (acceptable with 1-hour TTL)
- S3 provides shared event data if API fails
- Load balancer health checks determine which instances receive traffic

**Deployment Strategy:**
```bash
# Rolling deployment (zero downtime):
# 1. Update Instance 1, wait for health check to pass
# 2. Update Instance 2, wait for health check to pass
# Continue for all instances
```

---

## 🔄 How ALB Integrates

### ALB Configuration

**Target Group Settings:**
- Protocol: HTTP
- Port: 5000 (Pattern A) or 80 (Pattern B)
- Health check path: `/health`
- Health check interval: 30 seconds
- Healthy threshold: 2 consecutive successes
- Unhealthy threshold: 3 consecutive failures
- Timeout: 5 seconds

**Listener Rules:**
- HTTP:80 → Forward to target group
- HTTPS:443 → Forward to target group (if SSL configured)

**Connection Draining:**
- Deregistration delay: 30 seconds
- Allows in-flight requests to complete before instance shutdown

### Health Check Flow

```
ALB sends: GET /health
    ↓
Gunicorn receives request
    ↓
Flask /health route returns {"status": "healthy"}
    ↓
ALB receives 200 OK
    ↓
Instance marked healthy
```

If health check fails 3 times:
- ALB stops sending traffic to that instance
- Other instances continue serving requests
- Failed instance can recover (auto-healing)

---

## 🔐 Security Considerations

### IAM Instance Profile

EC2 instances need IAM permissions:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "ssm:GetParameter",
        "ssm:GetParameters"
      ],
      "Resource": "arn:aws:ssm:*:*:parameter/unievent/*"
    },
    {
      "Effect": "Allow",
      "Action": [
        "s3:PutObject",
        "s3:GetObject",
        "s3:DeleteObject"
      ],
      "Resource": "arn:aws:s3:::your-bucket-name/*"
    },
    {
      "Effect": "Allow",
      "Action": [
        "s3:ListBucket"
      ],
      "Resource": "arn:aws:s3:::your-bucket-name"
    }
  ]
}
```

### Security Groups

**ALB Security Group:**
- Inbound: 80 (HTTP), 443 (HTTPS) from 0.0.0.0/0
- Outbound: 5000 (or 80) to EC2 security group

**EC2 Security Group:**
- Inbound: 5000 (or 80) from ALB security group only
- Outbound: 443 (HTTPS) to 0.0.0.0/0 (for API calls, S3)

### Secrets Management

**Development:** `.env` file (never commit!)

**Production:** AWS SSM Parameter Store
```bash
aws ssm put-parameter \
  --name /unievent/api-key \
  --value "YOUR_TICKETMASTER_KEY" \
  --type SecureString \
  --region ap-southeast-1
```

---

## 🚀 Quick Reference

### Common Commands

```bash
# View application logs
sudo journalctl -u unievent -f

# Restart application
sudo systemctl restart unievent

# Check application status
sudo systemctl status unievent

# Test health endpoint
curl http://localhost:5000/health

# View Nginx logs (if using Nginx)
sudo tail -f /var/log/nginx/unievent-access.log
sudo tail -f /var/log/nginx/unievent-error.log

# Check listening ports
sudo netstat -tlnp | grep 5000
```

### Testing Checklist

- [ ] Health check returns 200 OK: `curl localhost:5000/health`
- [ ] Home page loads: `curl localhost:5000/`
- [ ] API endpoint works: `curl localhost:5000/api/events`
- [ ] Systemd service starts: `sudo systemctl start unievent`
- [ ] Service survives reboot: `sudo reboot` then check status
- [ ] ALB health check passes (view in AWS Console)
- [ ] Events display with images
- [ ] S3 image uploads work (check bucket)

---

## 🎓 Educational Notes

### Why This Architecture?

1. **ALB (Elastic Load Balancer)**
   - Distributes traffic across multiple EC2 instances
   - Provides automatic health checking
   - Enables zero-downtime deployments

2. **Private Subnets**
   - EC2 instances have no public IP addresses
   - Cannot be accessed directly from internet
   - More secure (reduces attack surface)

3. **NAT Gateway**
   - Allows private instances to make outbound requests
   - Used for: API calls to Ticketmaster, S3 uploads
   - One-way traffic: outbound only

4. **Systemd Service**
   - Automatically starts app on boot
   - Restarts app if it crashes
   - Production-grade process management

5. **Gunicorn vs Flask Dev Server**
   - Flask dev server: single-threaded, not production-ready
   - Gunicorn: multi-worker, production WSGI server
   - Can handle concurrent requests

### Explaining in Viva/Presentation

**Q: Why use Gunicorn instead of Flask's server?**
> Flask's built-in server is single-threaded and meant for development only. Gunicorn is a production WSGI server that can handle multiple concurrent requests using worker processes.

**Q: Why is the EC2 instance in a private subnet?**
> For security. The instance doesn't need to be publicly accessible - the ALB is the only public-facing component. This reduces the attack surface and follows the principle of least privilege.

**Q: How does the EC2 instance fetch data from Ticketmaster if it's in a private subnet?**
> Through a NAT Gateway. The NAT Gateway allows outbound internet access while preventing inbound connections, maintaining security.

**Q: What happens if one EC2 instance fails?**
> The ALB health check will detect the failure within 90 seconds (3 failed checks × 30s interval) and stop routing traffic to that instance. The other instance(s) continue serving requests, ensuring high availability.

---

## 📞 Troubleshooting

### Application won't start

```bash
# Check logs
sudo journalctl -u unievent -n 50

# Common issues:
# - Missing API_KEY: Check .env or SSM Parameter Store
# - Port already in use: sudo netstat -tlnp | grep 5000
# - Permission denied: Check file ownership (should be ec2-user)
# - Module not found: Activate venv and reinstall requirements
```

### ALB health check failing

```bash
# Test health endpoint locally
curl http://localhost:5000/health

# Check security group allows ALB → EC2 on port 5000
# Check Gunicorn is binding to 0.0.0.0, not 127.0.0.1
# Check systemd service is running: sudo systemctl status unievent
```

### No events displaying

```bash
# Check API key is set
echo $API_KEY

# Test API manually
curl "https://app.ticketmaster.com/discovery/v2/events.json?apikey=YOUR_KEY&size=5"

# Check application logs
sudo journalctl -u unievent -f

# Test API endpoint
curl http://localhost:5000/api/events
```

---

**For more details, see:**
- `/docs/deployment-steps.md` - Detailed deployment guide
- `/infrastructure/aws-architecture.md` - Architecture overview
- `/README.md` - Project documentation
