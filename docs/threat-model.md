# UniEvent Security Threat Model

## Overview

This document analyzes security threats to the UniEvent system and documents mitigation strategies. The threat model follows a defense-in-depth approach across network, application, and data layers.

---

## Security Objectives

### Confidentiality
- Protect API keys and credentials from unauthorized access
- Secure event data and user traffic in transit and at rest
- Prevent unauthorized access to private resources

### Integrity
- Ensure event data is not tampered with during transit or storage
- Validate data from external APIs
- Prevent unauthorized modifications to infrastructure

### Availability
- Maintain service during single-component failures
- Protect against denial-of-service conditions
- Enable rapid recovery from incidents

---

## Threat Categories

### 1. Network-Level Threats

#### Threat 1.1: Direct Attack on EC2 Instances

**Description:** Attacker attempts to directly access EC2 instances from the internet.

**Impact:** High  
**Likelihood:** High (if instances are publicly accessible)

**Mitigation:**
- ✅ Deploy EC2 instances in **private subnets** (no public IP addresses)
- ✅ Restrict security group ingress to only ALB traffic
- ✅ Use Network ACLs as secondary defense layer
- ✅ No SSH access from internet (use bastion host or Systems Manager Session Manager)

**Architecture Reference:** See `infrastructure/network-design.md`

#### Threat 1.2: Unauthorized Network Access

**Description:** Lateral movement within VPC or unauthorized service access.

**Impact:** High  
**Likelihood:** Medium

**Mitigation:**
- ✅ Implement **security groups** with least privilege rules
- ✅ Separate application and data plane security groups
- ✅ Use VPC Flow Logs for traffic monitoring
- ✅ Network segmentation via subnet isolation

**Implementation:**
```
Security Group: ALB-SG
- Inbound: HTTP/HTTPS from 0.0.0.0/0
- Outbound: HTTP to App-SG

Security Group: App-SG
- Inbound: HTTP from ALB-SG only
- Outbound: HTTPS to 0.0.0.0/0 (API calls), S3 endpoints

Security Group: S3-VPC-Endpoint-SG
- Inbound: HTTPS from App-SG
```

#### Threat 1.3: Data Interception in Transit

**Description:** Man-in-the-middle attacks on data transmission.

**Impact:** Medium  
**Likelihood:** Low (with proper TLS)

**Mitigation:**
- ✅ Enforce **HTTPS/TLS** on ALB listeners
- ✅ Use TLS for API calls to external services
- ✅ S3 transfer encryption (TLS enforced via bucket policy)
- ⚠️ Optional: Configure minimum TLS version (TLS 1.2+)

<!-- TODO: Configure ALB with TLS certificate (ACM) -->

---

### 2. Identity and Access Management Threats

#### Threat 2.1: Credential Exposure

**Description:** API keys or AWS credentials exposed in code, logs, or environment variables.

**Impact:** Critical  
**Likelihood:** High (without proper controls)

**Mitigation:**
- ✅ **No hardcoded credentials** in application code
- ✅ Store API keys in **AWS Systems Manager Parameter Store (SecureString)**
- ✅ Use **IAM instance roles** for AWS service access (no access keys)
- ✅ Encrypt parameters with **KMS**
- ✅ Regular rotation of API keys
- ✅ Git ignore configuration files with secrets

**Implementation:**
```python
# GOOD: Fetch from Parameter Store
import boto3
ssm = boto3.client('ssm')
api_key = ssm.get_parameter(Name='/unievent/api-key', WithDecryption=True)

# BAD: Hardcoded
# api_key = "hardcoded-secret-key-12345"  # NEVER DO THIS
```

#### Threat 2.2: Excessive IAM Permissions

**Description:** EC2 instances or roles have more permissions than needed.

**Impact:** High  
**Likelihood:** Medium (common misconfiguration)

**Mitigation:**
- ✅ Apply **least privilege principle** to all IAM roles
- ✅ Scope S3 permissions to specific bucket and actions
- ✅ Restrict SSM parameter access to specific paths
- ✅ No wildcard permissions (*)
- ✅ Use IAM policy conditions (e.g., SourceVpc, SecureTransport)

