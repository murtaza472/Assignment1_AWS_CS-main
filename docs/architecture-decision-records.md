# Architecture Decision Records (ADR)

## Document Purpose

This document records the **key architectural decisions** for the UniEvent system. Each decision includes context, alternatives considered, the final decision, and justification. These ADRs demonstrate the technical depth and reasoning expected of a Cloud Architect.

---

## ADR-001: EC2 Instances in Private Subnets

**Status:** Accepted  
**Date:** 2024  
**Decision Makers:** Cloud Architect

### Context

The assignment requires that "the web application must run on multiple EC2 instances inside private subnets." This is a security best practice that requires careful network design.

### Decision

Deploy all EC2 application instances in **private subnets** with no public IP addresses.

### Alternatives Considered

| Option | Description | Pros | Cons |
|--------|-------------|------|------|
| **Public subnets** | EC2 with public IPs | Simple setup, no NAT needed | Violates requirement, security risk |
| **Private subnets (chosen)** | EC2 with private IPs only | Meets requirement, more secure | Requires NAT for outbound, more complex |

### Justification

1. **Compliance:** Directly satisfies assignment requirement
2. **Security:** Reduces attack surface—instances cannot be reached from internet
3. **Best Practice:** Follows AWS Well-Architected Framework security pillar
4. **Defense in Depth:** Adds network layer protection beyond security groups

### Consequences

- Requires NAT Gateway for EC2 to access external APIs
- Requires Application Load Balancer to route user traffic to EC2
- Adds ~$32/month cost for NAT Gateway
- More complex network design (but more realistic)

### Implementation

- EC2 instances launched in subnets: 10.0.10.0/24, 10.0.20.0/24
- No public IP assignment
- Outbound internet via NAT Gateway

---

## ADR-002: Application Load Balancer in Public Subnets

**Status:** Accepted  
**Date:** 2024

### Context

Users need to access the web application from the internet, but EC2 instances are in private subnets. We need a mechanism to route traffic.

### Decision

Deploy an **Application Load Balancer (ALB)** in public subnets to receive user traffic and forward it to EC2 instances in private subnets.

### Alternatives Considered

| Option | Description | Pros | Cons |
|--------|-------------|------|------|
| **Network Load Balancer** | Layer 4 load balancer | High performance, static IPs | No HTTP features, no Free Tier |
| **Classic Load Balancer** | Legacy load balancer | Simple | Deprecated by AWS |
| **ALB (chosen)** | Layer 7 load balancer | HTTP routing, health checks, Free Tier | HTTP-only (not raw TCP) |
| **No load balancer** | Direct to EC2 | Simpler | No fault tolerance, EC2 would need public IP |

### Justification

1. **Assignment Requirement:** Must use Elastic Load Balancing (ELB)
2. **HTTP Application:** Layer 7 ALB is ideal for web applications
3. **Health Checks:** ALB provides HTTP-level health checks
4. **Fault Tolerance:** Automatically routes around unhealthy instances
5. **Free Tier:** 750 hours/month included for first year

### Consequences

- Users access application via ALB DNS name
- ALB performs health checks every 30 seconds
- Traffic distributed across healthy instances
- Cost: ~$16/month (or Free Tier)

### Implementation

- ALB deployed in public subnets (10.0.1.0/24, 10.0.2.0/24)
- Spans both Availability Zones
- Forwards to target group on port 5000
- Health check path: `/health`

---

## ADR-003: NAT Gateway for Outbound Internet Access

**Status:** Accepted  
**Date:** 2024

### Context

EC2 instances in private subnets need to:
- Call external event APIs to fetch data
- Access AWS services (S3, SSM) via internet (without VPC endpoints)

Private instances have no public IP, so they cannot initiate internet connections directly.

### Decision

Deploy a **NAT Gateway** in a public subnet to provide outbound-only internet access for private EC2 instances.

### Alternatives Considered

| Option | Description | Pros | Cons |
|--------|-------------|------|------|
| **NAT Gateway (chosen)** | AWS-managed NAT | High availability, no management | ~$32/month |
| **NAT Instance** | Self-managed EC2 NAT | Cheaper (~$8/month) | Requires management, less reliable |
| **VPC Endpoints only** | Private AWS access | No NAT cost, very secure | Cannot access external APIs |
| **No outbound access** | Air-gapped instances | Most secure | Cannot fetch external event data |

### Justification

