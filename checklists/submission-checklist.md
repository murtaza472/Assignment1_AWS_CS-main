# Submission Checklist

## Pre-Submission Verification

Use this checklist before submitting the UniEvent AWS Architecture assignment to ensure all requirements are met and deliverables are complete.

---

## 1. Documentation Completeness

### Architecture Documentation
- [ ] `docs/assignment-summary.md` - Assignment requirements clearly restated
- [ ] `docs/architecture-decision-records.md` - All ADRs completed and statusupdated
- [ ] `docs/api-evaluation.md` - Public API evaluated and selected
- [ ] `docs/threat-model.md` - Security analysis complete
- [ ] `docs/deployment-steps.md` - Step-by-step deployment guide verified
- [ ] `docs/final-report.md` - Complete report written and proofread

### Infrastructure Design
- [ ] `infrastructure/aws-architecture.md` - Overall architecture documented
- [ ] `infrastructure/network-design.md` - VPC/subnet design complete
- [ ] `infrastructure/iam-design.md` - IAM roles and policies documented
- [ ] `infrastructure/ec2-design.md` - EC2 configuration detailed
- [ ] `infrastructure/s3-design.md` - S3 bucket design explained
- [ ] `infrastructure/elb-design.md` - Load balancer configuration documented

### Diagrams
- [ ] `diagrams/architecture-diagram.md` - Text description complete
- [ ] Visual architecture diagram created (draw.io/Lucidchart/PowerPoint)
- [ ] Diagram includes all required components (VPC, EC2, S3, ELB, IAM)
- [ ] Diagram shows traffic flow clearly
- [ ] Diagram highlights security boundaries

---

## 2. Required AWS Services

### IAM (Identity and Access Management)
- [ ] EC2 instance role created (UniEvent-EC2-Role)
- [ ] Custom IAM policy implemented (least privilege)
- [ ] Instance profile created and attached to EC2
- [ ] No hardcoded credentials in code
- [ ] IAM design justified in documentation

### VPC (Virtual Private Cloud)
- [ ] VPC created (10.0.0.0/16 or documented CIDR)
- [ ] Public subnets created (minimum 2, multi-AZ)
- [ ] Private subnets created (minimum 2, multi-AZ)
- [ ] Internet Gateway attached
- [ ] NAT Gateway deployed in public subnet
- [ ] Route tables configured correctly
- [ ] Security groups configured (ALB-SG, App-SG)
- [ ] EC2 instances deployed in PRIVATE subnets (requirement!)

### EC2 (Elastic Compute Cloud)
- [ ] Minimum 2 instances launched
- [ ] Instances distributed across 2 Availability Zones
- [ ] Instances in private subnets (no public IPs)
- [ ] Flask application deployed and running
- [ ] Health check endpoint (/health) implemented
- [ ] Application starts automatically (systemd or user data)
- [ ] IAM instance profile attached

### S3 (Simple Storage Service)
- [ ] S3 bucket created for event images
- [ ] Block public access enabled (all 4 settings)
- [ ] Server-side encryption configured (SSE-S3 minimum)
- [ ] Bucket policy enforces HTTPS
- [ ] Event images successfully stored in bucket
- [ ] Pre-signed URLs generated for image access

### ELB (Elastic Load Balancing)
- [ ] Application Load Balancer created
- [ ] ALB deployed in public subnets
- [ ] Target group created with correct port (5000)
- [ ] Health checks configured (path: /health, interval: 30s)
- [ ] EC2 instances registered as targets
- [ ] Both instances show as "healthy" in target group
- [ ] HTTP listener configured (port 80)
- [ ] ALB accessible from internet

---

## 3. Functional Requirements

### Web Application
- [ ] Application accessible via ALB DNS name
- [ ] Events display correctly on web page
- [ ] Event images load from S3 (pre-signed URLs)
- [ ] Application connects to external event API
- [ ] API key stored securely in SSM Parameter Store

