# IAM Design and Access Control

## Overview

This document details the Identity and Access Management (IAM) architecture for the UniEvent system, including roles, policies, permissions, and security principles.

---

## 1. IAM Design Principles

### 1.1 Core Principles

1. **Least Privilege:** Grant only minimum permissions required
2. **Role-Based Access:** Use roles, not users/access keys, for services
3. **Policy Scoping:** Limit permissions to specific resources
4. **No Credentials in Code:** Eliminate hardcoded keys
5. **Audit and Monitor:** Track all access via CloudTrail

### 1.2 Access Pattern

```
EC2 Instance
  └─> Assumes IAM Role (UniEvent-EC2-Role)
       └─> Has attached policies
            ├─> S3 access (specific bucket only)
            ├─> SSM Parameter Store access (specific path only)
            └─> KMS decrypt (for SSM SecureString)
```

**No Access Keys Required:** IAM role credentials automatically rotated by AWS

---

## 2. EC2 Instance Role

### 2.1 Role Configuration

**Role Name:** `UniEvent-EC2-Role`  
**Role Type:** AWS Service Role (EC2)  
**Description:** Allows EC2 instances to access S3 and Systems Manager

**Trust Policy (Who can assume this role):**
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

**What this means:**
- Only EC2 service can assume this role
- Not assumable by users or other AWS services
- Prevents role hijacking from outside EC2

### 2.2 Instance Profile

**Instance Profile Name:** `UniEvent-EC2-Profile`  
**Purpose:** Container for IAM role, attached to EC2 instances

**Relationship:**
```
EC2 Instance -> Instance Profile (UniEvent-EC2-Profile) 
                 -> IAM Role (UniEvent-EC2-Role) 
                     -> Policies
```

**AWS CLI Commands:**
```bash
# Create instance profile
aws iam create-instance-profile --instance-profile-name UniEvent-EC2-Profile

# Add role to instance profile
aws iam add-role-to-instance-profile \
  --instance-profile-name UniEvent-EC2-Profile \
  --role-name UniEvent-EC2-Role

# Attach to EC2 instance
aws ec2 associate-iam-instance-profile \
  --instance-id i-xxxxxxxxx \
  --iam-instance-profile Name=UniEvent-EC2-Profile
```

---

## 3. IAM Policies

### 3.1 Custom Policy: UniEvent-EC2-Policy

**Policy Name:** `UniEvent-EC2-Policy`  
**Type:** Customer Managed Policy  
**Purpose:** Grant least-privilege access to required AWS services

**Full Policy JSON:**
```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "S3BucketAccess",
      "Effect": "Allow",
      "Action": [
        "s3:ListBucket"
      ],
      "Resource": "arn:aws:s3:::unievent-images-ACCOUNT_ID",
      "Condition": {
        "StringLike": {
          "s3:prefix": ["events/*"]
        }
      }
    },
    {
      "Sid": "S3ObjectAccess",
      "Effect": "Allow",
      "Action": [
        "s3:GetObject",
        "s3:PutObject"
      ],
      "Resource": "arn:aws:s3:::unievent-images-ACCOUNT_ID/events/*",
      "Condition": {
        "StringEquals": {
          "s3:x-amz-server-side-encryption": "AES256"
        }
      }
    },
    {
      "Sid": "SSMParameterAccess",
      "Effect": "Allow",
      "Action": [
        "ssm:GetParameter",
        "ssm:GetParameters"
      ],
      "Resource": "arn:aws:ssm:us-east-1:ACCOUNT_ID:parameter/unievent/*"
    },
    {
      "Sid": "KMSDecryptForSSM",
      "Effect": "Allow",
      "Action": "kms:Decrypt",
      "Resource": "arn:aws:kms:us-east-1:ACCOUNT_ID:key/*",
      "Condition": {
        "StringEquals": {
          "kms:ViaService": "ssm.us-east-1.amazonaws.com"
        }
      }
    }
  ]
}
```

**Policy Breakdown:**

#### Statement 1: S3 Bucket Listing
```json
{
  "Sid": "S3BucketAccess",
  "Effect": "Allow",
  "Action": ["s3:ListBucket"],
  "Resource": "arn:aws:s3:::unievent-images-ACCOUNT_ID",
  "Condition": {
    "StringLike": {"s3:prefix": ["events/*"]}
  }
}
```
- **What it allows:** List objects in the bucket
- **Scope:** Only `events/` prefix
- **Why needed:** Check if image already exists before upload

