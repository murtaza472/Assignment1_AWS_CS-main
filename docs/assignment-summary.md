# Assignment Summary

## Course Information
<!-- TODO: Fill in course name, code, semester -->
- **Course:** Cloud Computing Architecture
- **Assignment:** AWS-Based Event Management System Design
- **Submission Type:** Architecture Design + Implementation Prototype

## Assignment Objective

Design and justify a complete AWS-based cloud architecture for **UniEvent**, a scalable university event management system. The solution must demonstrate technical depth, security awareness, and architectural reasoning appropriate for a Cloud Architect role.

## Core Requirements

### Functional Requirements

1. **Web Application Deployment**
   - Multi-instance deployment on Amazon EC2
   - Instances must reside in **private subnets** (not publicly accessible)
   - Application must be accessible to users through secure routing

2. **Event Data Retrieval**
   - Periodic fetching from a selected **public Open API**
   - API must provide event-related data (e.g., concerts, sports, community events)
   - Fetching frequency should be configurable

3. **Data Processing and Storage**
   - Retrieved event data must be processed
   - Storage options: temporary (in-memory) or persistent (S3)
   - Design choice must be justified

4. **Image Storage**
   - Event posters/images must be stored in **Amazon S3**
   - Storage must be secure and access-controlled

5. **User Interface**
   - Display fetched events to users as "University Events"
   - Clean, functional web interface

### Non-Functional Requirements

1. **High Availability**
   - System must continue operating if one EC2 instance fails
   - No single point of failure

2. **Scalability**
   - Architecture must support horizontal scaling
   - Load must be distributed across instances

3. **Security**
   - Private subnet isolation for application servers
   - Secure API key management
   - Least privilege access control
   - Encrypted data storage

## Required AWS Services

The architecture **must** use and justify the following services:

1. **IAM (Identity and Access Management)**
   - Role-based access control
   - Service-to-service permissions
   - Least privilege principle

2. **VPC (Virtual Private Cloud)**
   - Network isolation
   - Public and private subnets
   - Security groups and NACLs

3. **EC2 (Elastic Compute Cloud)**
   - Multi-instance web application hosting
   - Private subnet deployment
   - Auto-scaling considerations

4. **S3 (Simple Storage Service)**
   - Event image storage
   - Optional event data storage
   - Access control and encryption

5. **ELB (Elastic Load Balancing)**
   - Traffic distribution across EC2 instances
   - Health checks and automatic failover
   - Public-facing entry point

## Deliverables

### 1. Architecture Documentation
- Complete AWS architecture design
- Service justifications
- Network topology
- Security model
- IAM policy design

### 2. Implementation Prototype
- Working Flask application (or equivalent)
- API integration
- S3 integration
- Deployment-ready code

### 3. Security Analysis
- Threat model
- Mitigation strategies
- Access control mechanisms

### 4. Deployment Guide
- Step-by-step AWS setup instructions
- Configuration details
- Testing procedures

### 5. Final Report
- Executive summary
- Architecture decisions
- Security justifications
- Lessons learned

## Design Constraints

- **EC2 instances are in private subnets:** Cannot be accessed directly from the internet
- **Public API selection:** Must be freely available with reasonable rate limits
- **No RDS requirement:** Database services are optional unless justified
- **Cost awareness:** Design should be cost-effective for educational purposes
- **AWS Free Tier:** Consider free tier eligibility where possible

## Evaluation Criteria

The solution will be evaluated on:
- **Architectural soundness:** Correct use of AWS services
- **Security posture:** Defense-in-depth, least privilege
- **Resilience:** Fault tolerance and recovery
- **Justification quality:** Clear reasoning for design decisions
- **Documentation clarity:** Professional, well-organized
- **Implementation quality:** Working prototype demonstrating concepts

## Success Criteria

A successful submission will:
1. Clearly explain how each required AWS service is used
2. Demonstrate understanding of private subnet architecture
3. Show secure API key and credential management
4. Prove fault tolerance through multi-instance design
5. Include working code that could be deployed to AWS
6. Provide professional-grade documentation

---

## Notes

- This assignment emphasizes **architecture design and justification** over complex application features
- The web application is a **vehicle to demonstrate cloud architecture**, not the primary focus
- **Security and resilience** are weighted heavily in evaluation
- **Clear communication** of technical decisions is essential

<!-- TODO: Confirm assignment requirements with course materials -->
<!-- TODO: Identify any additional university-specific requirements -->
