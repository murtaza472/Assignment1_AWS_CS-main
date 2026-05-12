# AWS Architecture Overview

## Document Purpose

This document provides the **final, deployment-ready architecture** for the UniEvent system. It is designed to be both academically rigorous (demonstrating cloud architecture principles) and practically deployable on AWS.

**Terminology Reference:**
- **IAM** = Identity and Access Management (AWS service for access control)
- **VPC** = Virtual Private Cloud (isolated network environment)
- **EC2** = Elastic Compute Cloud (virtual servers)
- **S3** = Simple Storage Service (object storage)
- **ELB** = Elastic Load Balancing (traffic distribution service)
- **ALB** = Application Load Balancer (Layer 7 load balancer, a type of ELB)
- **NAT** = Network Address Translation (allows private resources to access internet)
- **AZ** = Availability Zone (isolated data center within a region)

---

## 1. Final Architecture Summary

### 1.1 Architecture at a Glance

UniEvent uses a **three-tier web architecture** deployed across multiple Availability Zones for fault tolerance:

```
┌─────────────────────────────────────────────────────────────────────┐
│                         INTERNET                                     │
└───────────────────────────┬─────────────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────────────────┐
│                    VPC: 10.0.0.0/16                                  │
│  ┌─────────────────────────────────────────────────────────────┐   │
│  │              Internet Gateway (IGW)                          │   │
│  └───────────────────────────┬─────────────────────────────────┘   │
│                              │                                       │
│  ┌───────────────────────────▼─────────────────────────────────┐   │
│  │     APPLICATION LOAD BALANCER (Public - spans both AZs)     │   │
│  │     Receives HTTP/HTTPS traffic from users                   │   │
│  └────────────┬───────────────────────────────┬────────────────┘   │
│               │                               │                      │
│   ┌───────────▼───────────┐     ┌────────────▼──────────┐          │
│   │  PUBLIC SUBNET AZ-1a  │     │  PUBLIC SUBNET AZ-1b  │          │
│   │  10.0.1.0/24          │     │  10.0.2.0/24          │          │
│   │  ┌─────────────────┐  │     │                       │          │
│   │  │  NAT Gateway    │  │     │                       │          │
│   │  └────────┬────────┘  │     │                       │          │
│   └───────────┼───────────┘     └───────────────────────┘          │
│               │                                                      │
│   ┌───────────▼───────────┐     ┌───────────────────────┐          │
│   │ PRIVATE SUBNET AZ-1a  │     │ PRIVATE SUBNET AZ-1b  │          │
│   │ 10.0.10.0/24          │     │ 10.0.20.0/24          │          │
│   │ ┌───────────────────┐ │     │ ┌───────────────────┐ │          │
│   │ │ EC2 Instance 1    │ │     │ │ EC2 Instance 2    │ │          │
│   │ │ (Flask App)       │ │     │ │ (Flask App)       │ │          │
│   │ │ IAM Role attached │ │     │ │ IAM Role attached │ │          │
│   │ └───────────────────┘ │     │ └───────────────────┘ │          │
│   └───────────────────────┘     └───────────────────────┘          │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
                            │
                            ▼
        ┌───────────────────────────────────────────┐
        │           AWS SERVICES                     │
        │  ┌─────────────┐  ┌─────────────────────┐ │
        │  │ S3 Bucket   │  │ SSM Parameter Store │ │
        │  │ (Images)    │  │ (API Keys)          │ │
        │  └─────────────┘  └─────────────────────┘ │
        └───────────────────────────────────────────┘
                            │
                            ▼
        ┌───────────────────────────────────────────┐
        │        EXTERNAL EVENT API                  │
        │   (Accessed via NAT Gateway)               │
        └───────────────────────────────────────────┘
```

### 1.2 Core Design Principles