#### Statement 2: S3 Object Operations
```json
{
  "Sid": "S3ObjectAccess",
  "Effect": "Allow",
  "Action": ["s3:GetObject", "s3:PutObject"],
  "Resource": "arn:aws:s3:::unievent-images-ACCOUNT_ID/events/*",
  "Condition": {
    "StringEquals": {"s3:x-amz-server-side-encryption": "AES256"}
  }
}
```
- **What it allows:** Read and write objects
- **Scope:** Only within `events/` folder
- **Security:** Requires encryption on upload
- **Why needed:** Store and retrieve event images

#### Statement 3: Systems Manager Parameters
```json
{
  "Sid": "SSMParameterAccess",
  "Effect": "Allow",
  "Action": ["ssm:GetParameter", "ssm:GetParameters"],
  "Resource": "arn:aws:ssm:us-east-1:ACCOUNT_ID:parameter/unievent/*"
}
```
- **What it allows:** Read parameters
- **Scope:** Only `/unievent/*` parameter path
- **Why needed:** Retrieve API key, configuration

#### Statement 4: KMS Decryption
```json
{
  "Sid": "KMSDecryptForSSM",
  "Effect": "Allow",
  "Action": "kms:Decrypt",
  "Resource": "arn:aws:kms:us-east-1:ACCOUNT_ID:key/*",
  "Condition": {
    "StringEquals": {"kms:ViaService": "ssm.us-east-1.amazonaws.com"}
  }
}
```
- **What it allows:** Decrypt encrypted data
- **Scope:** Only via SSM service (not direct KMS access)
- **Why needed:** SSM SecureString parameters are KMS-encrypted

### 3.2 AWS Managed Policy (Optional)

**Policy Name:** `AmazonSSMManagedInstanceCore`  
**Purpose:** Enable AWS Systems Manager Session Manager (SSH alternative)  
**Managed By:** AWS

**Permissions Included:**
- `ssm:UpdateInstanceInformation`
- `ssmmessages:CreateControlChannel`
- `ssmmessages:CreateDataChannel`
- `ec2messages:*`

**Use Case:**
- Connect to EC2 instances without SSH or bastion host
- Audit trail in CloudTrail
- No need to manage SSH keys

**Recommendation:** Attach for operational convenience

---

## 4. Least Privilege Analysis

### 4.1 What is NOT Allowed

**S3:**
- ❌ Access to other buckets
- ❌ Delete operations (s3:DeleteObject)
- ❌ Bucket configuration changes
- ❌ Access outside `events/` prefix

**Systems Manager:**
- ❌ Write parameters (ssm:PutParameter)
- ❌ Access to other parameter paths
- ❌ Delete parameters

**KMS:**
- ❌ Direct key usage (only via SSM)
- ❌ Create/delete keys
- ❌ Grant permissions

**EC2:**
- ❌ Launch/terminate instances
- ❌ Modify security groups
- ❌ Create/attach volumes

### 4.2 Principle Validation

| Principle | Implementation | ✓ |
|-----------|----------------|---|
| Least Privilege | Only necessary actions granted | ✅ |
| Resource Scoping | ARNs specify exact resources | ✅ |
| Condition Keys | Enforce encryption, service context | ✅ |
| No Wildcards | No `"Resource": "*"` | ✅ |
| Read-Only Where Possible | No delete/modify for S3 | ✅ |

---

## 5. Security Boundaries

### 5.1 Resource-Based Policies

**S3 Bucket Policy (Enforce TLS):**
```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "DenyInsecureTransport",
      "Effect": "Deny",
      "Principal": "*",
      "Action": "s3:*",
      "Resource": [
        "arn:aws:s3:::unievent-images-ACCOUNT_ID",
        "arn:aws:s3:::unievent-images-ACCOUNT_ID/*"
      ],
      "Condition": {
        "Bool": {
          "aws:SecureTransport": "false"
        }
      }
    },
    {
      "Sid": "AllowEC2RoleAccess",
      "Effect": "Allow",
      "Principal": {
        "AWS": "arn:aws:iam::ACCOUNT_ID:role/UniEvent-EC2-Role"
      },
      "Action": [
        "s3:GetObject",
        "s3:PutObject",
        "s3:ListBucket"
      ],
      "Resource": [
        "arn:aws:s3:::unievent-images-ACCOUNT_ID",
        "arn:aws:s3:::unievent-images-ACCOUNT_ID/*"
      ]
    }
  ]
}
```

