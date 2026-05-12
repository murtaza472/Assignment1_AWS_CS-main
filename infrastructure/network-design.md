# VPC and Network Design

## Document Purpose

This document provides a **complete, deployable network design** for the UniEvent system. It explains each component, why it exists, and exactly how to configure it on AWS.

**Terminology:**
- **VPC** = Virtual Private Cloud (your isolated network in AWS)
- **CIDR** = Classless Inter-Domain Routing (IP address range notation)
- **Subnet** = A subdivision of a VPC's IP range
- **Route Table** = Rules that determine where network traffic is directed
- **IGW** = Internet Gateway (allows internet access to/from VPC)
- **NAT** = Network Address Translation (allows private subnets to access internet)
- **AZ** = Availability Zone (physically separate data centers)

---

## 1. Network Architecture Overview

### 1.1 The Core Problem We're Solving

**Assignment Requirement:** EC2 instances must be in private subnets (not directly accessible from the internet).

**Challenge:** If EC2 instances are private, how do users access the application?

**Solution:** 
- Users connect to the **Application Load Balancer (ALB)** in a public subnet
- ALB forwards traffic to EC2 instances in private subnets
- EC2 instances use **NAT Gateway** for outbound internet access (to call external APIs)

### 1.2 Network Diagram

```
                    ┌──────────────────────────────────────────────────────────┐
                    │                    INTERNET                               │
                    └────────────────────────┬─────────────────────────────────┘
                                             │
                                             ▼
┌────────────────────────────────────────────────────────────────────────────────────┐
│                              VPC: 10.0.0.0/16                                       │
│                                                                                     │
│    ┌───────────────────────────────────────────────────────────────────────────┐  │
│    │                        INTERNET GATEWAY                                    │  │
│    │                     (Attached to VPC)                                      │  │
│    └────────────────────────────┬──────────────────────────────────────────────┘  │
│                                 │                                                  │
│         ┌───────────────────────┴───────────────────────┐                         │
│         │            APPLICATION LOAD BALANCER           │                         │
│         │        (Spans public subnets in both AZs)      │                         │
│         │     DNS: unievent-alb-xxxxx.region.elb.aws     │                         │
│         └───────────┬───────────────────────┬───────────┘                         │
│                     │                       │                                      │
│    ┌────────────────▼──────────┐  ┌────────▼──────────────────┐                   │
│    │    PUBLIC SUBNET 1        │  │    PUBLIC SUBNET 2         │                   │
│    │    AZ: us-east-1a         │  │    AZ: us-east-1b          │                   │
│    │    CIDR: 10.0.1.0/24      │  │    CIDR: 10.0.2.0/24       │                   │
│    │                           │  │                            │                   │
│    │  ┌─────────────────────┐  │  │  (ALB node also here)      │                   │
│    │  │    NAT GATEWAY      │  │  │                            │                   │
│    │  │  (Elastic IP)       │  │  │                            │                   │
│    │  └──────────┬──────────┘  │  │                            │                   │
│    │             │              │  │                            │                   │
│    └─────────────┼──────────────┘  └────────────────────────────┘                   │
│                  │                                                                  │
│    ┌─────────────▼──────────────┐  ┌────────────────────────────┐                   │
│    │   PRIVATE SUBNET 1         │  │   PRIVATE SUBNET 2          │                   │
│    │   AZ: us-east-1a           │  │   AZ: us-east-1b            │                   │
│    │   CIDR: 10.0.10.0/24       │  │   CIDR: 10.0.20.0/24        │                   │
│    │                            │  │                             │                   │
│    │  ┌──────────────────────┐  │  │  ┌──────────────────────┐  │                   │
│    │  │  EC2 INSTANCE 1      │  │  │  │  EC2 INSTANCE 2      │  │                   │
│    │  │  Private IP only     │  │  │  │  Private IP only     │  │                   │
│    │  │  10.0.10.x           │  │  │  │  10.0.20.x           │  │                   │
│    │  │  (Flask App)         │  │  │  │  (Flask App)         │  │                   │
│    │  └──────────────────────┘  │  │  └──────────────────────┘  │                   │
│    │                            │  │                             │                   │
│    └────────────────────────────┘  └─────────────────────────────┘                   │
│                                                                                     │
└─────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 2. VPC Configuration

### 2.1 VPC Specification

| Parameter | Value | Explanation |
|-----------|-------|-------------|
| **Name** | UniEvent-VPC | Descriptive name for identification |
| **CIDR Block** | 10.0.0.0/16 | Provides 65,536 IP addresses |
| **DNS Hostnames** | Enabled | Allows instances to have DNS names |
| **DNS Support** | Enabled | Allows DNS resolution within VPC |
| **Tenancy** | Default | Shared hardware (cost-effective) |

### 2.2 Why 10.0.0.0/16?

- **RFC 1918 private range:** Not routable on the public internet
- **/16 is large enough:** Room for multiple subnets and future growth
- **Standard practice:** Commonly used in AWS architectures
- **No conflicts:** Unlikely to overlap with other networks you might connect

### 2.3 AWS Console Steps to Create VPC

```
1. Go to VPC Console → "Your VPCs" → "Create VPC"
2. Select "VPC only" (we'll create subnets separately)
3. Name: UniEvent-VPC
4. IPv4 CIDR: 10.0.0.0/16
5. Tenancy: Default
6. Click "Create VPC"
```

**AWS CLI:**
```bash
aws ec2 create-vpc \
  --cidr-block 10.0.0.0/16 \
  --tag-specifications 'ResourceType=vpc,Tags=[{Key=Name,Value=UniEvent-VPC}]'
```

---

## 3. Subnet Design

### 3.1 Subnet Allocation Table

| Subnet Name | Type | CIDR | AZ | Available IPs | Purpose |
|-------------|------|------|-----|---------------|---------|
| UniEvent-Public-1a | Public | 10.0.1.0/24 | us-east-1a | 251 | ALB, NAT Gateway |
| UniEvent-Public-1b | Public | 10.0.2.0/24 | us-east-1b | 251 | ALB |
| UniEvent-Private-1a | Private | 10.0.10.0/24 | us-east-1a | 251 | EC2 Instance 1 |
| UniEvent-Private-1b | Private | 10.0.20.0/24 | us-east-1b | 251 | EC2 Instance 2 |

### 3.2 Why Two Availability Zones?

**Requirement:** System must continue operating if one EC2 instance fails.

**Solution:** Deploy instances in different AZs so that:
- If AZ-1a fails, instance in AZ-1b continues serving traffic
- ALB automatically routes traffic to healthy instances
- No single point of failure at the AZ level

### 3.3 Public vs. Private Subnets Explained

**Public Subnet Characteristics:**
- Route table has route to Internet Gateway (0.0.0.0/0 → IGW)
- Resources can have public IP addresses
- Resources are directly accessible from the internet (if security groups allow)
- **Used for:** ALB, NAT Gateway

**Private Subnet Characteristics:**
- Route table has route to NAT Gateway (0.0.0.0/0 → NAT)
- Resources have only private IP addresses
- Resources CANNOT be reached from the internet directly
- Resources CAN reach the internet (outbound) via NAT
- **Used for:** EC2 application instances

### 3.4 AWS CLI Commands to Create Subnets

```bash
# Public Subnet 1
aws ec2 create-subnet \
  --vpc-id vpc-XXXXXXXXX \
  --cidr-block 10.0.1.0/24 \
  --availability-zone us-east-1a \
  --tag-specifications 'ResourceType=subnet,Tags=[{Key=Name,Value=UniEvent-Public-1a}]'

# Public Subnet 2
aws ec2 create-subnet \
  --vpc-id vpc-XXXXXXXXX \
  --cidr-block 10.0.2.0/24 \
  --availability-zone us-east-1b \
  --tag-specifications 'ResourceType=subnet,Tags=[{Key=Name,Value=UniEvent-Public-1b}]'

# Private Subnet 1
aws ec2 create-subnet \
  --vpc-id vpc-XXXXXXXXX \
  --cidr-block 10.0.10.0/24 \
  --availability-zone us-east-1a \
  --tag-specifications 'ResourceType=subnet,Tags=[{Key=Name,Value=UniEvent-Private-1a}]'

# Private Subnet 2
aws ec2 create-subnet \
  --vpc-id vpc-XXXXXXXXX \
  --cidr-block 10.0.20.0/24 \
  --availability-zone us-east-1b \
  --tag-specifications 'ResourceType=subnet,Tags=[{Key=Name,Value=UniEvent-Private-1b}]'
```

---

## 4. Internet Gateway

### 4.1 What is an Internet Gateway?

An Internet Gateway (IGW) is a horizontally scaled, redundant, and highly available VPC component that allows communication between your VPC and the internet.

**It provides:**
- A target in your route tables for internet-routable traffic
- Network address translation (NAT) for instances with public IP addresses

### 4.2 Configuration

```bash
# Create Internet Gateway
aws ec2 create-internet-gateway \
  --tag-specifications 'ResourceType=internet-gateway,Tags=[{Key=Name,Value=UniEvent-IGW}]'

# Attach to VPC
aws ec2 attach-internet-gateway \
  --internet-gateway-id igw-XXXXXXXXX \
  --vpc-id vpc-XXXXXXXXX
```

---

## 5. NAT Gateway

### 5.1 Why Do We Need a NAT Gateway?

**Problem:** EC2 instances in private subnets need to:
- Call external event APIs to fetch data
- Download software updates
- Access AWS services (S3, SSM)

**But:** Private instances have no public IP, so they can't initiate internet connections.

**Solution:** NAT Gateway performs network address translation:
1. Private instance sends request to NAT Gateway
2. NAT Gateway replaces source IP with its own public IP
3. Request goes to internet
4. Response returns to NAT Gateway
5. NAT Gateway forwards response to private instance

### 5.2 NAT Gateway Configuration

**Location:** Public subnet (must have internet access)

**Requires:** Elastic IP (static public IP address)

```bash
# Allocate Elastic IP
aws ec2 allocate-address --domain vpc

# Create NAT Gateway in Public Subnet 1
aws ec2 create-nat-gateway \
  --subnet-id subnet-PUBLIC-1a \
  --allocation-id eipalloc-XXXXXXXXX \
  --tag-specifications 'ResourceType=natgateway,Tags=[{Key=Name,Value=UniEvent-NAT}]'
```

### 5.3 NAT Gateway Costs

**Important for students:** NAT Gateway is the most expensive component.

| Cost Type | Price (us-east-1) | Monthly Estimate |
|-----------|-------------------|------------------|
| Hourly charge | $0.045/hour | ~$32.40 |
| Data processing | $0.045/GB | Variable |

**Cost-Saving Tip:** For demo/testing, you can:
- Delete NAT Gateway when not actively testing API calls
- Use NAT Instance (t2.micro) instead (~$8/month)
- Events can be fetched once and cached

---

## 6. Route Tables

### 6.1 Understanding Route Tables

A route table contains rules (routes) that determine where network traffic is directed.

Every subnet must be associated with a route table. If not explicitly associated, it uses the VPC's main route table.

### 6.2 Public Route Table

**Purpose:** Allow resources in public subnets to reach and be reached from the internet.

| Destination | Target | Explanation |
|-------------|--------|-------------|
| 10.0.0.0/16 | local | Traffic within VPC stays in VPC |
| 0.0.0.0/0 | igw-XXXXXX | All other traffic goes to Internet Gateway |

**Associate with:** UniEvent-Public-1a, UniEvent-Public-1b

```bash
# Create Public Route Table
aws ec2 create-route-table \
  --vpc-id vpc-XXXXXXXXX \
  --tag-specifications 'ResourceType=route-table,Tags=[{Key=Name,Value=UniEvent-Public-RT}]'

# Add route to Internet Gateway
aws ec2 create-route \
  --route-table-id rtb-PUBLIC \
  --destination-cidr-block 0.0.0.0/0 \
  --gateway-id igw-XXXXXXXXX

# Associate with public subnets
aws ec2 associate-route-table --route-table-id rtb-PUBLIC --subnet-id subnet-PUBLIC-1a
aws ec2 associate-route-table --route-table-id rtb-PUBLIC --subnet-id subnet-PUBLIC-1b
```

### 6.3 Private Route Table

**Purpose:** Allow resources in private subnets to reach the internet (outbound only) via NAT.

| Destination | Target | Explanation |
|-------------|--------|-------------|
| 10.0.0.0/16 | local | Traffic within VPC stays in VPC |
| 0.0.0.0/0 | nat-XXXXXX | All other traffic goes to NAT Gateway |

**Associate with:** UniEvent-Private-1a, UniEvent-Private-1b

```bash
# Create Private Route Table
aws ec2 create-route-table \
  --vpc-id vpc-XXXXXXXXX \
  --tag-specifications 'ResourceType=route-table,Tags=[{Key=Name,Value=UniEvent-Private-RT}]'

# Add route to NAT Gateway
aws ec2 create-route \
  --route-table-id rtb-PRIVATE \
  --destination-cidr-block 0.0.0.0/0 \
  --nat-gateway-id nat-XXXXXXXXX

# Associate with private subnets
aws ec2 associate-route-table --route-table-id rtb-PRIVATE --subnet-id subnet-PRIVATE-1a
aws ec2 associate-route-table --route-table-id rtb-PRIVATE --subnet-id subnet-PRIVATE-1b
```

---

## 7. Security Groups

### 7.1 What are Security Groups?

Security Groups act as virtual firewalls for EC2 instances and other resources. They control inbound and outbound traffic at the instance level.

**Key Characteristics:**
- **Stateful:** If you allow inbound traffic, return traffic is automatically allowed
- **Default deny:** If no rule allows traffic, it's denied
- **Rules are additive:** Multiple rules combine (cannot explicitly deny)

### 7.2 ALB Security Group (UniEvent-ALB-SG)

**Purpose:** Control what traffic can reach the load balancer

**Inbound Rules:**
| Type | Protocol | Port | Source | Purpose |
|------|----------|------|--------|---------|
| HTTP | TCP | 80 | 0.0.0.0/0 | Allow web traffic from anywhere |
| HTTPS | TCP | 443 | 0.0.0.0/0 | Allow secure web traffic (optional) |

**Outbound Rules:**
| Type | Protocol | Port | Destination | Purpose |
|------|----------|------|-------------|---------|
| Custom TCP | TCP | 5000 | App-SG | Forward to application instances |

### 7.3 Application Security Group (UniEvent-App-SG)

**Purpose:** Control what traffic can reach EC2 instances

**Inbound Rules:**
| Type | Protocol | Port | Source | Purpose |
|------|----------|------|--------|---------|
| Custom TCP | TCP | 5000 | ALB-SG | Accept traffic from ALB only |

**Outbound Rules:**
| Type | Protocol | Port | Destination | Purpose |
|------|----------|------|-------------|---------|
| HTTPS | TCP | 443 | 0.0.0.0/0 | API calls, S3, AWS services |

**Why this is secure:**
- EC2 instances only accept traffic from the ALB (no direct internet access)
- Outbound is limited to HTTPS (encrypted communication only)
- Even if an attacker knows the private IP, they can't reach it

### 7.4 AWS CLI Commands

```bash
# Create ALB Security Group
aws ec2 create-security-group \
  --group-name UniEvent-ALB-SG \
  --description "Security group for UniEvent ALB" \
  --vpc-id vpc-XXXXXXXXX

# Allow HTTP inbound to ALB
aws ec2 authorize-security-group-ingress \
  --group-id sg-ALB \
  --protocol tcp \
  --port 80 \
  --cidr 0.0.0.0/0

# Create App Security Group
aws ec2 create-security-group \
  --group-name UniEvent-App-SG \
  --description "Security group for UniEvent EC2 instances" \
  --vpc-id vpc-XXXXXXXXX

# Allow traffic from ALB to EC2 (port 5000)
aws ec2 authorize-security-group-ingress \
  --group-id sg-APP \
  --protocol tcp \
  --port 5000 \
  --source-group sg-ALB
```

---

## 8. Traffic Flow Summary

### 8.1 User Accessing Web Application

```
User (Internet)
    │
    ▼
Internet Gateway (IGW)
    │
    ▼
Application Load Balancer (Public Subnet)
    │ Security Group allows 0.0.0.0/0 on port 80
    ▼
EC2 Instance (Private Subnet)
    │ Security Group allows only ALB on port 5000
    ▼
Flask App processes request
    │
    ▼
Response returns via same path
```

### 8.2 EC2 Calling External API

```
EC2 Instance (Private Subnet)
    │
    ▼
Private Route Table → NAT Gateway
    │
    ▼
NAT Gateway (Public Subnet with Elastic IP)
    │
    ▼
Internet Gateway
    │
    ▼
External Event API (Internet)
    │
    ▼
Response returns via same path
```

### 8.3 EC2 Accessing S3

```
EC2 Instance (Private Subnet)
    │ boto3 uses IAM role credentials
    ▼
S3 API Request (via NAT Gateway or VPC Endpoint)
    │
    ▼
S3 Bucket (AWS-managed, regional service)
    │ Verifies IAM permissions
    ▼
Response returns to EC2
```

---

## 9. Deployment Checklist

Use this checklist when deploying the network:

- [ ] Create VPC (10.0.0.0/16)
- [ ] Create Internet Gateway
- [ ] Attach Internet Gateway to VPC
- [ ] Create Public Subnet 1 (10.0.1.0/24 in AZ-1a)
- [ ] Create Public Subnet 2 (10.0.2.0/24 in AZ-1b)
- [ ] Create Private Subnet 1 (10.0.10.0/24 in AZ-1a)
- [ ] Create Private Subnet 2 (10.0.20.0/24 in AZ-1b)
- [ ] Allocate Elastic IP for NAT Gateway
- [ ] Create NAT Gateway in Public Subnet 1
- [ ] Create Public Route Table with IGW route
- [ ] Associate Public Route Table with both public subnets
- [ ] Create Private Route Table with NAT route
- [ ] Associate Private Route Table with both private subnets
- [ ] Create ALB Security Group (allow 80/443 from 0.0.0.0/0)
- [ ] Create App Security Group (allow 5000 from ALB-SG)

---

## 10. Common Questions

**Q: Why can't EC2 be in public subnets?**
A: The assignment specifically requires EC2 instances in private subnets. This is also a security best practice—reduces attack surface.

**Q: Do I need NAT Gateway in both AZs?**
A: For high availability, yes. For demo/cost savings, one is acceptable but creates a single point of failure for outbound traffic.

**Q: What if I skip the NAT Gateway?**
A: EC2 instances won't be able to call external APIs or access AWS services via the internet. You'd need VPC Endpoints instead.

**Q: Is there a cheaper alternative to NAT Gateway?**
A: Yes, NAT Instance (a small EC2 instance configured for NAT). Less reliable but costs ~$8/month vs ~$32/month.