| Principle | Implementation |
|-----------|----------------|
| **Security** | EC2 instances in private subnets with no public IPs |
| **Fault Tolerance** | Multiple instances across 2 Availability Zones |
| **Scalability** | Stateless application design, load-balanced |
| **Least Privilege** | IAM roles with minimal required permissions |
| **Defense in Depth** | Multiple security layers (VPC, Security Groups, IAM) |

### 1.3 Required AWS Services

This architecture uses exactly the five services required by the assignment:

| Service | Role in Architecture | Why Required |
|---------|---------------------|--------------|
| **IAM** | Controls who/what can access AWS resources | Secure, credential-free access from EC2 to S3 |
| **VPC** | Provides isolated network environment | Network security, public/private separation |
| **EC2** | Hosts the Flask web application | Compute platform for application |
| **S3** | Stores event images and data snapshots | Durable, secure object storage |
| **ELB** | Distributes traffic across EC2 instances | High availability, health checks |

---

## 2. Traffic Flow Explanations

### 2.1 How Users Access the Application

**Question:** How do users reach the application if EC2 instances are in private subnets?

**Answer:** Through the Application Load Balancer (ALB) in public subnets.

```
User Request Flow:
1. User types ALB DNS name in browser
2. Request travels over internet to AWS
3. Internet Gateway routes request into VPC
4. ALB (in public subnet) receives the request
5. ALB forwards request to healthy EC2 instance (in private subnet)
6. EC2 processes request and returns response
7. Response travels back through ALB to user
```

**Key Point:** The ALB has a public IP address and sits in public subnets. EC2 instances have only private IP addresses and cannot be reached directly from the internet.

### 2.2 How EC2 Instances Fetch External API Data

**Question:** How do EC2 instances in private subnets call external event APIs?

**Answer:** Through the NAT Gateway in the public subnet.

```
Outbound API Call Flow:
1. EC2 instance initiates HTTPS request to external API
2. Request goes to NAT Gateway (via private route table)
3. NAT Gateway translates private IP to its public IP
4. Request travels through Internet Gateway to internet
5. External API receives request and responds
6. Response returns via same path
7. NAT Gateway delivers response to EC2 instance
```

**Key Point:** NAT Gateway allows **outbound-only** internet access. External systems cannot initiate connections to EC2 instances through NAT.

### 2.3 How EC2 Instances Access S3

**Question:** How do EC2 instances store/retrieve images from S3?

**Answer:** Via IAM role credentials and AWS SDK (boto3).

```
S3 Access Flow:
1. EC2 instance needs to upload/download image
2. boto3 SDK automatically retrieves credentials from IAM role
3. Request sent to S3 API endpoint (via NAT Gateway or VPC Endpoint)
4. S3 verifies IAM permissions
5. Operation succeeds if IAM policy allows it
```

**Key Point:** No access keys are stored on the EC2 instance. IAM role provides temporary, auto-rotating credentials.

---

## 3. Deployment Variants

### 3.1 Minimal Deployment (Demo/Testing)

For demonstrating the architecture works with minimal AWS cost:

| Component | Configuration | Estimated Cost |
|-----------|---------------|----------------|
| VPC | 1 VPC with 4 subnets | Free |
| Internet Gateway | 1 IGW | Free |
| NAT Gateway | 1 in single AZ | ~$32/month |
| EC2 | 2 × t2.micro | Free Tier eligible |
| ALB | 1 ALB | ~$16/month |
| S3 | 1 bucket, minimal storage | < $1/month |
| **Total** | | **~$48/month** (or ~$16 with Free Tier) |

**Limitations of Minimal Deployment:**
- NAT Gateway in single AZ (if AZ fails, outbound internet lost)
- No HTTPS (requires domain and certificate)
- No auto-scaling (manual instance management)

### 3.2 Full Assignment Architecture (Production-Grade)

What you should describe and justify in your assignment:

| Component | Configuration | Purpose |
|-----------|---------------|---------|
| VPC | 1 VPC (10.0.0.0/16) | Network isolation |
| Subnets | 2 public + 2 private (multi-AZ) | Fault tolerance |
| Internet Gateway | 1 IGW | Inbound internet access |
| NAT Gateway | 1 (or 2 for HA) | Outbound internet for private subnets |
| EC2 | 2+ instances across AZs | Application hosting |
| ALB | 1 ALB spanning 2 AZs | Load distribution, health checks |
| S3 | 1 bucket (private) | Image storage |
| IAM | 1 role + 1 policy | Secure access control |

### 3.3 Optional Enhancements (Mention but Not Required)

These are NOT required for the assignment but show advanced understanding:

| Enhancement | Benefit | Why Optional |
|-------------|---------|--------------|
| Auto Scaling Group | Automatic instance replacement | Adds complexity |
| CloudFront CDN | Faster image delivery globally | Not required |
| Route 53 DNS | Custom domain name | Not required |
| ACM Certificate | HTTPS encryption | Requires domain |
| VPC Endpoints | Private S3 access, no NAT cost | Optimization |
| Multi-NAT | NAT Gateway per AZ | Higher availability |

---

## 4. Fault Tolerance Design

### 4.1 Single Instance Failure

**Scenario:** One EC2 instance crashes or becomes unresponsive.

**System Response:**
1. ALB health check fails after 3 attempts (90 seconds)
2. ALB marks instance as "unhealthy"
3. ALB stops routing traffic to failed instance
4. All traffic goes to remaining healthy instance(s)
5. Application continues serving users without interruption

**Why This Works:**
- Application is stateless (no session data on individual instances)
- Event data cached in-memory is rebuilt from S3 on other instance
- ALB automatically detects and routes around failures

### 4.2 Availability Zone Failure

**Scenario:** Entire AZ becomes unavailable (rare but possible).

**System Response:**
1. All resources in affected AZ become unreachable
2. ALB detects EC2 instance(s) in that AZ as unhealthy
3. ALB routes all traffic to instance(s) in healthy AZ
4. Application continues operating

**Note:** With only 1 NAT Gateway (single AZ), outbound internet would be affected. For true AZ resilience, deploy NAT Gateway in each AZ.

---

## 5. Security Architecture Summary

| Layer | Security Control | Threat Mitigated |
|-------|------------------|------------------|
| **Network** | Private subnets for EC2 | Direct internet attacks |
| **Network** | Security groups (firewall) | Unauthorized port access |
| **Network** | NAT Gateway (outbound only) | Inbound attack via API path |
| **Identity** | IAM roles (no credentials) | Credential theft/leakage |
| **Identity** | Least privilege policies | Excessive access |
| **Data** | S3 encryption (AES-256) | Data at rest exposure |
| **Data** | HTTPS enforcement on S3 | Data in transit interception |
| **Data** | Pre-signed URLs (time-limited) | Unauthorized S3 access |
| **Secrets** | SSM Parameter Store (encrypted) | API key exposure |

---

## 6. Cost Optimization Notes

**For Students/Demo:**
- Use t2.micro instances (Free Tier: 750 hours/month)
- Deploy NAT Gateway only when testing API calls
- Use ALB Free Tier (750 hours/month for first year)
- Keep S3 storage minimal (< 5GB for Free Tier)

**Cost-Saving Tips:**
- Stop EC2 instances when not demonstrating
- Consider NAT Instance instead of NAT Gateway (~$8 vs ~$32/month)
- Delete NAT Gateway when not needed (charges hourly)

---

## 7. Quick Reference: Component Locations

| Component | Subnet Type | Has Public IP? | Why? |
|-----------|-------------|----------------|------|
| Internet Gateway | N/A (VPC level) | N/A | Entry point for internet traffic |
| ALB | Public | Yes | Users must reach it from internet |
| NAT Gateway | Public | Yes | Needs internet access for outbound |
| EC2 Instance 1 | Private | No | Protected from direct internet access |
| EC2 Instance 2 | Private | No | Protected from direct internet access |
| S3 Bucket | N/A (Regional) | N/A | AWS-managed, accessed via API |