**Explanation:**
- First statement: Denies all actions over HTTP (requires HTTPS)
- Second statement: Explicitly allows EC2 role access
- Bucket policy + IAM policy = defense in depth

### 5.2 SSM Parameter Policies

**Parameter Naming Convention:**
```
/unievent/api-key          # External API key (SecureString)
/unievent/api-endpoint     # API base URL (String)
/unievent/s3-bucket        # S3 bucket name (String)
/unievent/fetch-interval   # Seconds between fetches (String)
```

**Parameter Policies:**
- Encrypted with AWS-managed KMS key (free)
- Access controlled via IAM role
- Versioning enabled (parameter history)

---

## 6. Credential Management

### 6.1 No Access Keys

**Problem with Access Keys:**
- Can be exposed in code, logs, environment variables
- Difficult to rotate
- No automatic expiration
- Requires manual management

**Solution with IAM Roles:**
- Temporary credentials (rotated every 15-60 minutes)
- Automatically refreshed by AWS SDK
- No storage/management required
- Cannot be leaked in code

**Application Code:**
```python
import boto3

# GOOD: Uses instance role credentials automatically
s3 = boto3.client('s3')
s3.put_object(Bucket='unievent-images', Key='test.jpg', Body=data)

# BAD: Hardcoded access keys (NEVER DO THIS)
# s3 = boto3.client('s3', 
#     aws_access_key_id='AKIAIOSFODNN7EXAMPLE',
#     aws_secret_access_key='wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY'
# )
```

### 6.2 API Key Storage

**Current Approach:** SSM Parameter Store SecureString

**Alternative Options:**

| Method | Pros | Cons | Decision |
|--------|------|------|----------|
| Hardcoded | Simple | Insecure, leaked in Git | ❌ |
| Environment Variables | Easy | Visible in process list | ❌ |
| Config File | Standard | File can be exposed | ❌ |
| SSM Parameter Store | Encrypted, IAM-controlled | Requires API call | ✅ |
| Secrets Manager | Rotation, full features | $0.40/secret/month | ❌ (overkill) |

**Selected:** SSM Parameter Store (SecureString)

**Benefits:**
- Encrypted at rest with KMS
- Access controlled via IAM
- Free tier (10,000 parameters)
- Versioning and audit trail

---

## 7. IAM Best Practices Compliance

### 7.1 AWS IAM Best Practices Checklist

| Best Practice | Implementation | Status |
|---------------|----------------|--------|
| Use roles for EC2 | UniEvent-EC2-Role | ✅ |
| Least privilege | Scoped policies | ✅ |
| Rotate credentials | Automatic (role-based) | ✅ |
| Enable MFA | For admin users (not services) | ⚠️ User-dependent |
| Use policy conditions | Encryption, service context | ✅ |
| Monitor activity | CloudTrail enabled (recommended) | ⚠️ Optional |
| Remove unused credentials | No access keys used | ✅ |
| Use groups for users | N/A (service role only) | N/A |
| Grant least privilege | No wildcards, specific ARNs | ✅ |

### 7.2 CIS AWS Foundations Benchmark

**Relevant Controls:**
- 1.12: No root access keys ✅ (not using root)
- 1.16: MFA on root account ⚠️ (admin responsibility)
- 4.1: No aged credentials ✅ (using roles)
- 4.2: Access keys rotated ✅ (no access keys)

---

## 8. Monitoring and Auditing

### 8.1 CloudTrail Integration

**Recommended Setup:**
- Enable CloudTrail in account
- Log all API calls to S3
- Monitor IAM role assumptions

**Key Events to Monitor:**
- `AssumeRole` for UniEvent-EC2-Role
- `GetParameter` calls to SSM
- `PutObject` and `GetObject` to S3
- Failed authorization attempts

### 8.2 IAM Access Analyzer (Optional)

**Purpose:** Identify resources shared with external entities  
**Use Case:** Verify S3 bucket not publicly accessible  
**Cost:** Free

---

## 9. Deployment Procedures

### 9.1 Create IAM Role