**Example IAM Policy (EC2 Instance Role):**
```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "s3:GetObject",
        "s3:PutObject"
      ],
      "Resource": "arn:aws:s3:::unievent-images/*"
    },
    {
      "Effect": "Allow",
      "Action": "ssm:GetParameter",
      "Resource": "arn:aws:ssm:*:*:parameter/unievent/*"
    }
  ]
}
```

<!-- TODO: Document complete IAM policies in infrastructure/iam-design.md -->

#### Threat 2.3: IAM Role Assumption by Unauthorized Entities

**Description:** Malicious actor assumes EC2 instance role.

**Impact:** High  
**Likelihood:** Low (requires instance compromise)

**Mitigation:**
- ✅ Trust policy restricts role assumption to EC2 service
- ✅ Instance Metadata Service v2 (IMDSv2) enforcement
- ✅ Monitor CloudTrail for unusual AssumeRole activity

---

### 3. Application-Level Threats

#### Threat 3.1: API Injection Attacks

**Description:** Malicious input exploits API request construction or processing.

**Impact:** Medium  
**Likelihood:** Medium

**Mitigation:**
- ✅ Input validation and sanitization
- ✅ Use parameterized API requests
- ✅ Whitelist allowed API parameters
- ✅ Escape user input in HTML templates (XSS prevention)

**Implementation:**
```python
# Input validation
import re
def validate_event_query(query):
    if not re.match(r'^[a-zA-Z0-9\s-]+$', query):
        raise ValueError("Invalid query format")
    return query
```

#### Threat 3.2: Denial of Service via API Rate Limits

**Description:** Excessive API calls exhaust rate limits or incur costs.

**Impact:** Medium  
**Likelihood:** Medium

**Mitigation:**
- ✅ Implement **request throttling** in application
- ✅ Cache API responses (reduce redundant calls)
- ✅ Implement exponential backoff on failures
- ✅ Monitor API usage and set CloudWatch alarms
- ✅ Periodic fetching (e.g., hourly) vs. on-demand

#### Threat 3.3: Application Vulnerability Exploitation

**Description:** Exploitation of vulnerabilities in application dependencies or code.

**Impact:** High  
**Likelihood:** Medium

**Mitigation:**
- ✅ Keep dependencies updated (`pip list --outdated`)
- ✅ Use `pip-audit` or Dependabot for vulnerability scanning
- ✅ Minimize installed packages (only necessary dependencies)
- ✅ Run application with non-root user
- ✅ Security headers in HTTP responses

<!-- TODO: Integrate security scanning into deployment process -->

---

### 4. Data Storage Threats

#### Threat 4.1: Unauthorized S3 Bucket Access

**Description:** Public exposure or unauthorized access to S3 event images/data.

**Impact:** High  
**Likelihood:** Medium (common misconfiguration)

**Mitigation:**
- ✅ **Block all public access** on S3 bucket
- ✅ Use **bucket policies** requiring encryption in transit (TLS)
- ✅ IAM-based access control (no bucket ACLs)
- ✅ Generate **pre-signed URLs** for temporary image access
- ✅ Enable **S3 access logging** for audit trail
- ✅ Use **VPC endpoint** for S3 (traffic stays in AWS network)

**S3 Bucket Policy (Enforce TLS):**
```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Deny",
      "Principal": "*",
      "Action": "s3:*",
      "Resource": [
        "arn:aws:s3:::unievent-images",
        "arn:aws:s3:::unievent-images/*"
      ],
      "Condition": {
        "Bool": {
          "aws:SecureTransport": "false"
        }
      }
    }
  ]
}
```

#### Threat 4.2: Data Breach via Stolen Pre-Signed URLs

**Description:** Pre-signed URLs shared or leaked, enabling unauthorized access.

**Impact:** Low  
**Likelihood:** Low

**Mitigation:**
- ✅ Short expiration time on pre-signed URLs (e.g., 1 hour)
- ✅ Generate URLs on-demand (not stored)
- ✅ Consider IP-based conditions for sensitive data (optional)

#### Threat 4.3: Data Loss or Corruption

**Description:** Accidental deletion or corruption of stored event data.

**Impact:** Medium  
**Likelihood:** Low

**Mitigation:**
- ✅ Enable **S3 versioning** (retain previous versions)
- ✅ Optional: Enable **S3 Object Lock** for critical data
- ✅ Regular data validation and integrity checks
- ✅ Can re-fetch from external API if needed (data is not unique)

---

### 5. Availability and Resilience Threats