### 2.4 Internet Connectivity

**Inbound (Internet to Application):**
```
Internet -> Internet Gateway -> ALB (public subnet) -> EC2 (private subnet)
```

**Outbound (Application to Internet):**
```
EC2 (private subnet) -> NAT Gateway (public subnet) -> Internet Gateway -> Internet
```

**Rationale:**
- EC2 instances never directly exposed to internet
- NAT Gateway provides secure outbound access for API calls
- ALB acts as single, controlled entry point

---

## 3. Compute Layer

### 3.1 EC2 Instance Configuration

**Instance Type:** t2.micro
- 1 vCPU
- 1 GB RAM
- Free Tier eligible (750 hours/month)
- Sufficient for Flask application

**Operating System:** Amazon Linux 2
- AWS-optimized
- Yum package manager
- Long-term support
- Pre-installed AWS CLI

**Instance Count:** 2 (minimum)
- Distributed across 2 AZs
- Supports fault tolerance requirement
- Can scale horizontally as needed

### 3.2 Application Deployment

**Deployment Method:**
- User Data script for initial setup
- Git clone or S3 deployment bundle
- Systemd service for process management

**Application Stack:**
- Python 3.8+
- Flask web framework
- Gunicorn WSGI server (production)
- boto3 for AWS SDK

**Port Configuration:**
- Application listens on port 5000
- Accessed by ALB only (not exposed to internet)

### 3.3 Auto-Recovery (Future Enhancement)

**Current:** Manual instance launch  
**Future:** Auto Scaling Group with:
- Desired capacity: 2
- Min capacity: 2
- Max capacity: 4
- Scale-out on CPU > 70%
- Scale-in on CPU < 30%

---

## 4. Load Balancing Layer

### 4.1 Application Load Balancer (ALB)

**Type:** Application Load Balancer (Layer 7)  
**Scheme:** Internet-facing  
**Subnets:** Public subnets in 2 AZs

**Configuration:**
- Protocol: HTTP (HTTPS with ACM certificate for production)
- Port: 80 (443 for HTTPS)
- Idle Timeout: 60 seconds
- Deletion Protection: Disabled (educational project)

### 4.2 Target Group

**Protocol:** HTTP  
**Port:** 5000  
**Target Type:** Instance

**Health Check Configuration:**
- Protocol: HTTP
- Path: `/health`
- Port: 5000
- Interval: 30 seconds
- Timeout: 5 seconds
- Healthy Threshold: 2 consecutive successes
- Unhealthy Threshold: 3 consecutive failures
- Success Codes: 200

**Routing Algorithm:** Round Robin (default)

### 4.3 Fault Tolerance Mechanism

1. ALB continuously monitors instance health
2. If instance fails health check, marked "unhealthy"
3. ALB stops routing traffic to unhealthy instance
4. Traffic distributed to remaining healthy instances
5. Application continues serving requests (no downtime)

**Example Scenario:**
```
Normal State:
ALB -> [EC2-1 (healthy), EC2-2 (healthy)] -> 50/50 traffic split

Instance 1 Fails:
ALB -> [EC2-1 (unhealthy), EC2-2 (healthy)] -> 100% to EC2-2

Instance 1 Recovers:
ALB -> [EC2-1 (healthy), EC2-2 (healthy)] -> 50/50 traffic split
```

---

## 5. Storage Layer

### 5.1 Amazon S3

**Bucket Name:** unievent-images-{unique-suffix}  
**Region:** Same as VPC (reduce latency)  
**Storage Class:** S3 Standard

**Use Cases:**
1. Event poster images (downloaded from API)
2. Optional: Event metadata JSON files
3. Optional: Application logs backup

### 5.2 S3 Access Pattern

**Write Pattern:**
- EC2 instances upload images after fetching from API
- Low frequency (hourly batch upload)
- Object naming: `events/{event-id}.jpg`

