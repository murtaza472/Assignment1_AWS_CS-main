# S3 Design and Storage Strategy

## Overview

This document details the Amazon S3 configuration for the UniEvent system, including bucket design, access control, encryption, and storage patterns.

---

## 1. S3 Bucket Configuration

### 1.1 Bucket Specifications

| Parameter | Value | Justification |
|-----------|-------|---------------|
| **Bucket Name** | unievent-images-{account-id} | Globally unique, descriptive |
| **Region** | us-east-1 (match VPC) | Reduce latency, data locality |
| **Versioning** | Enabled | Data protection, recovery |
| **Encryption** | SSE-S3 (AES-256) | Security requirement |
| **Public Access** | Blocked (all 4 settings) | Security best practice |
| **Object Lock** | Disabled | Not required for use case |

### 1.2 Bucket Naming Strategy

**Format:** `unievent-images-{unique-suffix}`

**Options for Unique Suffix:**
1. AWS Account ID: `unievent-images-123456789012`
2. Random string: `unievent-images-a7k9m2`
3. Your name: `unievent-images-yourname`

**DNS Compliance:**
- ✅ Lowercase letters, numbers, hyphens
- ✅ 3-63 characters
- ❌ No underscores, uppercase, or special characters

---

## 2. Storage Use Cases

### 2.1 Primary Use Case: Event Images

**Purpose:** Store event posters/images retrieved from external API

**Object Naming Convention:**
```
events/{event-id}.{extension}
events/{event-id}-{size}.{extension}  # Optional: multiple sizes

Examples:
events/evt-12345.jpg
events/evt-12345-thumb.jpg
events/evt-12345-original.jpg
```

**Metadata:**
- Content-Type: image/jpeg, image/png
- Cache-Control: max-age=86400 (24 hours)
- Custom Metadata:
  - x-amz-meta-event-name
  - x-amz-meta-fetch-date
  - x-amz-meta-source-url

### 2.2 Secondary Use Case: Event Data (Optional)

**Purpose:** Persistent storage of normalized event data

**Object Naming:**
```
data/events-{timestamp}.json
data/events-latest.json

Example:
data/events-2024-01-15T12:00:00Z.json
data/events-latest.json  # Overwritten each fetch
```

**Format:**
```json
{
  "fetch_timestamp": "2024-01-15T12:00:00Z",
  "events": [
    {
      "id": "evt-12345",
      "name": "Tech Career Fair",
      "date": "2024-02-01",
      "location": "Main Campus",
      "image_key": "events/evt-12345.jpg",
      "source_api": "https://api.example.com/events/12345"
    }
  ]
}
```

---

## 3. Access Control

### 3.1 Block Public Access

**All Settings Enabled:**
- ✅ Block public ACLs
- ✅ Ignore public ACLs
- ✅ Block public bucket policies
- ✅ Restrict public buckets

**Configuration (AWS CLI):**
```bash
aws s3api put-public-access-block \
  --bucket unievent-images-123456789 \
  --public-access-block-configuration \
    "BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true"
```

**Verification:**
```bash
aws s3api get-public-access-block --bucket unievent-images-123456789
```

### 3.2 IAM-Based Access

**Access Method:** EC2 instance role (UniEvent-EC2-Role)

**Permissions:**
```json
{
  "Version": "2012-10-17",
  "Statement": [{
    "Effect": "Allow",
    "Action": [
      "s3:ListBucket"
    ],
    "Resource": "arn:aws:s3:::unievent-images-123456789"
  }, {
    "Effect": "Allow",
    "Action": [
      "s3:GetObject",
      "s3:PutObject"
    ],
    "Resource": "arn:aws:s3:::unievent-images-123456789/events/*"
  }]
}
```

**What is Allowed:**
- ✅ List objects in bucket
- ✅ Read objects from `events/` prefix
- ✅ Write objects to `events/` prefix

**What is NOT Allowed:**
- ❌ Delete objects
- ❌ Modify bucket configuration
- ❌ Access other buckets
- ❌ Write outside `events/` prefix

### 3.3 Pre-Signed URLs

**Purpose:** Provide temporary, secure access to private objects

**Use Case:** Users view event images without making bucket public

