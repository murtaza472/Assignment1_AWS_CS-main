# Elastic Load Balancing Design

## Overview

This document details the Application Load Balancer (ALB) configuration for the UniEvent system, including traffic distribution, health checks, and failure handling mechanisms.

---

## 1. Load Balancer Selection

### 1.1 ELB Type Comparison

| Feature | Application LB | Network LB | Classic LB |
|---------|----------------|------------|------------|
| **OSI Layer** | Layer 7 (HTTP/HTTPS) | Layer 4 (TCP/UDP) | Layer 4/7 |
| **Routing** | Path/host-based | Connection-based | Basic |
| **WebSockets** | ✅ Yes | ✅ Yes | Limited |
| **HTTP/2** | ✅ Yes | ❌ No | ❌ No |
| **Target Types** | Instance, IP, Lambda | Instance, IP | Instance only |
| **Health Checks** | HTTP/HTTPS | TCP, HTTP/HTTPS | TCP, HTTP/HTTPS |
| **Free Tier** | ✅ 750 hours/month | ❌ No | Deprecated |
| **Use Case** | Web applications | High performance, low latency | Legacy (avoid) |
| **Decision** | ✅ **Selected** | | ❌ |

**Selected:** Application Load Balancer (ALB)

**Justification:**
- Layer 7 routing suitable for HTTP traffic
- Advanced health checks (HTTP endpoint testing)
- Free Tier eligible (750 hours/month for 12 months)
- Future extensibility (path-based routing, WebSocket support)
- Modern AWS best practice

---

## 2. ALB Configuration

### 2.1 Basic Settings

| Parameter | Value | Justification |
|-----------|-------|---------------|
| **Name** | UniEvent-ALB | Descriptive naming |
| **Scheme** | Internet-facing | Public-facing web application |
| **IP Address Type** | IPv4 | Standard (IPv6 optional) |
| **Availability Zones** | us-east-1a, us-east-1b | Multi-AZ for high availability |
| **Subnets** | Public-1a, Public-1b | Internet Gateway access required |
| **Security Group** | UniEvent-ALB-SG | Firewall rules |

### 2.2 Listener Configuration

**Listener 1: HTTP (Port 80)**

| Setting | Value |
|---------|-------|
| **Protocol** | HTTP |
| **Port** | 80 |
| **Default Action** | Forward to UniEvent-TG |

**Optional Listener 2: HTTPS (Port 443)**

| Setting | Value |
|---------|-------|
| **Protocol** | HTTPS |
| **Port** | 443 |
| **SSL Certificate** | AWS Certificate Manager (ACM) |
| **SSL Policy** | ELBSecurityPolicy-TLS-1-2-2017-01 |
| **Default Action** | Forward to UniEvent-TG |

**Note:** HTTPS requires domain name and ACM certificate (optional for educational project)

### 2.3 Attributes

| Attribute | Value | Purpose |
|-----------|-------|---------|
| **Idle Timeout** | 60 seconds | Connection timeout |
| **Deletion Protection** | Disabled | Allow easy cleanup |
| **Access Logs** | Disabled (or S3) | Audit trail (optional) |
| **HTTP/2** | Enabled | Performance |
| **Cross-Zone Load Balancing** | Enabled (default) | Distribute evenly across AZs |
| **Drop Invalid Headers** | Enabled | Security |

---

## 3. Target Group Configuration

### 3.1 Target Group Settings

| Parameter | Value | Justification |
|-----------|-------|---------------|
| **Name** | UniEvent-TG | Descriptive naming |
| **Target Type** | Instance | EC2 instances |
| **Protocol** | HTTP | Application uses HTTP |
| **Port** | 5000 | Flask application port |
| **VPC** | UniEvent-VPC | Same VPC as EC2 instances |
| **Protocol Version** | HTTP1 | Standard (HTTP2 for advanced) |

### 3.2 Health Check Configuration

**Critical for Fault Tolerance:**