**Read Pattern:**
- On-demand when users view events
- Pre-signed URLs generated by application
- TTL: 1 hour (3600 seconds)

### 5.3 S3 Security Configuration

**Public Access:** Blocked (all settings enabled)  
**Encryption:** Server-Side Encryption (SSE-S3, AES-256)  
**Versioning:** Enabled (optional, for data protection)  
**Access Control:** IAM-based (no bucket policies for public access)

**Bucket Policy (Enforce TLS):**
```json
{
  "Version": "2012-10-17",
  "Statement": [{
    "Effect": "Deny",
    "Principal": "*",
    "Action": "s3:*",
    "Resource": ["arn:aws:s3:::bucket-name", "arn:aws:s3:::bucket-name/*"],
    "Condition": {
      "Bool": {"aws:SecureTransport": "false"}
    }
  }]
}
```

### 5.4 Alternative: VPC Endpoint for S3 (Optional Enhancement)

**Benefit:** Traffic between EC2 and S3 stays within AWS network  
**Cost:** No data transfer charges for S3 access  
**Setup:** Create VPC endpoint of type "Gateway" for S3

---

## 6. Security Layer

### 6.1 IAM Architecture

**EC2 Instance Role:** UniEvent-EC2-Role  
**Instance Profile:** UniEvent-EC2-Profile

**Attached Policies:**
1. Custom policy: UniEvent-EC2-Policy (least privilege)
2. Managed policy: AmazonSSMManagedInstanceCore (optional, for Session Manager)

**Permissions Granted:**
- S3: GetObject, PutObject, ListBucket (specific bucket only)
- SSM: GetParameter (specific path only)
- KMS: Decrypt (for SSM SecureString)

**Trust Policy:**
```json
{
  "Version": "2012-10-17",
  "Statement": [{
    "Effect": "Allow",
    "Principal": {"Service": "ec2.amazonaws.com"},
    "Action": "sts:AssumeRole"
  }]
}
```

### 6.2 Security Group Design

**ALB Security Group (UniEvent-ALB-SG):**
| Direction | Protocol | Port | Source | Purpose |
|-----------|----------|------|--------|---------|
| Inbound | TCP | 80 | 0.0.0.0/0 | HTTP from internet |
| Inbound | TCP | 443 | 0.0.0.0/0 | HTTPS from internet (optional) |
| Outbound | TCP | 5000 | App-SG | Forward to app instances |

**EC2 Application Security Group (UniEvent-App-SG):**
| Direction | Protocol | Port | Source | Purpose |
|-----------|----------|------|--------|---------|
| Inbound | TCP | 5000 | ALB-SG | Traffic from ALB only |
| Outbound | TCP | 443 | 0.0.0.0/0 | HTTPS for API calls, S3 |

**Key Principles:**
- Stateful (return traffic automatically allowed)
- Deny-by-default (only explicit rules allowed)
- Source-based restrictions (ALB SG, not CIDR)

### 6.3 Network ACLs (Optional Additional Layer)

**Default NACL:** Allow all traffic  
**Custom NACL (if implemented):**
- Stateless (must allow both inbound and outbound)
- Numbered rules (evaluated in order)
- Backup layer to security groups

---

## 7. Configuration Management

### 7.1 Systems Manager Parameter Store

**Parameters Stored:**

| Parameter Name | Type | Value | Purpose |
|----------------|------|-------|---------|
| /unievent/api-key | SecureString | [API Key] | External API authentication |
| /unievent/api-endpoint | String | https://api... | API base URL |
| /unievent/s3-bucket | String | unievent-images-xxx | S3 bucket name |
| /unievent/fetch-interval | String | 3600 | Seconds between API calls |

**Security:**
- SecureString encrypted with AWS-managed KMS key
- Access controlled via IAM (EC2 instance role)
- No secrets in application code or environment variables

**Access Pattern:**
```python
import boto3
ssm = boto3.client('ssm', region_name='us-east-1')
response = ssm.get_parameter(Name='/unievent/api-key', WithDecryption=True)
api_key = response['Parameter']['Value']
```

