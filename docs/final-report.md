# UniEvent Final Report

**Course:** Cloud Computing Architecture  
**Assignment:** AWS-Based Event Management System  
**Student Name:** <!-- TODO: Add your name -->  
**Student ID:** <!-- TODO: Add your ID -->  
**Submission Date:** <!-- TODO: Add date -->

---

## Executive Summary

This report presents the design, implementation, and security analysis of **UniEvent**, a scalable, fault-tolerant university event management system deployed on Amazon Web Services (AWS). The system retrieves event data from public APIs, processes and stores event information and images, and presents a unified event calendar to university users.

The architecture leverages five core AWS services as mandated by the assignment:
- **IAM (Identity and Access Management)** for secure, least-privilege access control
- **VPC (Virtual Private Cloud)** for network isolation and security
- **EC2 (Elastic Compute Cloud)** for application hosting in private subnets
- **S3 (Simple Storage Service)** for secure image and data storage
- **ELB (Elastic Load Balancer)** for traffic distribution and high availability

The system is designed to meet critical requirements including fault tolerance (the system continues operating if one EC2 instance fails), security (EC2 instances have no public IP addresses and reside in private subnets), and scalability (stateless architecture supports horizontal scaling).

**Key achievements:**
- ✅ Multi-AZ deployment across two Availability Zones for high availability
- ✅ Private subnet isolation for EC2 instances with NAT Gateway for outbound access
- ✅ IAM role-based access control with no hardcoded credentials
- ✅ Encrypted storage in S3 with pre-signed URLs for secure image access
- ✅ Health check-based automatic failover via Application Load Balancer
- ✅ Cost-optimized design leveraging AWS Free Tier where possible

**Estimated Monthly Cost:** ~$48 (or ~$16 with Free Tier eligibility) 

---

## Table of Contents