**Implementation:**
```python
import boto3
from datetime import timedelta

s3 = boto3.client('s3')

def generate_image_url(event_id):
    """Generate temporary URL for event image"""
    url = s3.generate_presigned_url(
        'get_object',
        Params={
            'Bucket': 'unievent-images-123456789',
            'Key': f'events/{event_id}.jpg'
        },
        ExpiresIn=3600  # 1 hour
    )
    return url
```

**Pre-Signed URL Characteristics:**
- Time-limited (expires after 1 hour)
- No authentication required to access URL
- URL includes signature (cannot be modified)
- Revoked when URL expires

**Example URL:**
```
https://unievent-images-123456789.s3.amazonaws.com/events/evt-12345.jpg
?X-Amz-Algorithm=AWS4-HMAC-SHA256
&X-Amz-Credential=...
&X-Amz-Date=20240115T120000Z
&X-Amz-Expires=3600
&X-Amz-SignedHeaders=host
&X-Amz-Signature=...
```

---

## 4. Security Configuration

### 4.1 Encryption at Rest

**Method:** Server-Side Encryption with S3-Managed Keys (SSE-S3)

**Configuration:**
```bash
aws s3api put-bucket-encryption \
  --bucket unievent-images-123456789 \
  --server-side-encryption-configuration '{
    "Rules": [{
      "ApplyServerSideEncryptionByDefault": {
        "SSEAlgorithm": "AES256"
      },
      "BucketKeyEnabled": true
    }]
  }'
```

**Encryption Options:**

| Method | Key Management | Cost | Use Case |
|--------|----------------|------|----------|
| SSE-S3 (AES-256) | AWS-managed | Free | ✅ **Selected** (simple, no cost) |
| SSE-KMS | Customer-managed KMS key | $1/key/month + requests | Advanced (audit trail, rotation) |
| SSE-C | Customer-provided | Free | Not practical (key management burden) |

**Decision:** SSE-S3 (sufficient for educational project, meets security requirement)

### 4.2 Encryption in Transit

**Enforce HTTPS:** Bucket policy denies non-TLS requests

**Bucket Policy:**
```json
{
  "Version": "2012-10-17",
  "Statement": [{
    "Sid": "DenyInsecureTransport",
    "Effect": "Deny",
    "Principal": "*",
    "Action": "s3:*",
    "Resource": [
      "arn:aws:s3:::unievent-images-123456789",
      "arn:aws:s3:::unievent-images-123456789/*"
    ],
    "Condition": {
      "Bool": {
        "aws:SecureTransport": "false"
      }
    }
  }]
}
```

**Result:** All HTTP requests denied, only HTTPS allowed

### 4.3 Versioning

**Purpose:** Protect against accidental deletion or overwrites

**Configuration:**
```bash
aws s3api put-bucket-versioning \
  --bucket unievent-images-123456789 \
  --versioning-configuration Status=Enabled
```

**Benefits:**
- Recovery from accidental deletion
- Restore previous versions of objects
- Audit trail of changes

**Considerations:**
- Increases storage costs (all versions stored)
- Lifecycle policies can delete old versions

**Use Case:**
- If event image is accidentally overwritten, can retrieve original
- Useful for debugging ("what did this image look like yesterday?")

### 4.4 Logging (Optional)

**Access Logging:** Track all requests to bucket

**Configuration:**
```bash
aws s3api put-bucket-logging \
  --bucket unievent-images-123456789 \
  --bucket-logging-status '{
    "LoggingEnabled": {
      "TargetBucket": "unievent-logs-123456789",
      "TargetPrefix": "s3-access-logs/"
    }
  }'
```

**Log Format:** Server access logs (CSV-like format)

**Use Case:**
- Security auditing
- Cost analysis (data transfer)
- Troubleshooting access issues

---

## 5. Storage Classes and Lifecycle

### 5.1 Current Storage Class

**Class:** S3 Standard

**Characteristics:**
- **Durability:** 99.999999999% (11 nines)
- **Availability:** 99.99%
- **Latency:** Low (milliseconds)
- **Cost:** $0.023/GB/month (us-east-1)

**Justification:** Frequent access to event images (not archival)

### 5.2 Lifecycle Policies (Optional Enhancement)

**Use Case:** Reduce costs by transitioning old images to cheaper storage