| Parameter | Value | Justification |
|-----------|-------|---------------|
| **Protocol** | HTTP | Application-level check |
| **Path** | /health | Dedicated health endpoint |
| **Port** | 5000 (traffic port) | Same as application |
| **Interval** | 30 seconds | Frequent enough to detect failures |
| **Timeout** | 5 seconds | Generous for network latency |
| **Healthy Threshold** | 2 consecutive successes | Quick recovery (60 seconds) |
| **Unhealthy Threshold** | 3 consecutive failures | Avoid false positives (90 seconds) |
| **Success Codes** | 200 | HTTP OK |

**Health Check Timeline:**

```
Instance launches:
  ↓
0s: Initial state = "initializing"
  ↓
30s: First health check (may fail if app still starting)
  ↓
60s: Second health check (if successful)
  ↓
90s: Third health check (if successful) → Instance marked HEALTHY
  ↓
Traffic starts flowing to instance

Instance failure:
  ↓
0s: Instance stops responding
  ↓
30s: First failed health check
  ↓
60s: Second failed health check
  ↓
90s: Third failed health check → Instance marked UNHEALTHY
  ↓
Traffic stops flowing to instance
```

**Key Decisions:**
- **30s interval:** Fast failure detection without overwhelming instance
- **3 failures:** 90 seconds total (prevents transient issues from triggering failover)
- **2 successes:** 60 seconds recovery (gets instance back in service quickly)

### 3.3 Registered Targets

**Targets:**
| Instance ID | Instance Name | AZ | Initial State |
|-------------|---------------|-----|---------------|
| i-xxxxxxxxx | UniEvent-App-1 | us-east-1a | healthy |
| i-yyyyyyyyy | UniEvent-App-2 | us-east-1b | healthy |

**Registration:**
```bash
aws elbv2 register-targets \
  --target-group-arn arn:aws:elasticloadbalancing:us-east-1:123456789:targetgroup/UniEvent-TG/xxxxx \
  --targets Id=i-xxxxxxxxx Id=i-yyyyyyyyy
```

---

## 4. Traffic Distribution

### 4.1 Load Balancing Algorithm

**Algorithm:** Round Robin (default for ALB)

**Behavior:**
- Request 1 → Instance 1
- Request 2 → Instance 2
- Request 3 → Instance 1
- Request 4 → Instance 2
- ...

**Alternative:** Least Outstanding Requests (ALB feature)
- Routes to instance with fewest active requests
- Better for variable request durations
- Enable via target group attributes

### 4.2 Sticky Sessions (Session Affinity)

**Current Configuration:** Disabled

**Justification:** Application is stateless (no session data on instances)

**If Needed (Future):**
```bash
aws elbv2 modify-target-group-attributes \
  --target-group-arn arn:aws:... \
  --attributes Key=stickiness.enabled,Value=true \
               Key=stickiness.type,Value=lb_cookie \
               Key=stickiness.lb_cookie.duration_seconds,Value=86400
```

### 4.3 Connection Draining

**Setting:** Deregistration Delay = 300 seconds (default)

**Behavior:**
- When instance is deregistered (or unhealthy), ALB stops sending new requests
- Existing connections allowed to complete for up to 300 seconds
- After 300 seconds, connections forcibly closed

**Use Case:** Graceful shutdown during deployment or scaling

---

## 5. Health Checks and Failure Detection

### 5.1 Health Check Endpoint Implementation

**Application Code (Flask):**
```python
@app.route('/health')
def health_check():
    """Simple health check endpoint for ALB"""
    return {
        'status': 'healthy',
        'timestamp': datetime.utcnow().isoformat(),
        'version': '1.0'
    }, 200

# Advanced health check (optional)
@app.route('/health')
def health_check():
    """Comprehensive health check"""
    checks = {
        'application': 'ok',
        's3_access': check_s3(),
        'ssm_access': check_ssm(),
        'api_reachable': check_external_api()
    }
    
    # Return 200 if all checks pass, 503 if any fail
    all_healthy = all(v == 'ok' for v in checks.values())
    status_code = 200 if all_healthy else 503
    
    return {'status': 'healthy' if all_healthy else 'unhealthy', 'checks': checks}, status_code
```

**Test Health Endpoint:**
```bash
# From EC2 instance
curl -v http://localhost:5000/health

# From ALB (check CloudWatch metrics)
aws cloudwatch get-metric-statistics \
  --namespace AWS/ApplicationELB \
  --metric-name HealthyHostCount \
  --dimensions Name=TargetGroup,Value=targetgroup/UniEvent-TG/xxxxx \
  --start-time 2024-01-15T00:00:00Z \
  --end-time 2024-01-15T23:59:59Z \
  --period 300 \
  --statistics Average
```

