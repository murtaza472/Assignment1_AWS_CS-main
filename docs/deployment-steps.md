# AWS Deployment Guide

## Overview

This guide provides step-by-step instructions for deploying the UniEvent system to AWS. Follow these procedures in order to ensure a successful deployment.

---

## Prerequisites

### Local Environment
- AWS CLI installed and configured
- Python 3.8+ installed
- Git installed
- Text editor or IDE

### AWS Account Requirements
- Active AWS account
- IAM user with administrative access (for educational setup)
- AWS Free Tier eligible (recommended)

### Knowledge Requirements
- Basic AWS console navigation
- Understanding of VPC, EC2, S3 concepts
- Basic Linux command line skills

---

## Phase 1: Pre-Deployment Preparation

### Step 1.1: Clone Application Code
```bash
# Clone repository or download assignment files
cd /path/to/UniEvent-AWS-Assignment
```

### Step 1.2: Select Event API
- Complete `docs/api-evaluation.md`
- Obtain API key from selected provider
- Test API locally before deployment

### Step 1.3: Define Configuration Parameters
Document the following values:

| Parameter | Example Value | Your Value |
|-----------|---------------|------------|
| AWS Region | us-east-1 | |
| VPC CIDR | 10.0.0.0/16 | |
| Public Subnet 1 CIDR | 10.0.1.0/24 | |
| Public Subnet 2 CIDR | 10.0.2.0/24 | |
| Private Subnet 1 CIDR | 10.0.10.0/24 | |
| Private Subnet 2 CIDR | 10.0.20.0/24 | |
| S3 Bucket Name | unievent-images-yourname | |
| EC2 Instance Type | t2.micro (free tier) | |
| Key Pair Name | unievent-keypair | |

<!-- TODO: Fill in your specific values -->

---

## Phase 2: Network Infrastructure Setup

### Step 2.1: Create VPC

**Via AWS Console:**
1. Navigate to VPC Dashboard
2. Click "Create VPC"
3. Configure:
   - Name: `UniEvent-VPC`
   - IPv4 CIDR: `10.0.0.0/16`
   - Tenancy: Default
4. Click "Create VPC"
5. **Record VPC ID:** `vpc-xxxxxxxxx`

**Via AWS CLI:**
```bash
aws ec2 create-vpc \
  --cidr-block 10.0.0.0/16 \
  --tag-specifications 'ResourceType=vpc,Tags=[{Key=Name,Value=UniEvent-VPC}]'
```

### Step 2.2: Create Subnets

Create 4 subnets (2 public, 2 private) across 2 availability zones.

**Public Subnet 1:**
```bash
aws ec2 create-subnet \
  --vpc-id vpc-xxxxxxxxx \
  --cidr-block 10.0.1.0/24 \
  --availability-zone us-east-1a \
  --tag-specifications 'ResourceType=subnet,Tags=[{Key=Name,Value=UniEvent-Public-1a}]'
```

**Public Subnet 2:**
```bash
aws ec2 create-subnet \
  --vpc-id vpc-xxxxxxxxx \
  --cidr-block 10.0.2.0/24 \
  --availability-zone us-east-1b \
  --tag-specifications 'ResourceType=subnet,Tags=[{Key=Name,Value=UniEvent-Public-1b}]'
```

**Private Subnet 1:**
```bash
aws ec2 create-subnet \
  --vpc-id vpc-xxxxxxxxx \
  --cidr-block 10.0.10.0/24 \
  --availability-zone us-east-1a \
  --tag-specifications 'ResourceType=subnet,Tags=[{Key=Name,Value=UniEvent-Private-1a}]'
```

**Private Subnet 2:**
```bash
aws ec2 create-subnet \
  --vpc-id vpc-xxxxxxxxx \
  --cidr-block 10.0.20.0/24 \
  --availability-zone us-east-1b \
  --tag-specifications 'ResourceType=subnet,Tags=[{Key=Name,Value=UniEvent-Private-1b}]'
```

### Step 2.3: Create Internet Gateway