**Example Policy:**
```json
{
  "Rules": [{
    "Id": "ArchiveOldEvents",
    "Status": "Enabled",
    "Filter": {"Prefix": "events/"},
    "Transitions": [{
      "Days": 90,
      "StorageClass": "STANDARD_IA"  # Infrequent Access
    }, {
      "Days": 180,
      "StorageClass": "GLACIER_IR"  # Glacier Instant Retrieval
    }],
    "Expiration": {
      "Days": 365  # Delete after 1 year
    }
  }]
}
```

**Cost Savings:**
- S3 Standard: $0.023/GB/month
- S3 Standard-IA: $0.0125/GB/month (46% cheaper)
- Glacier Instant Retrieval: $0.004/GB/month (83% cheaper)

**Recommendation:** Not needed for educational project (low data volume)

---

## 6. Data Operations

### 6.1 Upload Workflow

**Process:**
1. EC2 instance fetches event data from API
2. For each event with image URL:
   a. Download image from external URL
   b. Validate image (format, size)
   c. Upload to S3 with encryption
   d. Store object key in event metadata

**Code Example:**
```python
import boto3
import requests

s3 = boto3.client('s3')

def upload_event_image(event_id, image_url, bucket='unievent-images-123456789'):
    """Download and upload event image to S3"""
    
    # Download image from API
    response = requests.get(image_url, timeout=10)
    response.raise_for_status()
    
    # Determine content type
    content_type = response.headers.get('Content-Type', 'image/jpeg')
    
    # Upload to S3
    s3.put_object(
        Bucket=bucket,
        Key=f'events/{event_id}.jpg',
        Body=response.content,
        ContentType=content_type,
        ServerSideEncryption='AES256',  # Enforce encryption
        Metadata={
            'event-id': event_id,
            'source-url': image_url,
            'fetch-date': datetime.utcnow().isoformat()
        }
    )
    
    return f's3://{bucket}/events/{event_id}.jpg'
```

### 6.2 Retrieval Workflow

**Process:**
1. User requests event page
2. Application retrieves event metadata (from cache or S3)
3. For each event, generate pre-signed URL for image
4. Render HTML with pre-signed URLs
5. User's browser fetches images directly from S3

**Code Example:**
```python
def get_event_display_data(events):
    """Add pre-signed image URLs to event data"""
    
    s3 = boto3.client('s3')
    bucket = 'unievent-images-123456789'
    
    for event in events:
        # Generate temporary URL
        event['image_url'] = s3.generate_presigned_url(
            'get_object',
            Params={'Bucket': bucket, 'Key': f"events/{event['id']}.jpg"},
            ExpiresIn=3600
        )
    
    return events
```

### 6.3 Validation and Error Handling

**Upload Validation:**
```python
def validate_image(image_data):
    """Validate image before upload"""
    
    # Check size (max 5MB)
    if len(image_data) > 5 * 1024 * 1024:
        raise ValueError("Image too large (max 5MB)")
    
    # Check format (basic)
    if not image_data.startswith(b'\xff\xd8\xff'):  # JPEG magic number
        if not image_data.startswith(b'\x89PNG'):    # PNG magic number
            raise ValueError("Invalid image format")
    
    return True
```

**Error Handling:**
```python
try:
    upload_event_image(event_id, image_url)
except requests.RequestException as e:
    logger.error(f"Failed to download image: {e}")
    # Use placeholder image or skip
except boto3.exceptions.S3UploadFailedError as e:
    logger.error(f"Failed to upload to S3: {e}")
    # Retry or alert
```

---

## 7. Performance Optimization

### 7.1 VPC Endpoint (Recommended)

**Purpose:** Private connection to S3, bypassing NAT Gateway

**Benefits:**
- No NAT Gateway data transfer charges
- Lower latency
- Traffic stays in AWS network

**Configuration:**
```bash
aws ec2 create-vpc-endpoint \
  --vpc-id vpc-xxxxxxxx \
  --service-name com.amazonaws.us-east-1.s3 \
  --route-table-ids rtb-xxxxxxxx \
  --vpc-endpoint-type Gateway
```

**Cost:** Free (Gateway endpoints)

### 7.2 Transfer Acceleration (Optional)