### 5.2 Failure Scenarios

**Scenario 1: Application Crash**
```
t=0s: Application crashes, stops responding to requests
t=30s: First health check fails (timeout or non-200 response)
t=60s: Second health check fails
t=90s: Third health check fails → Instance marked UNHEALTHY
t=90s: ALB stops sending traffic to this instance
t=90s: All traffic routed to healthy instance(s)
Result: 90 seconds of degraded performance, then full recovery
```

**Scenario 2: EC2 Instance Failure**
```
t=0s: EC2 instance terminates (hardware failure, OS crash)
t=30s: First health check fails (network unreachable)
t=60s: Second health check fails
t=90s: Third health check fails → Instance marked UNHEALTHY
t=90s: ALB stops routing traffic
Result: Same as application crash
```

**Scenario 3: Transient Network Issue**
```
t=0s: Brief network hiccup (1-2 health checks fail)
t=30s: Health check fails
t=60s: Health check succeeds
Result: Only 1 failed check, instance stays HEALTHY (threshold is 3)
Benefit: Prevents false positives from minor issues
```

### 5.3 Recovery Process

**Automatic Recovery:**
```
Instance is UNHEALTHY
  ↓
(Issue is resolved: app restarts, network restored, etc.)
  ↓
t=0s: First health check succeeds
  ↓
t=30s: Second health check succeeds → Instance marked HEALTHY
  ↓
t=30s: ALB starts sending traffic again
Result: 30 seconds to recovery after issue resolved
```

---

## 6. Security Configuration

### 6.1 Security Group

**Name:** UniEvent-ALB-SG

**Inbound Rules:**
| Type | Protocol | Port | Source | Purpose |
|------|----------|------|--------|---------|
| HTTP | TCP | 80 | 0.0.0.0/0 | Public web access |
| HTTPS | TCP | 443 | 0.0.0.0/0 | Secure web access (optional) |

**Outbound Rules:**
| Type | Protocol | Port | Destination | Purpose |
|------|----------|------|-------------|---------|
| Custom TCP | TCP | 5000 | UniEvent-App-SG | Forward to EC2 instances |

**Security Best Practices:**
- ✅ Allow inbound from internet (public service)
- ✅ Restrict outbound to app instances only
- ✅ Use security group references (not CIDR) for app communication

### 6.2 HTTPS/TLS (Optional Enhancement)

**Prerequisites:**
1. Domain name (e.g., unievent.example.com)
2. SSL/TLS certificate from ACM

**Setup:**
```bash
# Request certificate
aws acm request-certificate \
  --domain-name unievent.example.com \
  --validation-method DNS

# Add HTTPS listener
aws elbv2 create-listener \
  --load-balancer-arn arn:aws:... \
  --protocol HTTPS \
  --port 443 \
  --certificates CertificateArn=arn:aws:acm:... \
  --default-actions Type=forward,TargetGroupArn=arn:aws:...

# Optional: Redirect HTTP to HTTPS
aws elbv2 modify-listener \
  --listener-arn arn:aws:... \
  --default-actions Type=redirect,RedirectConfig='{Protocol=HTTPS,Port=443,StatusCode=HTTP_301}'
```

**SSL Policy:** ELBSecurityPolicy-TLS-1-2-2017-01
- Minimum TLS 1.2
- Strong cipher suites
- PFS (Perfect Forward Secrecy)

---

## 7. Monitoring and Metrics

### 7.1 CloudWatch Metrics

**Key Metrics:**

| Metric | Description | Alert Threshold |
|--------|-------------|-----------------|
| **HealthyHostCount** | Number of healthy targets | < 2 (alert if < minimum) |
| **UnHealthyHostCount** | Number of unhealthy targets | > 0 (investigate) |
| **TargetResponseTime** | Average response time | > 2 seconds (performance issue) |
| **RequestCount** | Total requests | - (for capacity planning) |
| **HTTPCode_Target_2XX_Count** | Successful responses | - |
| **HTTPCode_Target_4XX_Count** | Client errors | High rate (application issue) |
| **HTTPCode_Target_5XX_Count** | Server errors | > 0 (application error) |
| **TargetConnectionErrorCount** | Failed connections to targets | > 0 (health check issue) |