```bash
aws ec2 create-internet-gateway \
  --tag-specifications 'ResourceType=internet-gateway,Tags=[{Key=Name,Value=UniEvent-IGW}]'

aws ec2 attach-internet-gateway \
  --vpc-id vpc-xxxxxxxxx \
  --internet-gateway-id igw-xxxxxxxxx
```

### Step 2.4: Create NAT Gateway

**Allocate Elastic IP:**
```bash
aws ec2 allocate-address --domain vpc
```

**Create NAT Gateway in Public Subnet 1:**
```bash
aws ec2 create-nat-gateway \
  --subnet-id subnet-xxxxxxxxx \
  --allocation-id eipalloc-xxxxxxxxx \
  --tag-specifications 'ResourceType=nat-gateway,Tags=[{Key=Name,Value=UniEvent-NAT}]'
```

### Step 2.5: Configure Route Tables

**Public Route Table:**
```bash
# Create route table
aws ec2 create-route-table \
  --vpc-id vpc-xxxxxxxxx \
  --tag-specifications 'ResourceType=route-table,Tags=[{Key=Name,Value=UniEvent-Public-RT}]'

# Add route to Internet Gateway
aws ec2 create-route \
  --route-table-id rtb-xxxxxxxxx \
  --destination-cidr-block 0.0.0.0/0 \
  --gateway-id igw-xxxxxxxxx

# Associate with public subnets
aws ec2 associate-route-table \
  --subnet-id subnet-public1 \
  --route-table-id rtb-xxxxxxxxx

aws ec2 associate-route-table \
  --subnet-id subnet-public2 \
  --route-table-id rtb-xxxxxxxxx
```

**Private Route Table:**
```bash
# Create route table
aws ec2 create-route-table \
  --vpc-id vpc-xxxxxxxxx \
  --tag-specifications 'ResourceType=route-table,Tags=[{Key=Name,Value=UniEvent-Private-RT}]'

# Add route to NAT Gateway
aws ec2 create-route \
  --route-table-id rtb-xxxxxxxxx \
  --destination-cidr-block 0.0.0.0/0 \
  --nat-gateway-id nat-xxxxxxxxx

# Associate with private subnets
aws ec2 associate-route-table \
  --subnet-id subnet-private1 \
  --route-table-id rtb-xxxxxxxxx

aws ec2 associate-route-table \
  --subnet-id subnet-private2 \
  --route-table-id rtb-xxxxxxxxx
```

### Step 2.6: Create Security Groups

**ALB Security Group:**
```bash
aws ec2 create-security-group \
  --group-name UniEvent-ALB-SG \
  --description "Security group for UniEvent ALB" \
  --vpc-id vpc-xxxxxxxxx

aws ec2 authorize-security-group-ingress \
  --group-id sg-alb \
  --protocol tcp \
  --port 80 \
  --cidr 0.0.0.0/0

aws ec2 authorize-security-group-ingress \
  --group-id sg-alb \
  --protocol tcp \
  --port 443 \
  --cidr 0.0.0.0/0
```

**EC2 Application Security Group:**
```bash
aws ec2 create-security-group \
  --group-name UniEvent-App-SG \
  --description "Security group for UniEvent EC2 instances" \
  --vpc-id vpc-xxxxxxxxx

# Allow HTTP from ALB only
aws ec2 authorize-security-group-ingress \
  --group-id sg-app \
  --protocol tcp \
  --port 5000 \
  --source-group sg-alb
```

<!-- TODO: Record all resource IDs in deployment notes -->

---

## Phase 3: IAM Configuration

### Step 3.1: Create EC2 Instance Role

**Create trust policy file (ec2-trust-policy.json):**
```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Service": "ec2.amazonaws.com"
      },
      "Action": "sts:AssumeRole"
    }
  ]
}
```

**Create role:**
```bash
aws iam create-role \
  --role-name UniEvent-EC2-Role \
  --assume-role-policy-document file://ec2-trust-policy.json
```

### Step 3.2: Create IAM Policy