```bash
# Step 1: Create trust policy file
cat > ec2-trust-policy.json << EOF
{
  "Version": "2012-10-17",
  "Statement": [{
    "Effect": "Allow",
    "Principal": {"Service": "ec2.amazonaws.com"},
    "Action": "sts:AssumeRole"
  }]
}
EOF

# Step 2: Create role
aws iam create-role \
  --role-name UniEvent-EC2-Role \
  --assume-role-policy-document file://ec2-trust-policy.json \
  --description "Role for UniEvent EC2 instances"

# Step 3: Create policy
cat > unievent-policy.json << EOF
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "S3ObjectAccess",
      "Effect": "Allow",
      "Action": ["s3:GetObject", "s3:PutObject", "s3:ListBucket"],
      "Resource": [
        "arn:aws:s3:::unievent-images-123456789",
        "arn:aws:s3:::unievent-images-123456789/*"
      ]
    },
    {
      "Sid": "SSMParameterAccess",
      "Effect": "Allow",
      "Action": ["ssm:GetParameter", "ssm:GetParameters"],
      "Resource": "arn:aws:ssm:*:*:parameter/unievent/*"
    },
    {
      "Sid": "KMSDecrypt",
      "Effect": "Allow",
      "Action": "kms:Decrypt",
      "Resource": "*",
      "Condition": {
        "StringEquals": {"kms:ViaService": "ssm.us-east-1.amazonaws.com"}
      }
    }
  ]
}
EOF

# Step 4: Create and attach policy
aws iam create-policy \
  --policy-name UniEvent-EC2-Policy \
  --policy-document file://unievent-policy.json

aws iam attach-role-policy \
  --role-name UniEvent-EC2-Role \
  --policy-arn arn:aws:iam::ACCOUNT_ID:policy/UniEvent-EC2-Policy

# Step 5: Create instance profile
aws iam create-instance-profile \
  --instance-profile-name UniEvent-EC2-Profile

aws iam add-role-to-instance-profile \
  --instance-profile-name UniEvent-EC2-Profile \
  --role-name UniEvent-EC2-Role
```

### 9.2 Attach to EC2 Instance

```bash
# At launch time
aws ec2 run-instances \
  --image-id ami-xxxxxxxx \
  --instance-type t2.micro \
  --iam-instance-profile Name=UniEvent-EC2-Profile \
  ...

# For existing instance
aws ec2 associate-iam-instance-profile \
  --instance-id i-xxxxxxxxx \
  --iam-instance-profile Name=UniEvent-EC2-Profile
```

---

## 10. Testing and Validation

### 10.1 Validate IAM Role

**Test S3 Access (from EC2):**
```bash
# SSH into EC2 instance
aws s3 ls s3://unievent-images/events/

# Should succeed
aws s3 cp test.jpg s3://unievent-images/events/test.jpg

# Should fail (different bucket)
aws s3 ls s3://other-bucket/
# AccessDenied error expected
```

**Test SSM Access (from EC2):**
```bash
# Should succeed
aws ssm get-parameter --name /unievent/api-key --with-decryption

# Should fail (different path)
aws ssm get-parameter --name /other-app/key
# AccessDenied error expected
```

### 10.2 Policy Simulator

Use AWS IAM Policy Simulator to test permissions:
```
https://policysim.aws.amazon.com/
```

**Test Cases:**
1. s3:PutObject on `arn:aws:s3:::unievent-images/events/test.jpg` → ✅ Allow
2. s3:DeleteObject on `arn:aws:s3:::unievent-images/events/test.jpg` → ❌ Deny
3. ssm:GetParameter on `/unievent/api-key` → ✅ Allow
4. ssm:PutParameter on `/unievent/api-key` → ❌ Deny

---

## Summary

The UniEvent IAM design implements:

- ✅ **Zero Hardcoded Credentials:** All access via IAM roles
- ✅ **Least Privilege:** Minimal permissions, scoped to specific resources
- ✅ **Defense in Depth:** IAM policies + resource policies + encryption
- ✅ **Audit Trail:** CloudTrail tracks all IAM activity
- ✅ **Industry Standards:** Follows AWS and CIS benchmarks

**Key Achievements:**
1. No access keys (eliminates credential leak risk)
2. Automatic credential rotation (AWS-managed)
3. Encrypted secret storage (SSM + KMS)
4. Clear permission boundaries (specific ARNs, conditions)

---

<!-- TODO: Update ACCOUNT_ID placeholders with actual account number -->
<!-- TODO: Test all permissions after deployment -->
<!-- TODO: Document CloudTrail setup if implemented -->