**CloudWatch Alarms (Recommended):**
```bash
# Alert when no healthy instances
aws cloudwatch put-metric-alarm \
  --alarm-name unievent-no-healthy-instances \
  --alarm-description "Alert when all instances are unhealthy" \
  --metric-name HealthyHostCount \
  --namespace AWS/ApplicationELB \
  --statistic Average \
  --period 60 \
  --evaluation-periods 2 \
  --threshold 1 \
  --comparison-operator LessThanThreshold \
  --dimensions Name=LoadBalancer,Value=app/UniEvent-ALB/xxxxx
```

### 7.2 Access Logs (Optional)

**Purpose:** Detailed request-level logs

**Configuration:**
```bash
aws elbv2 modify-load-balancer-attributes \
  --load-balancer-arn arn:aws:... \
  --attributes Key=access_logs.s3.enabled,Value=true \
               Key=access_logs.s3.bucket,Value=unievent-alb-logs \
               Key=access_logs.s3.prefix,Value=alb-logs
```

**Log Format (sample):**
```
http 2024-01-15T12:00:00.123456Z app/UniEvent-ALB/xxx 
1.2.3.4:12345 10.0.10.10:5000 0.001 0.002 0.000 200 200 
100 200 "GET https://unievent-alb-xxx.us-east-1.elb.amazonaws.com:443/ HTTP/1.1"
"Mozilla/5.0..." - - arn:aws:elasticloadbalancing:...
```

**Use Cases:**
- Troubleshooting user issues
- Security analysis (unusual access patterns)
- Compliance (audit trail)

---

## 8. High Availability Design

### 8.1 Multi-AZ Deployment

**Configuration:**
- ALB spans 2 Availability Zones (us-east-1a, us-east-1b)
- Each AZ has:
  - 1 public subnet (for ALB nodes)
  - 1 private subnet (for EC2 instances)

**Benefit:** Protects against AZ-level failures

**Traffic Flow:**
```
Internet
  ↓
ALB (distributed across AZ-1a and AZ-1b)
  ├─> EC2 Instance 1 (AZ-1a)
  └─> EC2 Instance 2 (AZ-1b)
```

**Failure Scenario:**
```
AZ-1a fails:
  ↓
ALB nodes in AZ-1a become unavailable
  ↓
ALB nodes in AZ-1b continue receiving traffic
  ↓
All traffic routed to EC2 Instance 2 (AZ-1b)
  ↓
System remains available ✅
```

### 8.2 Cross-Zone Load Balancing

**Setting:** Enabled by default for ALB

**Behavior:**
- Traffic distributed evenly across all healthy targets, regardless of AZ
- Without cross-zone: Traffic distributed evenly across AZs, then to targets within each AZ
- With cross-zone: Traffic distributed evenly across all targets

**Example:**
```
Without Cross-Zone:
AZ-1a (1 instance): 50% of traffic
AZ-1b (1 instance): 50% of traffic
Result: 50/50 split ✅

With Uneven Instances (1 in AZ-1a, 3 in AZ-1b):
Without cross-zone: AZ-1a gets 50%, AZ-1b gets 50% (instance in AZ-1a overloaded)
With cross-zone: Each instance gets 25% ✅
```

**Recommendation:** Keep enabled (default for ALB)

---

## 9. Cost Considerations

### 9.1 Pricing

**ALB Costs (us-east-1):**
- **Hourly:** $0.0225/hour (~$16.20/month)
- **LCU (Load Balancer Capacity Unit):** $0.008/LCU-hour

**LCU Dimensions (billed on highest):**
- New connections per second: 25
- Active connections per minute: 3,000
- Bandwidth (processed bytes): 1 GB/hour
- Rule evaluations per second: 1,000

**Estimated Cost (Low Traffic):**
- Hourly charge: $16.20/month
- LCU charge: ~$5-10/month (low traffic)
- **Total: ~$22-26/month**