**Create policy file (unievent-policy.json):**
```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "S3ImageAccess",
      "Effect": "Allow",
      "Action": [
        "s3:GetObject",
        "s3:PutObject",
        "s3:ListBucket"
      ],
      "Resource": [
        "arn:aws:s3:::unievent-images-yourname",
        "arn:aws:s3:::unievent-images-yourname/*"
      ]
    },
    {
      "Sid": "SSMParameterAccess",
      "Effect": "Allow",
      "Action": [
        "ssm:GetParameter",
        "ssm:GetParameters"
      ],
      "Resource": "arn:aws:ssm:*:*:parameter/unievent/*"
    },
    {
      "Sid": "KMSDecrypt",
      "Effect": "Allow",
      "Action": "kms:Decrypt",
      "Resource": "*"
    }
  ]
}
```

**Attach policy:**
```bash
aws iam create-policy \
  --policy-name UniEvent-EC2-Policy \
  --policy-document file://unievent-policy.json

aws iam attach-role-policy \
  --role-name UniEvent-EC2-Role \
  --policy-arn arn:aws:iam::ACCOUNT_ID:policy/UniEvent-EC2-Policy
```

### Step 3.3: Create Instance Profile

```bash
aws iam create-instance-profile \
  --instance-profile-name UniEvent-EC2-Profile

aws iam add-role-to-instance-profile \
  --instance-profile-name UniEvent-EC2-Profile \
  --role-name UniEvent-EC2-Role
```

---

## Phase 4: S3 Configuration

### Step 4.1: Create S3 Bucket

```bash
aws s3 mb s3://unievent-images-yourname --region us-east-1
```

### Step 4.2: Block Public Access

```bash
aws s3api put-public-access-block \
  --bucket unievent-images-yourname \
  --public-access-block-configuration \
    "BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true"
```

### Step 4.3: Enable Encryption

```bash
aws s3api put-bucket-encryption \
  --bucket unievent-images-yourname \
  --server-side-encryption-configuration '{
    "Rules": [{
      "ApplyServerSideEncryptionByDefault": {
        "SSEAlgorithm": "AES256"
      }
    }]
  }'
```

### Step 4.4: Enable Versioning (Optional)

```bash
aws s3api put-bucket-versioning \
  --bucket unievent-images-yourname \
  --versioning-configuration Status=Enabled
```

---

## Phase 5: Systems Manager Parameter Store

### Step 5.1: Store API Key

```bash
aws ssm put-parameter \
  --name "/unievent/api-key" \
  --value "YOUR_API_KEY_HERE" \
  --type "SecureString" \
  --description "API key for external event service"
```

### Step 5.2: Store Additional Config

```bash
aws ssm put-parameter \
  --name "/unievent/api-endpoint" \
  --value "https://api.example.com/events" \
  --type "String"

aws ssm put-parameter \
  --name "/unievent/s3-bucket" \
  --value "unievent-images-yourname" \
  --type "String"
```

---

## Phase 6: EC2 Instance Deployment

### Step 6.1: Create EC2 Key Pair

```bash
aws ec2 create-key-pair \
  --key-name unievent-keypair \
  --query 'KeyMaterial' \
  --output text > unievent-keypair.pem

chmod 400 unievent-keypair.pem
```

### Step 6.2: Create User Data Script

**File: user-data.sh**
```bash
#!/bin/bash
# Update system
yum update -y

# Install Python 3 and pip
yum install -y python3 python3-pip git

# Install application dependencies
cd /home/ec2-user
git clone https://github.com/yourusername/unievent-app.git
cd unievent-app

pip3 install -r requirements.txt

# Start application
nohup python3 main.py > /var/log/unievent.log 2>&1 &
```

### Step 6.3: Launch EC2 Instances

**Instance 1 (AZ 1a):**
```bash
aws ec2 run-instances \
  --image-id ami-0c55b159cbfafe1f0 \
  --instance-type t2.micro \
  --key-name unievent-keypair \
  --subnet-id subnet-private1 \
  --security-group-ids sg-app \
  --iam-instance-profile Name=UniEvent-EC2-Profile \
  --user-data file://user-data.sh \
  --tag-specifications 'ResourceType=instance,Tags=[{Key=Name,Value=UniEvent-App-1}]'
```