1. **External API Access:** Required to fetch event data from public APIs
2. **Managed Service:** NAT Gateway is highly available, no maintenance needed
3. **Outbound Only:** Doesn't allow inbound connections (maintains security)
4. **Reliability:** AWS SLA-backed availability

### Consequences

- Adds ~$32/month to operating cost
- Single point of failure if deployed in one AZ (acceptable for demo)
- Enables EC2 to reach any internet endpoint

### Cost Optimization Options

- Deploy NAT Gateway only when actively testing API calls
- Use NAT Instance for ~$8/month (but requires management)
- Implement S3 VPC Endpoint to reduce NAT data transfer

---

## ADR-004: S3 for Event Image Storage

**Status:** Accepted  
**Date:** 2024

### Context

Event posters and images retrieved from the external API need to be stored securely. The assignment explicitly requires using S3.

### Decision

Store all event images in an **Amazon S3 bucket** with:
- Private access only (block all public access)
- Server-side encryption (AES-256)
- Pre-signed URLs for temporary user access

### Alternatives Considered

| Option | Description | Pros | Cons |
|--------|-------------|------|------|
| **Local EC2 storage** | EBS volumes | Fast access | Not shared across instances, lost on failure |
| **EFS** | Network file system | Shared across instances | More expensive, more complex |
| **S3 (chosen)** | Object storage | Durable, cheap, scalable | Slightly higher latency |
| **RDS/Database** | Store as BLOBs | Query capability | Expensive, not designed for files |

### Justification

1. **Assignment Requirement:** Must use S3 for image storage
2. **Durability:** 99.999999999% (11 nines) durability
3. **Scalability:** Unlimited storage, no capacity planning
4. **Cost-Effective:** ~$0.023/GB/month
5. **Shared Access:** Both EC2 instances access same bucket
6. **Security:** Private bucket with IAM-controlled access

### Consequences

- Images persist even if EC2 instances fail
- Pre-signed URLs expire (configurable, default 1 hour)
- Requires IAM role with S3 permissions on EC2
- Slightly higher latency than local storage

### Implementation

- Bucket: `unievent-images-{account-id}`
- Encryption: SSE-S3 (AES-256)
- Public access: Blocked
- Access pattern: Pre-signed URLs generated by EC2

---

## ADR-005: Event Data Storage Strategy

**Status:** Accepted  
**Date:** 2024

### Context

Event data fetched from external APIs needs to be stored. Options include:
- In-memory only (lost on restart)
- S3 persistent storage (survives restart)
- Database (adds complexity)

### Decision

Use a **hybrid approach**:
1. **Primary:** Store event data as JSON in S3 (`data/events-latest.json`)
2. **Cache:** Keep frequently accessed data in application memory

### Alternatives Considered

| Option | Description | Pros | Cons |
|--------|-------------|------|------|
| **In-memory only** | Python data structures | Fast, simple | Lost on restart, not shared |
| **S3 only (chosen)** | JSON files in S3 | Durable, shared | Slightly slower |
| **DynamoDB** | NoSQL database | Query capability | Not required, adds cost |
| **RDS** | SQL database | ACID, complex queries | Overkill, not required |

### Justification

1. **Persistence:** Data survives EC2 restart
2. **Shared State:** Both instances see same data
3. **Simple:** No database to manage
4. **Demonstrates S3:** Shows advanced S3 usage beyond images
5. **Cost-Effective:** Minimal storage costs

### Consequences

- Application must handle S3 read/write for event data
- In-memory cache improves performance for frequent reads
- Cache invalidation strategy needed (time-based TTL)

### Implementation

```
S3 Bucket Structure:
├── events/              # Event images
│   ├── evt-001.jpg
│   └── evt-002.jpg
└── data/                # Event metadata
    └── events-latest.json
```

---

## ADR-006: Multi-AZ Deployment for Fault Tolerance

**Status:** Accepted  
**Date:** 2024

### Context

The assignment requires: "The system must continue operating even if one EC2 instance fails."

### Decision

Deploy **at least 2 EC2 instances** across **2 different Availability Zones**, fronted by an ALB with health checks.

### Alternatives Considered

| Option | Description | Pros | Cons |
|--------|-------------|------|------|
| **Single instance** | One EC2 | Simplest, cheapest | No fault tolerance |
| **Single AZ, 2 instances** | Both in same AZ | Simple | Both fail if AZ fails |
| **Multi-AZ, 2+ instances (chosen)** | Instances in different AZs | Survives AZ failure | Slightly more complex |
| **Auto Scaling Group** | Auto-managed instances | Auto-recovery, scaling | More complex |