**Free Tier:**
- 750 hours/month (first 12 months)
- 15 LCU-hours/month
- **First Year: ~$0-5/month**

### 9.2 Cost Optimization

**Alternatives (Not Recommended):**
1. **No Load Balancer:** Single EC2 with public IP
   - Saves ~$20/month
   - ❌ No fault tolerance
   - ❌ Violates assignment requirement

2. **Network Load Balancer:** Slightly cheaper LCU costs
   - ❌ No Free Tier
   - ❌ Layer 4 only (less suitable for HTTP)

**Recommendation:** ALB is justified for fault tolerance and Free Tier

---

## 10. Deployment and Testing

### 10.1 Deployment Steps

```bash
# 1. Create target group
aws elbv2 create-target-group \
  --name UniEvent-TG \
  --protocol HTTP \
  --port 5000 \
  --vpc-id vpc-xxxxxxxx \
  --health-check-protocol HTTP \
  --health-check-path /health \
  --health-check-interval-seconds 30 \
  --healthy-threshold-count 2 \
  --unhealthy-threshold-count 3

# 2. Register targets
aws elbv2 register-targets \
  --target-group-arn arn:aws:... \
  --targets Id=i-instance1 Id=i-instance2

# 3. Create ALB
aws elbv2 create-load-balancer \
  --name UniEvent-ALB \
  --subnets subnet-public1 subnet-public2 \
  --security-groups sg-alb \
  --scheme internet-facing \
  --type application \
  --ip-address-type ipv4

# 4. Create listener
aws elbv2 create-listener \
  --load-balancer-arn arn:aws:... \
  --protocol HTTP \
  --port 80 \
  --default-actions Type=forward,TargetGroupArn=arn:aws:...
```

### 10.2 Testing

**Test Health Checks:**
```bash
# Check target health
aws elbv2 describe-target-health --target-group-arn arn:aws:...

# Expected output:
# {
#   "TargetHealthDescriptions": [
#     {"Target": {"Id": "i-xxx", "Port": 5000}, "HealthCheckPort": "5000", "TargetHealth": {"State": "healthy"}},
#     {"Target": {"Id": "i-yyy", "Port": 5000}, "HealthCheckPort": "5000", "TargetHealth": {"State": "healthy"}}
#   ]
# }
```

**Test Traffic Distribution:**
```bash
# Get ALB DNS name
aws elbv2 describe-load-balancers --names UniEvent-ALB --query 'LoadBalancers[0].DNSName' --output text

# Test access
curl http://UniEvent-ALB-xxx.us-east-1.elb.amazonaws.com/

# Load test (Apache Bench)
ab -n 1000 -c 10 http://UniEvent-ALB-xxx.us-east-1.elb.amazonaws.com/
```

**Test Failover:**
```bash
# Stop one instance
aws ec2 stop-instances --instance-ids i-instance1

# Wait 90 seconds for health check failures

# Verify target health
aws elbv2 describe-target-health --target-group-arn arn:aws:...
# Instance 1 should show "unhealthy"

# Test application still accessible
curl http://UniEvent-ALB-xxx.us-east-1.elb.amazonaws.com/
# Should still work (traffic to instance 2)
```

---

## Summary

The UniEvent ELB design provides:

- ✅ **High Availability:** Multi-AZ deployment with automatic failover
- ✅ **Fault Tolerance:** Continues operating with single-instance failure
- ✅ **Traffic Distribution:** Even load across healthy instances
- ✅ **Health Monitoring:** 30-second interval health checks
- ✅ **Security:** Private instances, public ALB, security groups
- ✅ **Cost-Effective:** Free Tier eligible for first year

**Key Features:**
1. Application Load Balancer (Layer 7 HTTP/HTTPS)
2. Health checks every 30 seconds on `/health` endpoint
3. 3 failures → unhealthy (90 seconds), 2 successes → healthy (60 seconds)
4. Round-robin traffic distribution
5. Cross-zone load balancing enabled
6. Free Tier: 750 hours/month + 15 LCU-hours

---

<!-- TODO: Record ALB DNS name after deployment -->
<!-- TODO: Configure CloudWatch alarms for HealthyHostCount -->
<!-- TODO: Test failover scenario before submission -->