**Instance 2 (AZ 1b):**
```bash
aws ec2 run-instances \
  --image-id ami-0c55b159cbfafe1f0 \
  --instance-type t2.micro \
  --key-name unievent-keypair \
  --subnet-id subnet-private2 \
  --security-group-ids sg-app \
  --iam-instance-profile Name=UniEvent-EC2-Profile \
  --user-data file://user-data.sh \
  --tag-specifications 'ResourceType=instance,Tags=[{Key=Name,Value=UniEvent-App-2}]'
```

<!-- TODO: Update AMI ID for your region -->

---

## Phase 7: Load Balancer Configuration

### Step 7.1: Create Target Group

```bash
aws elbv2 create-target-group \
  --name UniEvent-TG \
  --protocol HTTP \
  --port 5000 \
  --vpc-id vpc-xxxxxxxxx \
  --health-check-protocol HTTP \
  --health-check-path /health \
  --health-check-interval-seconds 30 \
  --healthy-threshold-count 2 \
  --unhealthy-threshold-count 3
```

### Step 7.2: Register Targets

```bash
aws elbv2 register-targets \
  --target-group-arn arn:aws:elasticloadbalancing:... \
  --targets Id=i-instance1 Id=i-instance2
```

### Step 7.3: Create Application Load Balancer

```bash
aws elbv2 create-load-balancer \
  --name UniEvent-ALB \
  --subnets subnet-public1 subnet-public2 \
  --security-groups sg-alb \
  --scheme internet-facing \
  --type application \
  --ip-address-type ipv4
```

### Step 7.4: Create Listener

```bash
aws elbv2 create-listener \
  --load-balancer-arn arn:aws:elasticloadbalancing:... \
  --protocol HTTP \
  --port 80 \
  --default-actions Type=forward,TargetGroupArn=arn:aws:elasticloadbalancing:...
```

---

## Phase 8: Verification and Testing

### Step 8.1: Check Instance Health

```bash
aws elbv2 describe-target-health \
  --target-group-arn arn:aws:elasticloadbalancing:...
```

Expected output: Targets show "healthy" state

### Step 8.2: Test Application

```bash
# Get ALB DNS name
aws elbv2 describe-load-balancers \
  --names UniEvent-ALB \
  --query 'LoadBalancers[0].DNSName' \
  --output text

# Test with curl
curl http://ALB-DNS-NAME
```

### Step 8.3: Verify Fault Tolerance

1. Stop one EC2 instance
2. Wait for health check to mark it unhealthy
3. Verify application still accessible via ALB
4. Restart instance and verify it rejoins pool

---

---

## Phase 8.5: Local Testing (Before AWS Deployment)

### Step 8.5.1: Test Application Locally

Before deploying to AWS, test the application on your local machine:

```bash
# 1. Navigate to app directory
cd app

# 2. Create virtual environment
python3 -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Create .env file from example
cp .env.sample .env

# 5. Edit .env with your Ticketmaster API key
nano .env
# Set: API_KEY=your_ticketmaster_api_key_here
# Set: ENVIRONMENT=development
# Set: S3_BUCKET=test-bucket (optional for local)

# 6. Run Flask development server
python main.py
```

**Expected output:**
```
INFO - Starting UniEvent Flask application
INFO - Environment: development
INFO - API Endpoint: https://app.ticketmaster.com/discovery/v2/events.json
 * Running on http://0.0.0.0:5000
```

**Test endpoints:**
```bash
# In another terminal
curl http://localhost:5000/health
# Expected: {"status": "healthy", ...}

curl http://localhost:5000/
# Expected: HTML page

curl http://localhost:5000/api/events
# Expected: JSON with events
```

### Step 8.5.2: Test with Gunicorn (Production Server)

```bash
# Still in app/ directory with venv activated

# Install gunicorn (should already be in requirements.txt)
pip install gunicorn

# Run with Gunicorn
gunicorn --bind 0.0.0.0:5000 --workers 2 main:app

# Test same endpoints as above
curl http://localhost:5000/health
```

### Step 8.5.3: Verify API Integration

```bash
# Test manual API fetch (requires valid API_KEY in .env)
curl -X POST http://localhost:5000/api/fetch \
  -H "X-Admin-Key: dev-admin-key"

# Check logs for API call success
# Should see: "Successfully fetched X events from Ticketmaster"
```