### Justification

1. **Assignment Requirement:** Must tolerate single instance failure
2. **AZ Independence:** If one AZ fails, other AZ continues
3. **ALB Health Checks:** Automatically detect and route around failures
4. **Stateless Design:** Application works identically on any instance

### Consequences

- Minimum 2 instances running (2× compute cost)
- Application must be stateless (no local session data)
- ALB distributes traffic across instances
- ~90 second detection time for failures

### Implementation

- Instance 1: Private Subnet in us-east-1a
- Instance 2: Private Subnet in us-east-1b
- ALB: Spans both AZs, health checks every 30s
- Health threshold: 3 failures = unhealthy

---

## ADR-007: IAM Role for EC2 (No Access Keys)

**Status:** Accepted  
**Date:** 2024

### Context

EC2 instances need to access:
- S3 (upload/download images and data)
- SSM Parameter Store (retrieve API keys)

How should we provide AWS credentials?

### Decision

Use an **IAM Role** attached to EC2 instances. No access keys stored anywhere.

### Alternatives Considered

| Option | Description | Pros | Cons |
|--------|-------------|------|------|
| **Hardcoded access keys** | Keys in code | Easy | MAJOR SECURITY RISK |
| **Environment variables** | Keys in env vars | Better than code | Still stored on instance |
| **IAM Role (chosen)** | Automatic credentials | Most secure, auto-rotating | Requires IAM setup |
| **EC2 Instance Metadata** | Direct metadata access | Available by default | Less structured |

### Justification

1. **Security Best Practice:** No credentials to leak or manage
2. **Automatic Rotation:** AWS rotates credentials automatically
3. **Audit Trail:** CloudTrail logs all IAM role usage
4. **Least Privilege:** Permissions explicitly defined in policy

### Consequences

- Must create IAM role and instance profile
- Must attach role when launching EC2 instances
- Application uses boto3 default credential provider (automatic)

### Implementation

**IAM Role:** UniEvent-EC2-Role
**Permissions:**
- `s3:GetObject`, `s3:PutObject` on `unievent-images-*/*`
- `ssm:GetParameter` on `/unievent/*`

---

## ADR-008: SSM Parameter Store for Secrets

**Status:** Accepted  
**Date:** 2024

### Context

The application needs to store sensitive configuration:
- External API keys
- Bucket names
- Other configuration

### Decision

Store all secrets in **AWS Systems Manager Parameter Store** using SecureString (KMS-encrypted).

### Alternatives Considered

| Option | Description | Pros | Cons |
|--------|-------------|------|------|
| **Hardcoded** | In source code | None | Insecure, tracked in git |
| **Environment variables** | In EC2 config | Simple | Visible, not encrypted at rest |
| **Secrets Manager** | Full secret manager | Rotation, versioning | $0.40/secret/month |
| **SSM Parameter Store (chosen)** | Encrypted parameters | Free, encrypted, IAM-controlled | Manual rotation |

### Justification

1. **Cost:** Free tier (10,000 parameters)
2. **Encryption:** KMS encryption for SecureString
3. **IAM Integration:** Access controlled by IAM policies
4. **Simple:** Well-supported by boto3 SDK

### Consequences

- Application must call SSM API at startup
- IAM role needs `ssm:GetParameter` permission
- Adds slight startup latency (parameter fetch)

### Implementation

**Parameters:**
- `/unievent/api-key` (SecureString) - External API key
- `/unievent/api-endpoint` (String) - API URL
- `/unievent/s3-bucket` (String) - Bucket name

---

## ADR-009: Python Flask for Web Application

**Status:** Accepted  
**Date:** 2024

### Context

Need to select a web framework for the UniEvent application that:
- Is lightweight and easy to deploy
- Works well on EC2
- Integrates with AWS SDK

### Decision

Use **Python Flask** as the web application framework.

### Alternatives Considered

| Option | Description | Pros | Cons |
|--------|-------------|------|------|
| **Node.js/Express** | JavaScript framework | Fast, popular | Different language, npm setup |
| **Django** | Full Python framework | Batteries included | Heavyweight for this use case |
| **Flask (chosen)** | Lightweight Python | Simple, educational, boto3 native | Fewer built-in features |
| **FastAPI** | Modern Python | Async, fast | Overkill, newer |