---

## 8. Data Flow Diagrams

### 8.1 User Request Flow

```
1. User enters ALB DNS name in browser
   ↓
2. DNS resolves to ALB public IP
   ↓
3. ALB receives HTTP request
   ↓
4. ALB checks target health
   ↓
5. ALB forwards request to healthy EC2 instance (private subnet)
   ↓
6. Flask app processes request
   ↓
7. App retrieves event data (cached or from S3)
   ↓
8. App generates S3 pre-signed URLs for images
   ↓
9. App renders HTML template with event data
   ↓
10. Response sent back through ALB to user
    ↓
11. Browser fetches images from S3 using pre-signed URLs
```

### 8.2 Event Fetching Flow

```
1. Scheduled task triggers (cron/scheduler on EC2)
   ↓
2. App retrieves API key from SSM Parameter Store
   ↓
3. HTTP request to external API (via NAT Gateway)
   ↓
4. API response received (JSON)
   ↓
5. Data normalized and processed
   ↓
6. For each event with image:
   a. Download image from URL
   b. Upload to S3 bucket
   c. Store event metadata
   ↓
7. Update in-memory cache (optional)
   ↓
8. Log completion to CloudWatch (optional)
```

---

## 9. Failure Scenarios and Mitigation

### 9.1 EC2 Instance Failure

**Scenario:** Instance becomes unresponsive (hardware failure, OS crash, app crash)

**Detection:**
- ALB health check fails after 3 consecutive attempts (90 seconds)
- Instance marked "unhealthy"

**Mitigation:**
- ALB immediately stops routing traffic to failed instance
- All traffic routed to remaining healthy instance(s)
- No user-visible downtime

**Recovery:**
- Manually restart instance, or
- Auto Scaling Group automatically launches replacement (if configured)

### 9.2 Availability Zone Failure

**Scenario:** Entire AZ becomes unavailable

**Detection:**
- Instances in affected AZ fail health checks
- ALB detects AZ unreachability

**Mitigation:**
- ALB routes all traffic to instances in healthy AZ
- Application continues operating

**Note:** Requires instances deployed in multiple AZs (part of design)

### 9.3 External API Failure

**Scenario:** Event API becomes unavailable or rate-limited

**Detection:**
- HTTP errors (500, 503, 429) from API
- Timeouts on requests

**Mitigation:**
- Application catches exceptions
- Serves cached/previously fetched events
- Graceful degradation (show last known data)
- Retry with exponential backoff

### 9.4 S3 Service Disruption

**Scenario:** S3 temporarily unavailable (rare, but possible)

**Detection:**
- S3 API errors (503, timeouts)

**Mitigation:**
- Application handles S3 errors gracefully
- Serve pages without images (or use placeholder)
- Retry uploads on next fetch cycle

**Note:** S3 provides 99.99% availability SLA

---

## 10. Scalability Considerations

### 10.1 Current Scalability

**Vertical Scaling:**
- Upgrade instance type (t2.micro -> t2.small -> t2.medium)
- Increases per-instance capacity

**Horizontal Scaling:**
- Add more EC2 instances to target group
- ALB distributes load automatically
- Stateless design supports unlimited instances

### 10.2 Scaling Limitations

**Current Bottlenecks:**
1. Manual instance provisioning (requires Auto Scaling Group)
2. Single NAT Gateway (can become bottleneck)
3. No caching layer (every request hits application)

### 10.3 Future Scalability Enhancements

1. **Auto Scaling Group:** Automatic instance scaling based on metrics
2. **ElastiCache (Redis):** Cache API responses, reduce S3 calls
3. **CloudFront CDN:** Cache images at edge locations globally
4. **Multi-NAT Gateway:** NAT Gateway per AZ for higher throughput
5. **Database (DynamoDB/RDS):** Persistent, queryable event storage
6. **Lambda + API Gateway:** Serverless alternative for event fetching