---

## Phase 8.6: EC2 Application Deployment

### Step 8.6.1: Initial EC2 Setup

After launching EC2 instances (from Phase 6), SSH in and run setup:

```bash
# SSH into EC2 instance
ssh -i your-keypair.pem ec2-user@ec2-XX-XXX-XXX-XXX.compute-1.amazonaws.com

# Create application directory
sudo mkdir -p /opt/unievent
sudo chown ec2-user:ec2-user /opt/unievent

# Download deployment scripts
cd /opt/unievent

# Option A: Clone from Git repository
git clone https://github.com/your-username/UniEvent-AWS-Assignment.git .

# Option B: Upload files via SCP (from your local machine)
# scp -i your-keypair.pem -r UniEvent-AWS-Assignment/* ec2-user@ec2-IP:/opt/unievent/

# Run EC2 setup script
chmod +x deploy/ec2-setup.sh
sudo bash deploy/ec2-setup.sh
```

**Script will install:**
- Python 3.9+
- pip and virtualenv
- Git
- Nginx
- AWS CLI

### Step 8.6.2: Configure Application Environment

```bash
cd /opt/unievent

# Option A: Use environment variables (simpler)
cp deploy/.env.example app/.env
nano app/.env

# Edit these values:
# - ENVIRONMENT=production
# - API_KEY=your_ticketmaster_key
# - S3_BUCKET=your-bucket-name
# - AWS_REGION=your-region

# Option B: Use SSM Parameter Store (recommended for production)
aws ssm put-parameter \
  --name /unievent/api-key \
  --value "YOUR_TICKETMASTER_API_KEY" \
  --type SecureString \
  --region ap-southeast-1

aws ssm put-parameter \
  --name /unievent/s3-bucket \
  --value "your-bucket-name" \
  --type String \
  --region ap-southeast-1

aws ssm put-parameter \
  --name /unievent/api-endpoint \
  --value "https://app.ticketmaster.com/discovery/v2/events.json" \
  --type String \
  --region ap-southeast-1

# Verify IAM instance profile has SSM permissions
aws ssm get-parameter --name /unievent/api-key --with-decryption
```

### Step 8.6.3: Manual Application Start (Testing)

```bash
cd /opt/unievent

# Run application setup script
bash deploy/run-app.sh

# This script will:
# 1. Create virtual environment
# 2. Install dependencies
# 3. Load environment variables
# 4. Start Gunicorn

# Expected output:
# ========================================
# Starting UniEvent Application
# ========================================
# Gunicorn workers: 3
# [INFO] Starting gunicorn 21.2.0
# [INFO] Listening at: http://0.0.0.0:5000
```

**Test from EC2 instance:**
```bash
# In another SSH session
curl http://localhost:5000/health
curl http://localhost:5000/
```

### Step 8.6.4: Install Systemd Service (Auto-start)

```bash
# Copy service file to systemd directory
sudo cp /opt/unievent/deploy/systemd-unievent.service /etc/systemd/system/

# Edit service file if needed (e.g., change user, paths)
sudo nano /etc/systemd/system/unievent.service

# Reload systemd daemon
sudo systemctl daemon-reload

# Enable service (start on boot)
sudo systemctl enable unievent

# Start service
sudo systemctl start unievent

# Check status
sudo systemctl status unievent
```

**Expected output:**
```
● unievent.service - UniEvent Flask Application
   Loaded: loaded (/etc/systemd/system/unievent.service; enabled)
   Active: active (running) since ...
   Main PID: 1234 (gunicorn)
```

**View logs:**
```bash
# Follow logs in real-time
sudo journalctl -u unievent -f

# View last 50 lines
sudo journalctl -u unievent -n 50

# View logs from today
sudo journalctl -u unievent --since today
```

### Step 8.6.5: Configure Nginx (Optional - Pattern B)

Only needed if using ALB → Nginx → Gunicorn architecture:

```bash
# Copy Nginx configuration
sudo cp /opt/unievent/deploy/nginx-unievent.conf /etc/nginx/conf.d/

# Test Nginx configuration
sudo nginx -t

# If OK, restart Nginx
sudo systemctl restart nginx
sudo systemctl enable nginx

# Verify Nginx is running
sudo systemctl status nginx

# Test through Nginx
curl http://localhost/health
```

**Note:** Update ALB target group to port 80 if using Nginx.

### Step 8.6.6: Test from ALB (External Access)

Once ALB is configured and healthy:

```bash
# From your local machine
ALB_DNS="unievent-alb-123456789.ap-southeast-1.elb.amazonaws.com"

curl http://$ALB_DNS/health
curl http://$ALB_DNS/
curl http://$ALB_DNS/api/events

# Or open in browser
# http://unievent-alb-123456789.ap-southeast-1.elb.amazonaws.com
```

---

## Phase 8.7: Multi-Instance Deployment

### Step 8.7.1: Deploy Second Instance

Repeat Steps 8.6.1 through 8.6.4 on second EC2 instance.

**Important:** Both instances must have:
- Same configuration (API key, S3 bucket)
- Same application code version
- IAM instance profile attached
- Registered in same ALB target group

### Step 8.7.2: Verify Load Distribution

```bash
# Make multiple requests to ALB
for i in {1..10}; do
  curl http://$ALB_DNS/health | jq '.instance_id'
done

# You should see responses from both instances
# "instance_id": "i-1234567890abcdef0"
# "instance_id": "i-0987654321fedcba0"
```

### Step 8.7.3: Test Fault Tolerance

```bash
# 1. Stop application on one instance
ssh -i keypair.pem ec2-user@instance1
sudo systemctl stop unievent

# 2. Check ALB marks it unhealthy (wait ~90 seconds)
aws elbv2 describe-target-health \
  --target-group-arn arn:aws:elasticloadbalancing:...

# 3. Verify application still accessible via ALB
curl http://$ALB_DNS/

# 4. Restart application
sudo systemctl start unievent

# 5. Verify it becomes healthy again
```

---

## Phase 9: Monitoring Setup

### Step 9.1: Enable VPC Flow Logs

```bash
aws ec2 create-flow-logs \
  --resource-type VPC \
  --resource-ids vpc-xxxxxxxxx \
  --traffic-type ALL \
  --log-destination-type cloud-watch-logs \
  --log-group-name /aws/vpc/unievent
```

### Step 9.2: Create CloudWatch Alarms

**High CPU alarm:**
```bash
aws cloudwatch put-metric-alarm \
  --alarm-name unievent-high-cpu \
  --alarm-description "Alert when CPU exceeds 80%" \
  --metric-name CPUUtilization \
  --namespace AWS/EC2 \
  --statistic Average \
  --period 300 \
  --threshold 80 \
  --comparison-operator GreaterThanThreshold
```

---

## Troubleshooting

### Issue: Instances not healthy
- Check security group allows ALB -> EC2 traffic
- Verify application is running on correct port
- Check /health endpoint returns 200 OK

### Issue: Cannot access ALB
- Verify ALB is in public subnets
- Check security group allows inbound HTTP/HTTPS
- Confirm Internet Gateway attached

### Issue: API calls failing from EC2
- Verify NAT Gateway in public subnet
- Check route table for private subnets
- Confirm API key in Parameter Store

---

## Cleanup (After Grading)

To avoid ongoing charges:

```bash
# Delete ALB
aws elbv2 delete-load-balancer --load-balancer-arn ...

# Terminate EC2 instances
aws ec2 terminate-instances --instance-ids i-xxx i-yyy

# Delete NAT Gateway and release EIP
aws ec2 delete-nat-gateway --nat-gateway-id nat-xxx
aws ec2 release-address --allocation-id eipalloc-xxx

# Delete VPC (will cascade delete subnets, route tables, etc.)
aws ec2 delete-vpc --vpc-id vpc-xxx

# Empty and delete S3 bucket
aws s3 rm s3://unievent-images-yourname --recursive
aws s3 rb s3://unievent-images-yourname
```

---

<!-- TODO: Add screenshots for console-based deployment -->
<!-- TODO: Test all commands before submission -->