### Justification

1. **Simplicity:** Minimal boilerplate, easy to understand
2. **Python:** Native boto3 (AWS SDK) integration
3. **Educational:** Common in academic settings
4. **Sufficient:** All features needed for this application
5. **WSGI Support:** Easy production deployment with Gunicorn

### Consequences

- Simple project structure
- Manual implementation of some features
- Production requires Gunicorn/uWSGI WSGI server

---

## ADR-010: What is Essential vs. Optional

**Status:** Accepted  
**Date:** 2024

### Essential for Assignment Submission

| Component | Why Essential |
|-----------|---------------|
| VPC with public/private subnets | Required network architecture |
| EC2 in private subnets | Explicit assignment requirement |
| ALB in public subnets | ELB requirement + user access |
| S3 bucket (private) | Image storage requirement |
| IAM role for EC2 | IAM requirement + security |
| NAT Gateway | Enables EC2 to call external APIs |
| Multi-AZ deployment | Fault tolerance requirement |
| Health checks | Enables fault detection |
| Security groups | Basic security implementation |

### Optional Enhancements (Not Required)

| Component | Benefit | Why Optional |
|-----------|---------|--------------|
| Auto Scaling Group | Automatic instance replacement | Adds complexity |
| HTTPS/ACM Certificate | Encryption in transit | Requires domain name |
| CloudFront CDN | Faster image delivery | Not required |
| VPC Endpoints | Cheaper S3 access | Cost optimization |
| Multi-NAT Gateway | Higher availability | Cost trade-off |
| Route 53 | Custom domain | Not required |
| CloudWatch Alarms | Proactive monitoring | Nice to have |
| VPC Flow Logs | Network audit trail | Nice to have |

### For Your Assignment

**Focus on:**
1. Correctly implementing all 5 required services
2. Justifying each architecture decision
3. Demonstrating security awareness
4. Showing fault tolerance works

**Mention but don't implement:**
- Auto Scaling Group
- CloudFront
- Multi-region deployment

---

## Decision Summary Table

| ADR | Decision | Status |
|-----|----------|--------|
| ADR-001 | EC2 in private subnets | ✅ Accepted |
| ADR-002 | ALB in public subnets | ✅ Accepted |
| ADR-003 | NAT Gateway for outbound | ✅ Accepted |
| ADR-004 | S3 for image storage | ✅ Accepted |
| ADR-005 | S3 + cache for event data | ✅ Accepted |
| ADR-006 | Multi-AZ deployment | ✅ Accepted |
| ADR-007 | IAM role (no access keys) | ✅ Accepted |
| ADR-008 | SSM for secrets | ✅ Accepted |
| ADR-009 | Python Flask framework | ✅ Accepted |
| ADR-010 | Essential vs optional scope | ✅ Accepted |

**Status:** Proposed  
**Date:** <!-- TODO: Add date -->

### Context
EC2 instances must be in private subnets but serve web traffic to users.

### Decision
Implement a **three-tier network architecture**:
1. **Public Subnets:** ELB, NAT Gateway
2. **Private Subnets:** EC2 application instances
3. **Security Groups:** Restrict traffic flow

### Alternatives Considered
1. **Public EC2 instances**
   - Pros: Simpler setup
   - Cons: Violates assignment requirement

2. **Two-tier (public + private)**
   - Pros: Simpler than three-tier
   - Cons: Same as chosen solution

### Rationale
- Meets assignment requirement (private EC2)
- ELB in public subnet receives internet traffic
- EC2 instances isolated from direct internet access
- NAT Gateway allows outbound internet access (API calls)
- Demonstrates security best practices

### Traffic Flow
```
Internet -> ELB (public subnet) -> EC2 instances (private subnet)
EC2 instances -> NAT Gateway (public subnet) -> Internet (API calls)
```

### Consequences
- Enhanced security posture
- More complex initial setup
- Additional cost (NAT Gateway)
- Clear demonstration of VPC concepts

<!-- TODO: Document subnet CIDR ranges and availability zones -->

---

## ADR-004: High Availability Strategy

**Status:** Proposed  
**Date:** <!-- TODO: Add date -->

### Context
System must continue operating if one EC2 instance fails.

### Decision
Deploy **at least 2 EC2 instances** across **multiple availability zones**, fronted by an **Application Load Balancer (ALB)** with health checks.