---

## 11. Cost Estimation

### 11.1 Monthly Cost Breakdown (Free Tier)

| Service | Usage | Free Tier | Cost |
|---------|-------|-----------|------|
| EC2 (t2.micro) | 2 instances x 730 hrs | 750 hrs/month | ~$8.50 (1 instance over limit) |
| ALB | 730 hours | None | ~$16.20 |
| NAT Gateway | 730 hours + data | None | ~$32.85 + data transfer |
| S3 | 5 GB storage, 1000 requests | 5 GB, 2000 PUT, 20000 GET | $0 (within free tier) |
| Data Transfer | 10 GB out | 1 GB/month | ~$0.81 |
| **Total** | | | **~$58/month** |

**Note:** First year with Free Tier: ~$30/month  
**Note:** Costs are estimates; actual may vary by region and usage

### 11.2 Cost Optimization

**Recommendations:**
1. Stop instances when not in use (development only)
2. Use S3 lifecycle policies to archive old images
3. Reduce NAT Gateway usage with VPC endpoints (S3, SSM)
4. Right-size instances (t2.nano may suffice for light load)
5. Use Spot Instances for non-critical environments (dev/test)

---

## 12. Compliance and Best Practices

### 12.1 AWS Well-Architected Framework

**Security Pillar:**
- ✅ IAM roles (no access keys)
- ✅ Private subnets for compute
- ✅ Encryption at rest and in transit
- ✅ Least privilege access

**Reliability Pillar:**
- ✅ Multi-AZ deployment
- ✅ Health checks and automatic failover
- ✅ Fault isolation (AZ-level)

**Performance Efficiency Pillar:**
- ✅ Right-sized instances for workload
- ⚠️ Consider caching layer (future enhancement)

**Cost Optimization Pillar:**
- ✅ Free Tier utilization
- ⚠️ NAT Gateway cost (consider VPC endpoints)

**Operational Excellence Pillar:**
- ✅ Documentation and architecture diagrams
- ⚠️ Infrastructure as Code (future: CloudFormation/Terraform)

### 12.2 CIS AWS Foundations Benchmark

**Relevant Controls:**
- 2.1.5: S3 bucket public access blocked ✅
- 2.2.1: EBS encryption enabled (optional) ⚠️
- 2.3.1: VPC Flow Logs enabled (optional) ⚠️
- 4.1: No root account access keys ✅
- 4.3: Credentials unused for 90 days disabled ✅

---

## 13. Monitoring and Observability (Future Enhancement)

### 13.1 Recommended Metrics

**EC2 Metrics:**
- CPUUtilization
- NetworkIn/Out
- StatusCheckFailed

**ALB Metrics:**
- TargetResponseTime
- HealthyHostCount
- UnHealthyHostCount
- RequestCount
- HTTPCode_Target_4XX_Count

**S3 Metrics:**
- NumberOfObjects
- BucketSizeBytes
- AllRequests

### 13.2 Logging

**VPC Flow Logs:** Network traffic analysis  
**ALB Access Logs:** Request-level details  
**Application Logs:** CloudWatch Logs agent  
**CloudTrail:** API activity audit trail

---

## Summary

The UniEvent architecture provides:
- ✅ **Scalability:** Horizontal scaling via ALB and multiple instances
- ✅ **Security:** Defense-in-depth with IAM, VPC, and encryption
- ✅ **Reliability:** Multi-AZ deployment with automatic failover
- ✅ **Cost-Effectiveness:** Free Tier utilization where possible
- ✅ **Simplicity:** Clear, understandable design suitable for learning

**Next Steps:**
1. Review architecture with course materials
2. Validate against assignment requirements
3. Proceed with infrastructure deployment
4. Develop and deploy application
5. Test fault tolerance scenarios
6. Document results in final report

---

<!-- TODO: Create visual architecture diagram -->
<!-- TODO: Review and update after deployment -->