### Data Fetching
- [ ] Public event API selected and documented
- [ ] API integration implemented
- [ ] Periodic fetching configured (cron/scheduler)
- [ ] Event data processed and normalized
- [ ] Data storage strategy implemented (S3 or in-memory)

### Fault Tolerance
- [ ] System tested with one instance stopped
- [ ] Application remains accessible during single-instance failure
- [ ] Health checks detect and remove unhealthy instance
- [ ] Traffic automatically routes to healthy instance(s)
- [ ] Documentation includes failover testing results

---

## 4. Security Requirements

### Network Security
- [ ] EC2 instances in private subnets (CRITICAL REQUIREMENT)
- [ ] No public IP addresses on application instances
- [ ] Security group rules follow least privilege
- [ ] ALB security group allows only necessary ports (80, 443)
- [ ] App security group allows only ALB traffic (port 5000)
- [ ] NAT Gateway provides outbound internet access only

### Credential Management
- [ ] No API keys in source code
- [ ] No AWS access keys hardcoded
- [ ] API keys stored in SSM Parameter Store (SecureString)
- [ ] EC2 instances use IAM roles (not access keys)
- [ ] KMS encryption enabled for SSM parameters

### Data Security
- [ ] S3 bucket is private (not publicly accessible)
- [ ] S3 server-side encryption enabled
- [ ] HTTPS enforced for S3 access (bucket policy)
- [ ] Pre-signed URLs have reasonable expiration (e.g., 1 hour)

### IAM Security
- [ ] IAM policies follow least privilege principle
- [ ] S3 permissions scoped to specific bucket
- [ ] SSM permissions scoped to specific parameter path
- [ ] No wildcard permissions (*)

---

## 5. Implementation Quality

### Application Code
- [ ] Flask application code complete (`app/main.py`)
- [ ] Requirements.txt includes all dependencies
- [ ] Configuration management implemented (`app/services/config.py`)
- [ ] Event fetching service implemented (`app/services/fetch_events.py`)
- [ ] S3 storage service implemented (`app/services/s3_storage.py`)
- [ ] HTML template renders events (`app/templates/index.html`)
- [ ] Basic CSS styling applied (`app/static/style.css`)
- [ ] Health check endpoint returns 200 OK
- [ ] Error handling implemented

### Code Quality
- [ ] Code is readable and commented where necessary
- [ ] No obvious security vulnerabilities
- [ ] Dependencies are up to date
- [ ] Application logs errors appropriately

---

## 6. Documentation Quality

### Final Report
- [ ] Executive summary written
- [ ] All sections completed (see final-report.md outline)
- [ ] AWS service usage clearly explained
- [ ] Architecture decisions justified
- [ ] Security design documented
- [ ] Threat model included
- [ ] Deployment steps verified
- [ ] Challenges and solutions described
- [ ] Lessons learned documented
- [ ] References cited

### Writing Quality
- [ ] Professional tone maintained throughout
- [ ] No spelling or grammar errors
- [ ] Technical terms used correctly
- [ ] Appropriate for university submission
- [ ] Figures and diagrams labeled and referenced
- [ ] Consistent formatting

### Justifications
- [ ] Each AWS service usage justified
- [ ] Architecture decisions explained with rationale
- [ ] Security choices defended
- [ ] Design trade-offs discussed
- [ ] Alternative approaches mentioned

---

## 7. Testing and Validation

### Functional Testing
- [ ] Web application loads successfully
- [ ] Events are fetched from external API
- [ ] Images are displayed from S3
- [ ] All links and resources work
- [ ] No errors in browser console

### Security Testing
- [ ] Attempted direct access to EC2 instances (should fail)
- [ ] Verified S3 bucket is not publicly accessible
- [ ] Confirmed API keys not exposed in code or logs
- [ ] Tested that security groups block unauthorized traffic
- [ ] Verified HTTPS enforcement on S3