### Alternatives Considered
1. **Single instance with auto-recovery**
   - Pros: Simpler, lower cost
   - Cons: Downtime during recovery, doesn't meet requirement

2. **Auto Scaling Group**
   - Pros: Automatic instance replacement, scaling
   - Cons: More complex for demonstration, not strictly required

3. **Manual multi-instance with ALB**
   - Pros: Meets requirement, demonstrates ELB usage
   - Cons: No automatic scaling (acceptable for assignment)

### Rationale
- ALB distributes traffic across healthy instances
- Health checks detect failures and route around them
- Multi-AZ deployment protects against AZ failure
- Simple to understand and document
- Meets assignment requirement exactly

### Consequences
- At least 2 instances required (higher cost)
- Need to configure ALB health checks
- Application must be stateless (no local session storage)
- Clear demonstration of fault tolerance

<!-- TODO: Define health check endpoint and parameters -->

---

## ADR-005: API Key Management

**Status:** Proposed  
**Date:** <!-- TODO: Add date -->

### Context
Application needs to securely store and access API keys for external event APIs.

### Decision
Use **AWS Systems Manager Parameter Store** (SecureString) accessed via **IAM instance role**.

### Alternatives Considered
1. **Environment variables**
   - Pros: Simple
   - Cons: Visible in process listings, not encrypted at rest

2. **Hardcoded in application**
   - Pros: Easiest
   - Cons: Security risk, violates best practices

3. **AWS Secrets Manager**
   - Pros: Full secret rotation, auditing
   - Cons: Higher cost, overkill for educational project

4. **Parameter Store (chosen)**
   - Pros: Free tier, encrypted, IAM integration
   - Cons: Manual rotation (acceptable for this scope)

### Rationale
- Encrypted at rest (KMS)
- Access controlled via IAM
- No credentials in code or environment
- Free tier eligible
- Demonstrates security best practices

### Consequences
- Application startup must fetch parameters from SSM
- IAM role needs ssm:GetParameter permission
- Clear security justification for report

<!-- TODO: Document parameter naming convention -->

---

## ADR-006: Public API Selection

**Status:** Under Review  
**Date:** <!-- TODO: Add date -->

### Context
Need a public API that provides event data suitable for a university context.

### Decision
**To be determined** after evaluation in `api-evaluation.md`.

### Criteria for Selection
1. Free tier or no API key required
2. Reliable uptime and reasonable rate limits
3. Event-related data (concerts, sports, community events, etc.)
4. Image URLs or downloadable media
5. JSON response format
6. Good documentation

### Candidates Under Review
- Ticketmaster Discovery API
- Eventbrite API
- Meetup API
- PredictHQ API
- Custom event aggregator

<!-- TODO: Complete API evaluation and finalize selection -->

---

## ADR-007: Image Storage and Access

**Status:** Proposed  
**Date:** <!-- TODO: Add date -->

### Context
Event posters/images must be stored in S3 and served to users.

### Decision
- Download images from API responses
- Store in **private S3 bucket**
- Generate **S3 pre-signed URLs** for browser access
- Alternatively, serve through CloudFront (optional enhancement)

### Alternatives Considered
1. **Public S3 bucket**
   - Pros: Simple direct access
   - Cons: Poor security practice, uncontrolled access

2. **Pre-signed URLs (chosen)**
   - Pros: Temporary access, controlled, secure
   - Cons: URL generation overhead (minimal)

3. **CloudFront distribution**
   - Pros: CDN performance, HTTPS
   - Cons: Added complexity, not required

### Rationale
- Demonstrates secure S3 access patterns
- Follows least privilege principle
- Pre-signed URLs have expiration (time-bound access)
- No public bucket exposure

### Consequences
- Application generates pre-signed URLs on-demand
- URLs expire after configurable time (e.g., 1 hour)
- IAM role needs s3:GetObject permission

<!-- TODO: Define S3 bucket naming and folder structure -->

---

## Summary of Pending Decisions

- [ ] Finalize application framework (Flask assumed)
- [ ] Complete API evaluation and selection
- [ ] Confirm event data storage strategy (S3 + cache)
- [ ] Define VPC CIDR ranges and subnet allocation
- [ ] Specify health check endpoint and parameters
- [ ] Document SSM parameter naming
- [ ] Finalize S3 bucket structure

---

<!-- TODO: Add more ADRs as design evolves -->
<!-- TODO: Update statuses from "Proposed" to "Accepted" after review -->