#### Threat 5.1: Single EC2 Instance Failure

**Description:** Application becomes unavailable if one instance fails.

**Impact:** High  
**Likelihood:** High (over time)

**Mitigation:**
- ✅ Deploy **multiple EC2 instances** (minimum 2)
- ✅ Distribute across **multiple Availability Zones**
- ✅ **Application Load Balancer** with health checks
- ✅ Automatic traffic rerouting to healthy instances
- ✅ Stateless application design (no local session storage)

**Health Check Configuration:**
- Endpoint: `/health` or `/`
- Interval: 30 seconds
- Timeout: 5 seconds
- Healthy threshold: 2 consecutive successes
- Unhealthy threshold: 3 consecutive failures

<!-- TODO: Implement /health endpoint in Flask app -->

#### Threat 5.2: Availability Zone Failure

**Description:** Entire AZ becomes unavailable.

**Impact:** High  
**Likelihood:** Very Low

**Mitigation:**
- ✅ Deploy instances in **multiple AZs** (e.g., us-east-1a, us-east-1b)
- ✅ ALB automatically routes to healthy AZs
- ✅ S3 provides cross-AZ redundancy by default

#### Threat 5.3: External API Unavailability

**Description:** Upstream event API becomes unavailable or unreliable.

**Impact:** Medium  
**Likelihood:** Medium

**Mitigation:**
- ✅ Cache fetched data (S3 storage provides persistence)
- ✅ Graceful degradation (show last known events)
- ✅ Implement retry logic with exponential backoff
- ✅ Monitor API health and set alerts
- ⚠️ Optional: Fallback to secondary API provider

---

## Security Controls Summary

| Control Type | Implementation | Status |
|--------------|----------------|--------|
| **Network Isolation** | Private subnets for EC2 | ✅ Designed |
| **Traffic Encryption** | HTTPS/TLS on ALB and API calls | ⚠️ TODO: ACM cert |
| **Secret Management** | SSM Parameter Store + KMS | ✅ Designed |
| **Access Control** | IAM roles with least privilege | ✅ Designed |
| **S3 Security** | Private bucket + pre-signed URLs | ✅ Designed |
| **Input Validation** | Sanitization and whitelisting | ⚠️ TODO: Implement |
| **Fault Tolerance** | Multi-instance + ALB + health checks | ✅ Designed |
| **Monitoring** | CloudWatch + VPC Flow Logs | ⚠️ TODO: Configure |
| **Dependency Security** | Regular updates + scanning | ⚠️ TODO: Integrate |

---

## Compliance and Best Practices

### AWS Well-Architected Framework Alignment

- **Security Pillar:** IAM least privilege, encryption, defense-in-depth
- **Reliability Pillar:** Multi-AZ, health checks, fault isolation
- **Performance Efficiency:** Right-sizing instances, caching
- **Cost Optimization:** Free tier usage, S3 lifecycle policies (optional)
- **Operational Excellence:** Monitoring, logging, documentation

### OWASP Top 10 Considerations

- **A01:2021 – Broken Access Control:** IAM policies, private subnets
- **A02:2021 – Cryptographic Failures:** TLS in transit, KMS at rest
- **A03:2021 – Injection:** Input validation, parameterized requests
- **A05:2021 – Security Misconfiguration:** Secure defaults, hardening
- **A07:2021 – Identification and Authentication Failures:** IAM roles (no credentials)

---

## Residual Risks

After implementing all controls, the following risks remain:

1. **AWS Service Outage:** Multi-region deployment not in scope (cost)
2. **Advanced Persistent Threats:** No WAF or IDS/IPS (out of scope)
3. **Insider Threats:** Limited to AWS account-level controls
4. **Zero-Day Vulnerabilities:** Mitigated by regular updates, monitoring

These are accepted risks appropriate for an educational project.

---

## Next Steps

- [ ] Implement IAM policies and roles
- [ ] Configure security groups and NACLs
- [ ] Set up SSM Parameter Store for API keys
- [ ] Enable S3 bucket security controls
- [ ] Configure ALB with TLS certificate
- [ ] Implement application-level security controls
- [ ] Set up monitoring and logging
- [ ] Conduct security testing before submission

---

<!-- TODO: Update this document as architecture evolves -->
<!-- TODO: Add incident response plan if required by course -->