### Resilience Testing
- [ ] Stopped one EC2 instance
- [ ] Waited for health check to mark it unhealthy (~90 seconds)
- [ ] Verified application still accessible via ALB
- [ ] Confirmed traffic routed to remaining instance
- [ ] Restarted instance and verified it rejoins pool
- [ ] Documented test results in final report

### Performance Testing
- [ ] Page load time measured (< 2 seconds goal)
- [ ] Tested with multiple concurrent requests
- [ ] Verified load distribution across instances (if possible)

---

## 8. Deployment Verification

### AWS Console Checks
- [ ] VPC exists and is correctly configured
- [ ] All subnets created and associated with correct route tables
- [ ] Internet Gateway attached to VPC
- [ ] NAT Gateway is active
- [ ] Security groups have correct rules
- [ ] EC2 instances are running
- [ ] EC2 instances show correct IAM role
- [ ] Target group shows both instances as healthy
- [ ] ALB is active and in "active" state
- [ ] S3 bucket exists and contains images
- [ ] SSM parameters exist and are encrypted

### CLI Verification (Optional)
```bash
# Verify target health
aws elbv2 describe-target-health --target-group-arn [ARN]

# Check EC2 instance status
aws ec2 describe-instances --instance-ids [ID1] [ID2]

# Verify S3 bucket encryption
aws s3api get-bucket-encryption --bucket [BUCKET_NAME]

# Check IAM role
aws iam get-role --role-name UniEvent-EC2-Role
```

---

## 9. Cost Management

- [ ] All resources are within Free Tier where possible
- [ ] Cost estimation documented
- [ ] Plan for resource cleanup after grading
- [ ] No unnecessary premium services used
- [ ] Cost-optimization strategies considered

---

## 10. Submission Preparation

### Files to Submit
- [ ] Complete `docs/final-report.md` (PDF or Word)
- [ ] Architecture diagram (PNG/PDF/embedded in report)
- [ ] Application source code (GitHub link or ZIP)
- [ ] All documentation files organized
- [ ] README.md explains project structure

### Submission Format
- [ ] Files organized in clear folder structure
- [ ] All file paths and names are clean and professional
- [ ] No placeholder "TODO" comments in submitted code
- [ ] Screenshots included where helpful (optional)
- [ ] All links in documentation are valid

### Final Checks
- [ ] Student name and ID on all documents
- [ ] Submission date added
- [ ] Course information complete
- [ ] Academic integrity statement (if required)
- [ ] All assignment requirements addressed
- [ ] Proof of implementation (screenshots or demo video if required)

---

## 11. Post-Submission

- [ ] Verify submission uploaded successfully
- [ ] Keep AWS resources running until graded (if instructor will test)
- [ ] Prepare for any required demonstration or presentation
- [ ] After grading, clean up AWS resources to avoid charges

---

## Grading Criteria Self-Check

Refer to `grading-checklist.md` for detailed self-assessment against rubric.

---

## Common Mistakes to Avoid

- ❌ **EC2 instances in public subnets** (violates requirement - they MUST be private)
- ❌ **Hardcoded credentials** (immediate deduction)
- ❌ **Public S3 bucket** (security violation)
- ❌ **Single Availability Zone** (no fault tolerance)
- ❌ **Missing IAM justification** (must explain usage)
- ❌ **No health check endpoint** (ALB won't work properly)
- ❌ **Incomplete documentation** (justifications required)
- ❌ **Wildcard IAM permissions** (violates least privilege)

---

## Sign-Off

**Checklist Completed By:** ___________________________  
**Date:** ___________________________  
**All items verified:** ☐ Yes ☐ No

**Ready for Submission:** ☐ Yes ☐ No (address remaining items)

---

**Notes:**

<!-- Use this space to note any remaining items or exceptions -->

<!-- TODO: Review this checklist item by item before submission -->