**Purpose:** Faster uploads over long distances

**Use Case:** Not needed (EC2 and S3 in same region)

**Cost:** Extra charge, not justified for this project

### 7.3 Multipart Upload

**Use Case:** Upload large files (>100MB) more efficiently

**Current Need:** Not required (event images typically < 5MB)

**Future Enhancement:** If storing video or large media

---

## 8. Cost Estimation

### 8.1 Storage Costs

**Assumptions:**
- 100 events
- Average image size: 500 KB
- Total storage: 100 × 0.5 MB = 50 MB

**Monthly Cost:**
- Storage: 0.05 GB × $0.023/GB = $0.00115/month
- GET requests: 1000 × $0.0004/1000 = $0.0004
- PUT requests: 100 × $0.005/1000 = $0.0005
- **Total: < $0.01/month** (negligible)

**Free Tier Allowance:**
- 5 GB storage (first 12 months)
- 20,000 GET requests
- 2,000 PUT requests

**Conclusion:** Entire project within Free Tier

### 8.2 Data Transfer Costs

**Outbound Data Transfer:**
- Scenario: 100 users, each views 10 events
- Image views: 1000 × 500 KB = 500 MB
- Cost: 0.5 GB × $0.09/GB = $0.045/month

**Free Tier:** 1 GB/month outbound (covers this usage)

**With VPC Endpoint:** No NAT Gateway charges for S3 traffic

---

## 9. Backup and Disaster Recovery

### 9.1 Durability

**S3 Standard:** 99.999999999% durability (11 nines)
- Designed to sustain loss of 2 facilities
- Data replicated across multiple AZs automatically

**No Additional Backup Needed:** S3 itself is the backup

### 9.2 Cross-Region Replication (Optional)

**Use Case:** Disaster recovery, compliance, lower latency

**Configuration:**
```json
{
  "Role": "arn:aws:iam::123456789:role/s3-replication-role",
  "Rules": [{
    "Status": "Enabled",
    "Priority": 1,
    "Filter": {"Prefix": "events/"},
    "Destination": {
      "Bucket": "arn:aws:s3:::unievent-images-replica-us-west-2",
      "StorageClass": "STANDARD_IA"
    }
  }]
}
```

**Recommendation:** Not needed for educational project (adds cost, complexity)

### 9.3 Versioning as Backup

**Current:** Versioning enabled

**Recovery Scenarios:**
- Accidental deletion: Restore deleted version
- Corrupted upload: Roll back to previous version
- Audit requirement: Review object history

---

## 10. Compliance and Best Practices

### 10.1 Security Best Practices

- ✅ Block all public access
- ✅ Encryption at rest (SSE-S3)
- ✅ Encryption in transit (HTTPS enforced)
- ✅ IAM-based access control (no bucket ACLs)
- ✅ Least privilege permissions
- ✅ Pre-signed URLs for temporary access
- ⚠️ Access logging (optional)
- ⚠️ MFA delete (optional, for production)

### 10.2 AWS Well-Architected Framework

**Security Pillar:**
- ✅ Data encrypted at rest and in transit
- ✅ Access controls properly configured

**Reliability Pillar:**
- ✅ 99.999999999% durability
- ✅ Multi-AZ replication (automatic)

**Performance Efficiency:**
- ✅ VPC endpoint reduces latency
- ✅ Pre-signed URLs for direct access

**Cost Optimization:**
- ✅ Free Tier utilization
- ⚠️ Lifecycle policies (future)

---

## Summary

The UniEvent S3 design provides:

- ✅ **Secure Storage:** Encryption, access control, private bucket
- ✅ **Reliable:** 99.999999999% durability, multi-AZ
- ✅ **Cost-Effective:** Within Free Tier limits
- ✅ **Scalable:** No capacity planning required
- ✅ **Accessible:** Pre-signed URLs for secure sharing

**Key Features:**
1. Private bucket with block public access
2. SSE-S3 encryption at rest
3. HTTPS enforcement for transit
4. IAM role-based access
5. Pre-signed URLs for user access
6. Versioning for data protection

---

<!-- TODO: Create S3 bucket with specified configuration -->
<!-- TODO: Test pre-signed URL generation -->
<!-- TODO: Verify VPC endpoint connectivity -->