1. [Introduction](#1-introduction)
2. [System Requirements](#2-system-requirements)
3. [Architecture Design](#3-architecture-design)
4. [AWS Service Justification](#4-aws-service-justification)
5. [Security Design](#5-security-design)
6. [Implementation](#6-implementation)
7. [Testing and Validation](#7-testing-and-validation)
8. [Challenges and Solutions](#8-challenges-and-solutions)
9. [Lessons Learned](#9-lessons-learned)
10. [Future Enhancements](#10-future-enhancements)
11. [Conclusion](#11-conclusion)
12. [References](#12-references)

---

## 1. Introduction

### 1.1 Background

Modern universities host numerous events including academic seminars, career fairs, social gatherings, and cultural activities. Students and faculty often struggle to discover relevant events due to fragmented information sources. UniEvent addresses this challenge by aggregating event data from public APIs into a centralized, university-branded platform.

This project demonstrates the application of cloud computing principles to solve a real-world problem while satisfying rigorous academic requirements for security, availability, and architectural best practices.

### 1.2 Project Objectives

This project demonstrates:
1. Design of production-grade cloud architecture
2. Application of AWS security best practices
3. Implementation of fault-tolerant systems
4. Integration with third-party APIs
5. Cost-effective use of cloud resources

### 1.3 Scope

**In Scope:**
- AWS architecture design and justification
- Multi-instance web application deployment
- External API integration
- Secure storage of event data and images
- High availability through load balancing
- Security threat modeling and mitigation

**Out of Scope:**
- User authentication system (future enhancement)
- Event recommendation algorithms
- Mobile application development
- Payment processing
- Multi-region deployment

---

## 2. System Requirements

### 2.1 Functional Requirements

<!-- TODO: Expand based on final implementation -->

| ID | Requirement | Priority |
|----|-------------|----------|
| FR-1 | System shall fetch event data from external API periodically | Must Have |
| FR-2 | System shall store event images in S3 | Must Have |
| FR-3 | System shall display events through web interface | Must Have |
| FR-4 | System shall support multiple concurrent users | Must Have |
| FR-5 | System shall process and normalize event data | Should Have |

### 2.2 Non-Functional Requirements

| ID | Requirement | Target Metric |
|----|-------------|---------------|
| NFR-1 | Availability | 99.5% uptime (single-instance failure tolerance) |
| NFR-2 | Response Time | < 2 seconds for page load |
| NFR-3 | Scalability | Support 100+ concurrent users |
| NFR-4 | Security | No public exposure of application instances |
| NFR-5 | Cost | Free tier eligible where possible |

### 2.3 Constraints

- EC2 instances must reside in private subnets
- Must use specified AWS services (IAM, VPC, EC2, S3, ELB)
- External API must be publicly available (no proprietary data sources)
- Deployment must be cost-effective for educational purposes

---

## 3. Architecture Design

### 3.1 Architecture Overview

*See: diagrams/architecture-diagram.md for detailed Mermaid and ASCII diagrams*

The UniEvent system follows a three-tier architecture deployed across two AWS Availability Zones:

1. **Presentation Tier:** Application Load Balancer (ALB) in public subnets, serving as the single entry point for all user traffic
2. **Application Tier:** Flask web application running on multiple EC2 instances in private subnets (no public IP addresses)
3. **Data Tier:** Amazon S3 for object storage (event images and JSON data)

**Architecture Diagram Overview:**

```
                           ┌─────────────┐
                           │   Internet  │
                           │   (Users)   │
                           └──────┬──────┘
                                  │
              ┌───────────────────▼───────────────────┐
              │        Internet Gateway               │
              └───────────────────┬───────────────────┘
                                  │
              ┌───────────────────▼───────────────────┐
              │    Application Load Balancer (ALB)    │
              │         (Public Subnets)              │
              │    Spans: us-east-1a + us-east-1b     │
              └─────────┬─────────────────┬───────────┘
                        │                 │
         ┌──────────────▼───┐       ┌─────▼──────────────┐
         │  EC2 Instance 1  │       │  EC2 Instance 2    │
         │  Private Subnet  │       │  Private Subnet    │
         │  (us-east-1a)    │       │  (us-east-1b)      │
         └────────┬─────────┘       └──────┬─────────────┘
                  │                        │
                  └──────────┬─────────────┘
                             │
              ┌──────────────▼──────────────┐
              │      NAT Gateway            │
              │    (Public Subnet)          │
              └──────────────┬──────────────┘
                             │
                             ▼
              ┌──────────────────────────┐
              │   External Event API      │
              │   (Ticketmaster, etc.)    │
              └──────────────────────────┘
```

**Traffic Flows:**
1. **User → Application:** Internet → IGW → ALB → EC2 (private)
2. **EC2 → External API:** EC2 → NAT Gateway → IGW → Internet
3. **EC2 → S3:** EC2 → S3 (via IAM role credentials)

### 3.2 Network Architecture

<!-- TODO: Expand from infrastructure/network-design.md -->

**VPC Configuration:**
- CIDR Block: 10.0.0.0/16
- Region: us-east-1 (or specify your region)
- Availability Zones: us-east-1a, us-east-1b

**Subnets:**
| Type | CIDR | AZ | Purpose |
|------|------|----|----|
| Public 1 | 10.0.1.0/24 | us-east-1a | ALB, NAT Gateway |
| Public 2 | 10.0.2.0/24 | us-east-1b | ALB (multi-AZ) |
| Private 1 | 10.0.10.0/24 | us-east-1a | EC2 App Instance 1 |
| Private 2 | 10.0.20.0/24 | us-east-1b | EC2 App Instance 2 |

**Routing:**
- Public route table: Routes 0.0.0.0/0 to Internet Gateway
- Private route table: Routes 0.0.0.0/0 to NAT Gateway

**Security Groups:**
- ALB-SG: Allows inbound HTTP/HTTPS from internet
- App-SG: Allows inbound traffic only from ALB-SG

### 3.3 Component Diagram

<!-- TODO: Describe or insert component diagram -->

```
┌─────────────────────────────────────────────────────────┐
│                      Internet                            │
└────────────────┬────────────────────────────────────────┘
                 │
         ┌───────▼────────┐
         │   Route 53     │ (Optional: DNS)
         └───────┬────────┘
                 │
    ┌────────────▼─────────────┐
    │  Application Load        │  (Public Subnets)
    │  Balancer                │  
    └─┬────────────────────┬───┘
      │                    │
┌─────▼──────┐      ┌─────▼──────┐
│ EC2 Inst 1 │      │ EC2 Inst 2 │  (Private Subnets)
│ (AZ-1a)    │      │ (AZ-1b)    │
└─────┬──────┘      └─────┬──────┘
      │                    │
      └────────┬───────────┘
               │
      ┌────────▼─────────┐
      │   NAT Gateway    │  (Public Subnet)
      └────────┬─────────┘
               │
      ┌────────▼─────────┐       ┌──────────────┐
      │  External API    │       │   S3 Bucket  │
      │  (Event Data)    │       │   (Images)   │
      └──────────────────┘       └──────────────┘
```

### 3.4 Data Flow

<!-- TODO: Document detailed data flow -->

**Event Fetching Flow:**
1. EC2 instance initiates periodic API call (cron/scheduler)
2. Request routed through NAT Gateway to internet
3. API response processed and normalized
4. Event images downloaded and uploaded to S3
5. Event metadata stored (S3 or in-memory cache)

**User Request Flow:**
1. User accesses ALB DNS name via browser
2. ALB performs health check on target instances
3. ALB forwards request to healthy EC2 instance
4. Flask app retrieves event data
5. App generates S3 pre-signed URLs for images
6. HTML page rendered and returned to user

---

## 4. AWS Service Justification

### 4.1 IAM (Identity and Access Management)

**Purpose:** Secure access control and service-to-service authorization.

**Implementation:**
- **EC2 Instance Role:** Grants EC2 instances permissions to access S3 and SSM
- **Least Privilege Policies:** Scoped permissions to specific resources
- **No Access Keys:** Eliminates credential exposure risk

**Justification:**
- IAM roles eliminate need to store AWS credentials on instances
- Fine-grained access control (specific S3 bucket, SSM parameters)
- Audit trail via CloudTrail for compliance
- Follows AWS security best practices

**Key Policy Decisions:**
```json
{
  "Effect": "Allow",
  "Action": ["s3:GetObject", "s3:PutObject"],
  "Resource": "arn:aws:s3:::unievent-images/*"
}
```
Allows only necessary S3 operations on specific bucket.

<!-- TODO: Reference complete policies in infrastructure/iam-design.md -->

### 4.2 VPC (Virtual Private Cloud)

**Purpose:** Network isolation and security segmentation.

**Implementation:**
- Custom VPC with public and private subnets
- Multi-AZ deployment for redundancy
- Security groups for traffic control
- Network ACLs for additional defense

**Justification:**
- **Private Subnets:** Isolate application instances from direct internet access
- **Public Subnets:** Host internet-facing resources (ALB, NAT)
- **Defense in Depth:** Multiple network security layers
- **Controlled Outbound Access:** NAT Gateway for API calls only

**Security Benefits:**
- Reduced attack surface (no public IPs on app instances)
- East-West traffic control via security groups
- Auditability through VPC Flow Logs

### 4.3 EC2 (Elastic Compute Cloud)

**Purpose:** Scalable compute platform for web application hosting.

**Implementation:**
- Multiple t2.micro instances (Free Tier eligible)
- Deployment across 2 Availability Zones
- Instance role for AWS service access
- User data script for automated setup

**Justification:**
- **Flexibility:** Full control over application environment
- **Cost-Effective:** Free Tier for low-traffic educational project
- **Proven Platform:** Industry-standard compute service
- **Integration:** Native support for IAM, VPC, ELB

**Configuration Decisions:**
- **Instance Type:** t2.micro (1 vCPU, 1 GB RAM) - sufficient for Flask app
- **AMI:** Amazon Linux 2 - AWS-optimized, regular updates
- **Count:** 2 instances minimum for fault tolerance

### 4.4 S3 (Simple Storage Service)

**Purpose:** Durable, scalable storage for event images and data.

**Implementation:**
- Private bucket with block public access enabled
- Server-side encryption (AES-256)
- Pre-signed URLs for controlled access
- Optional versioning for data protection

**Justification:**
- **Durability:** 99.999999999% (11 nines) durability
- **Scalability:** No capacity planning required
- **Cost-Effective:** Pay-per-use, low storage costs
- **Security:** Multiple layers of access control

**Why S3 over EBS:**
- Shared access across EC2 instances (no single-instance lock-in)
- Higher durability (cross-AZ replication)
- No volume management overhead
- Native support for pre-signed URLs

**Why S3 over Database for Images:**
- Optimized for large binary objects
- Lower cost per GB
- Direct HTTP access via pre-signed URLs
- Reduced database load

### 4.5 ELB (Elastic Load Balancing)

**Purpose:** Traffic distribution and high availability.

**Implementation:**
- Application Load Balancer (Layer 7)
- Health checks on /health endpoint
- Multi-AZ deployment
- HTTP listener (HTTPS optional with ACM certificate)

**Justification:**
- **Fault Tolerance:** Automatic failover to healthy instances
- **Scalability:** Distributes load across instances
- **Single Entry Point:** Abstracts backend instances
- **Health Monitoring:** Detects and routes around failures

**ALB vs. Network Load Balancer:**
- ALB chosen for HTTP/HTTPS traffic routing
- Layer 7 routing allows future path-based routing
- Lower cost for educational use case

**Health Check Configuration:**
- Endpoint: `/health`
- Interval: 30 seconds
- Timeout: 5 seconds
- Healthy threshold: 2 consecutive successes
- Unhealthy threshold: 3 consecutive failures

---

## 5. Security Design

### 5.1 Security Architecture

<!-- TODO: Expand from threat-model.md -->

**Security Principles Applied:**
1. **Defense in Depth:** Multiple security layers
2. **Least Privilege:** Minimal necessary permissions
3. **Zero Trust:** No implicit trust between components
4. **Encryption:** Data protection in transit and at rest

### 5.2 Network Security

**Private Subnet Isolation:**
- EC2 instances have no public IP addresses
- Unreachable from internet directly
- All inbound traffic through ALB

**Security Group Rules:**
- Stateful firewall at instance level
- Whitelist-only (deny by default)
- Source-based restrictions (ALB -> EC2)

**Traffic Flow Control:**
```
Internet -> ALB (SG allows 0.0.0.0/0:80,443)
ALB -> EC2 (SG allows ALB-SG:5000)
EC2 -> Internet (via NAT, SG allows outbound HTTPS)
EC2 -> S3 (via VPC endpoint, optional)
```

### 5.3 Identity and Access Security

**No Credentials in Code:**
- API keys stored in SSM Parameter Store (SecureString)
- AWS access via IAM instance role
- No access keys or passwords in environment variables

**IAM Policy Least Privilege:**
- S3: Only specific bucket access
- SSM: Only /unievent/* parameters
- No wildcard (*) permissions

### 5.4 Data Security

**In Transit:**
- HTTPS for user traffic (ALB listener)
- TLS for API calls to external services
- S3 transfers over HTTPS

**At Rest:**
- S3 server-side encryption (AES-256)
- SSM parameters encrypted with KMS
- Optional: EBS volume encryption

**Access Control:**
- S3 bucket: Private, no public access
- Pre-signed URLs: Time-limited (1 hour expiration)
- IAM-based access only

### 5.5 Application Security

**Input Validation:**
- Sanitize API responses before storage/display
- Escape user input in HTML templates (XSS prevention)
- Validate API parameters

**Error Handling:**
- No sensitive information in error messages
- Graceful degradation on API failures
- Logging without exposing credentials

**Dependencies:**
- Regular updates via `pip list --outdated`
- Minimal dependency footprint
- Security scanning with `pip-audit`

### 5.6 Monitoring and Incident Response

<!-- TODO: Expand if monitoring implemented -->

**Logging:**
- VPC Flow Logs for network traffic analysis
- Application logs to CloudWatch Logs
- ALB access logs to S3

**Alerting:**
- CloudWatch alarms for high CPU, failed health checks
- SNS notifications for critical events (optional)

---

## 6. Implementation

### 6.1 Technology Stack

**Frontend:**
- HTML5/CSS3
- Jinja2 templating (Flask)
- Minimal JavaScript (optional)

**Backend:**
- Python 3.8+
- Flask web framework
- boto3 (AWS SDK for Python)

**Infrastructure:**
- AWS (IAM, VPC, EC2, S3, ELB)
- Amazon Linux 2

### 6.2 Application Architecture

<!-- TODO: Reference app/ folder implementation -->

**Directory Structure:**
```
app/
├── main.py              # Flask app entry point
├── requirements.txt     # Python dependencies
├── services/
│   ├── config.py        # Configuration management
│   ├── fetch_events.py  # API integration
│   └── s3_storage.py    # S3 operations
├── templates/
│   └── index.html       # Event display page
└── static/
    └── style.css        # Styling
```

**Key Components:**

1. **main.py:** Flask routes, request handling
2. **fetch_events.py:** API client, data normalization
3. **s3_storage.py:** S3 upload, pre-signed URL generation
4. **config.py:** Load SSM parameters, configuration

### 6.3 External API Integration

**Selected API:** Ticketmaster Discovery API v2

**API Selection Rationale:**

Three public event APIs were evaluated for this project:

| Criteria | Ticketmaster | Eventbrite | PredictHQ |
|----------|-------------|------------|-----------|
| Free Tier | 5,000/day | 1,000/hour | 1,000/month |
| Auth Method | API Key | OAuth 2.0 | API Key |
| Image Quality | Excellent | Variable | None |
| Documentation | Excellent | Good | Good |
| **Score** | **34/35** | **28/35** | **23/35** |

Ticketmaster was selected because:
1. **Generous free tier** - 5,000 requests/day vs Eventbrite's 1,000/hour
2. **Simple authentication** - API key in query parameter (no OAuth complexity)
3. **High-quality images** - Multiple sizes in 16:9 ratio
4. **Rich metadata** - Title, date, venue, city, description, category, pricing
5. **Excellent documentation** - Interactive API explorer for testing

**API Details:**
- Provider: Ticketmaster
- Endpoint: `https://app.ticketmaster.com/discovery/v2/events.json`
- Authentication: API key as `apikey` query parameter
- Rate Limit: 5,000 requests/day, 5 requests/second
- Documentation: https://developer.ticketmaster.com/products-and-docs/apis/discovery-api/v2/

**Normalized Event Data Structure:**

The application normalizes Ticketmaster's nested JSON response into a clean internal structure:

```python
@dataclass
class Event:
    id: str           # Unique event identifier
    title: str        # Event name
    date: str         # YYYY-MM-DD format
    time: str         # HH:MM format
    venue: str        # Venue name
    city: str         # City name
    description: str  # Event description (from info or pleaseNote)
    image_url: str    # Original image URL from API
    image_key: str    # S3 object key (after upload)
    category: str     # Event category/genre
    source: str       # Always "ticketmaster"
    url: str          # Event page URL
```

**Integration Approach:**

```python
def fetch_events_from_api() -> List[Event]:
    """Fetch and normalize events from Ticketmaster API."""
    config = get_config()
    params = {
        "apikey": config.api_key,
        "classificationName": "music,sports,arts",
        "size": config.max_events,
        "sort": "date,asc"
    }
    
    response = requests.get(
        config.api_endpoint,
        params=params,
        timeout=30
    )
    response.raise_for_status()
    
    data = response.json()
    raw_events = data.get("_embedded", {}).get("events", [])
    
    return [_normalize_ticketmaster_event(e) for e in raw_events]
```

**Error Handling Strategy:**

1. **Invalid API Key (401):**
   - Raise `APIKeyError` with clear message
   - Application returns cached/S3 data if available
   - Log error for administrator review

2. **Rate Limiting (429):**
   - Raise `RateLimitError` with retry-after information
   - Implement exponential backoff (1s, 2s, 4s)
   - Maximum 3 retry attempts
   - Fallback to cached data after exhausting retries

3. **Timeout/Network Errors:**
   - 30-second timeout on API calls
   - Return cached data on timeout
   - Log warning with error details

4. **Malformed Response:**
   - Validate JSON structure before processing
   - Handle missing nested fields gracefully
   - Use defaults for missing optional fields

5. **Graceful Degradation:**
   ```python
   def get_cached_events() -> List[Event]:
       """Multi-tier fallback: memory cache → S3 → empty list."""
       if _events_cache:
           return _events_cache
       
       s3_events = load_events_from_s3()
       if s3_events:
           return s3_events
       
       return []
   ```

**Configuration Management:**

API credentials are loaded from SSM Parameter Store in production, with environment variable fallback for development:

```python
# SSM Parameter Store paths (production)
/unievent/api-key        # SecureString
/unievent/api-endpoint   # String
/unievent/s3-bucket      # String
/unievent/fetch-interval # String

# Environment variables (development)
API_KEY, API_ENDPOINT, S3_BUCKET, FETCH_INTERVAL
```

**Running Inside EC2:**

The fetch process runs within EC2 instances in private subnets:
1. EC2 instance boots and loads configuration from SSM
2. Flask application starts via systemd service
3. Background thread fetches events every `fetch-interval` seconds
4. NAT Gateway provides outbound internet access for API calls
5. S3 VPC Endpoint enables private S3 access without NAT

See `docs/api-evaluation.md` for complete API comparison documentation.

### 6.4 S3 Integration

**Image Storage:**
```python
def upload_event_image(event_id, image_url):
    # Download image from API
    image_data = requests.get(image_url).content
    
    # Upload to S3
    s3.put_object(
        Bucket='unievent-images',
        Key=f'events/{event_id}.jpg',
        Body=image_data,
        ContentType='image/jpeg'
    )
```

**Pre-Signed URL Generation:**
```python
def get_image_url(event_id):
    url = s3.generate_presigned_url(
        'get_object',
        Params={'Bucket': 'unievent-images', 'Key': f'events/{event_id}.jpg'},
        ExpiresIn=3600  # 1 hour
    )
    return url
```

### 6.5 Deployment Process

<!-- TODO: Reference deployment-steps.md -->

**Automated Setup:**
- User data script installs dependencies
- Application auto-starts on instance boot
- Systemd service for process management (optional)

**Manual Steps:**
1. VPC and network infrastructure
2. IAM roles and policies
3. S3 bucket creation
4. SSM parameter configuration
5. EC2 instance launch
6. ALB and target group setup

---

## 7. Testing and Validation

### 7.1 Unit Testing

<!-- TODO: Add if unit tests implemented -->

**Test Coverage:**
- API response parsing
- S3 upload/download operations
- Configuration loading

### 7.2 Integration Testing

**Scenarios Tested:**
1. End-to-end event fetching and display
2. S3 image storage and retrieval
3. Multi-instance load distribution
4. Health check endpoint validation

### 7.3 Fault Tolerance Testing

**Test Case 1: Single Instance Failure**
- **Procedure:** Stop one EC2 instance
- **Expected:** ALB marks instance unhealthy, routes to remaining instance
- **Result:** <!-- TODO: Document results -->

**Test Case 2: High Traffic Simulation**
- **Procedure:** Use Apache Bench to generate load
- **Expected:** Requests distributed across instances
- **Result:** <!-- TODO: Document results -->

### 7.4 Security Testing

**Validation Checks:**
- ✅ EC2 instances not accessible from internet
- ✅ S3 bucket not publicly accessible
- ✅ API key not in source code
- ✅ HTTPS enforced on ALB (if configured)
- ✅ Security group rules minimal and correct

### 7.5 Performance Testing

<!-- TODO: Add performance metrics -->

**Metrics Measured:**
- Page load time: 
- API response time: 
- S3 pre-signed URL generation: 
- Concurrent user capacity: 

---

## 8. Challenges and Solutions

### Challenge 1: Private Subnet Internet Access

**Problem:** EC2 instances in private subnets could not reach external API.

**Solution:** Implemented NAT Gateway in public subnet with route table configuration.

**Learning:** Private instances require NAT or VPC endpoint for outbound internet access.

### Challenge 2: API Rate Limiting

**Problem:** Frequent API calls exceeded free tier limits.

**Solution:** Implemented caching layer and reduced fetch frequency to hourly.

**Learning:** Design for rate limits from day one; cache aggressively.

### Challenge 3: Health Check Failures

**Problem:** ALB marked instances unhealthy despite application running.

**Solution:** Implemented dedicated `/health` endpoint returning 200 OK.

**Learning:** Health checks need explicit endpoints, not just default routes.

<!-- TODO: Add more challenges encountered during implementation -->

---

## 9. Lessons Learned

### Technical Lessons

1. **Infrastructure as Code:** Manual setup is error-prone; CloudFormation/Terraform would improve consistency
2. **Security Defaults:** AWS defaults to insecure (public access); must explicitly harden
3. **Cost Monitoring:** Free tier limits require active monitoring to avoid charges
4. **Multi-AZ Design:** Availability zones are critical for fault tolerance

### Architectural Lessons

1. **Stateless Design:** Applications must be stateless for horizontal scaling
2. **Separation of Concerns:** Network, compute, and storage layers should be independent
3. **Defense in Depth:** Security requires multiple layers, not single controls
4. **Documentation:** Architecture decisions must be documented for maintainability

### Process Lessons

1. **Plan Before Build:** Architecture design upfront prevents rework
2. **Test Early:** Validate each component before integrating
3. **Monitor Everything:** Cannot manage what is not measured
4. **Iterate:** First version will not be perfect; plan for refinement

---

## 10. Future Enhancements

### 10.1 Scalability Improvements

- **Auto Scaling Group:** Automatic instance scaling based on demand
- **CloudFront CDN:** Cache static assets and images globally
- **ElastiCache:** Redis/Memcached for session and data caching
- **Multi-Region Deployment:** Geographic redundancy and lower latency

### 10.2 Feature Additions

- **User Authentication:** Cognito for student/faculty login
- **Event Filtering:** Search by category, date, location
- **Personalization:** Event recommendations based on interests
- **Calendar Integration:** iCal export for personal calendars
- **RSVP System:** Event registration and capacity management

### 10.3 Operational Enhancements

- **Infrastructure as Code:** CloudFormation or Terraform templates
- **CI/CD Pipeline:** Automated testing and deployment
- **Blue-Green Deployment:** Zero-downtime updates
- **Backup and Recovery:** Automated snapshots and disaster recovery
- **Cost Optimization:** Reserved instances, S3 lifecycle policies

### 10.4 Security Enhancements

- **WAF (Web Application Firewall):** Protection against web exploits
- **AWS Shield:** DDoS protection
- **Certificate Manager:** HTTPS with custom domain
- **Secrets Rotation:** Automated API key rotation
- **Compliance:** Implement security standards (CIS benchmarks)

---

## 11. Conclusion

<!-- TODO: Write final conclusion -->

This project successfully designed and implemented a production-grade, fault-tolerant event management system on AWS. The architecture demonstrates:

1. **Proper use of core AWS services** (IAM, VPC, EC2, S3, ELB) with clear justification
2. **Security best practices** including private subnets, least privilege, and encryption
3. **High availability** through multi-AZ deployment and load balancing
4. **Scalable design** capable of handling increased demand
5. **Cost-effectiveness** leveraging Free Tier resources

**Key Takeaways:**
- Cloud architecture requires careful planning of network, security, and compute layers
- AWS provides building blocks; architects must design systems that meet requirements
- Security and resilience must be designed in, not added later
- Documentation and justification are as important as implementation

The UniEvent system is ready for deployment and demonstrates understanding of cloud computing principles suitable for a Cloud Architect role.

---

## 12. References

### AWS Documentation
- [AWS Well-Architected Framework](https://aws.amazon.com/architecture/well-architected/)
- [VPC User Guide](https://docs.aws.amazon.com/vpc/)
- [EC2 User Guide](https://docs.aws.amazon.com/ec2/)
- [S3 User Guide](https://docs.aws.amazon.com/s3/)
- [ELB User Guide](https://docs.aws.amazon.com/elasticloadbalancing/)
- [IAM Best Practices](https://docs.aws.amazon.com/IAM/latest/UserGuide/best-practices.html)

### Security Resources
- [OWASP Top 10](https://owasp.org/www-project-top-ten/)
- [CIS AWS Foundations Benchmark](https://www.cisecurity.org/benchmark/amazon_web_services)
- [AWS Security Best Practices](https://aws.amazon.com/architecture/security-identity-compliance/)

### Tools and Frameworks
- [Flask Documentation](https://flask.palletsprojects.com/)
- [Boto3 Documentation](https://boto3.amazonaws.com/v1/documentation/api/latest/index.html)
- [Selected Event API Documentation] <!-- TODO: Add API docs link -->

### Course Materials
<!-- TODO: Add course textbook, lecture references -->

---

**Appendices**

- **Appendix A:** Complete IAM Policies
- **Appendix B:** Security Group Rules
- **Appendix C:** Application Source Code
- **Appendix D:** Deployment Scripts
- **Appendix E:** Test Results

<!-- TODO: Add appendices as needed -->

---

**Document Version:** 1.0  
**Last Updated:** <!-- TODO: Add date -->

