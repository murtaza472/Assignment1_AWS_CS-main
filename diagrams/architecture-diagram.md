# UniEvent Architecture Diagram

## Document Purpose

This document provides architecture diagrams for the UniEvent system in multiple formats:
1. **Mermaid diagrams** (can be rendered in GitHub, GitLab, or markdown viewers)
2. **ASCII art** for text-based viewing
3. **Instructions** for creating diagrams in draw.io or other tools

---

## Full Architecture (Assignment Submission)

This diagram shows the complete architecture suitable for assignment submission, demonstrating all required AWS services and best practices.

### Mermaid Diagram - Full Architecture

```mermaid
flowchart TB
    subgraph Internet["☁️ Internet"]
        Users["👥 Users"]
        ExtAPI["🌐 External Event API<br/>(Ticketmaster/Eventbrite)"]
    end

    subgraph VPC["🔷 UniEvent VPC (10.0.0.0/16)"]
        IGW["🚪 Internet Gateway"]
        
        subgraph PublicSubnets["Public Subnets"]
            subgraph AZ1Pub["📍 us-east-1a"]
                ALB1["⚖️ ALB Node"]
                NAT["🔀 NAT Gateway"]
            end
            subgraph AZ2Pub["📍 us-east-1b"]
                ALB2["⚖️ ALB Node"]
            end
        end
        
        subgraph PrivateSubnets["Private Subnets"]
            subgraph AZ1Priv["📍 us-east-1a (10.0.10.0/24)"]
                EC2A["🖥️ EC2 Instance 1<br/>Flask App<br/>t2.micro"]
            end
            subgraph AZ2Priv["📍 us-east-1b (10.0.20.0/24)"]
                EC2B["🖥️ EC2 Instance 2<br/>Flask App<br/>t2.micro"]
            end
        end
    end
    
    subgraph AWSServices["☁️ AWS Services (Same Region)"]
        S3["📦 S3 Bucket<br/>unievent-images<br/>(Private, Encrypted)"]
        SSM["🔐 SSM Parameter Store<br/>/unievent/*<br/>(API Keys, Config)"]
    end
    
    subgraph IAM["🛡️ IAM"]
        Role["👤 UniEvent-EC2-Role<br/>S3 + SSM Access"]
    end

    %% User traffic flow
    Users -->|"HTTP/HTTPS"| IGW
    IGW --> ALB1
    IGW --> ALB2
    
    %% ALB to EC2
    ALB1 -->|"Health Check<br/>Port 5000"| EC2A
    ALB1 -->|"Health Check<br/>Port 5000"| EC2B
    ALB2 -->|"Health Check<br/>Port 5000"| EC2A
    ALB2 -->|"Health Check<br/>Port 5000"| EC2B
    
    %% EC2 outbound (API calls)
    EC2A -->|"API Calls"| NAT
    EC2B -->|"API Calls"| NAT
    NAT --> IGW
    IGW -->|"Fetch Events"| ExtAPI
    
    %% EC2 to AWS Services
    EC2A <-->|"Store/Retrieve Images"| S3
    EC2B <-->|"Store/Retrieve Images"| S3
    EC2A -->|"Get API Keys"| SSM
    EC2B -->|"Get API Keys"| SSM
    
    %% IAM Role
    Role -.->|"Attached"| EC2A
    Role -.->|"Attached"| EC2B

    classDef vpc fill:#232f3e,color:#fff,stroke:#f90
    classDef public fill:#4caf50,color:#fff
    classDef private fill:#2196f3,color:#fff
    classDef aws fill:#ff9900,color:#000
    classDef security fill:#d32f2f,color:#fff
    
    class VPC vpc
    class PublicSubnets public
    class PrivateSubnets private
    class AWSServices aws
    class IAM security
```

---

## Minimal Deployable Version (Demo)

This is a cost-optimized version suitable for demonstration purposes while still meeting assignment requirements.

### Mermaid Diagram - Minimal Deployment

```mermaid
flowchart TB
    subgraph Internet["☁️ Internet"]
        Users["👥 Users"]
        ExtAPI["🌐 External Event API"]
    end

    subgraph VPC["🔷 UniEvent VPC (10.0.0.0/16)"]
        IGW["🚪 Internet Gateway"]
        
        subgraph PublicSubnet["📍 Public Subnet (10.0.1.0/24)"]
            ALB["⚖️ Application Load Balancer"]
            NAT["🔀 NAT Gateway"]
        end
        
        subgraph PrivateSubnet["📍 Private Subnet (10.0.10.0/24)"]
            EC2["🖥️ EC2 Instance<br/>t2.micro<br/>Flask App"]
        end
    end
    
    subgraph AWSServices["☁️ AWS Services"]
        S3["📦 S3 Bucket<br/>(Images)"]
        SSM["🔐 SSM Parameter Store"]
    end

    Users -->|"HTTP"| IGW
    IGW --> ALB
    ALB -->|"Port 5000"| EC2
    EC2 --> NAT
    NAT --> IGW
    IGW -->|"API Calls"| ExtAPI
    EC2 <--> S3
    EC2 --> SSM
```

**Note:** The minimal version uses a single EC2 instance. This saves cost but does NOT satisfy the fault tolerance requirement. Use only for initial testing—switch to multi-instance for assignment submission.

---

## Traffic Flow Diagrams

### Flow 1: User Accessing the Application

```mermaid
sequenceDiagram
    participant User as 👥 User Browser
    participant IGW as 🚪 Internet Gateway
    participant ALB as ⚖️ Load Balancer
    participant EC2 as 🖥️ EC2 Instance
    participant S3 as 📦 S3 Bucket
    
    User->>IGW: HTTP GET /
    IGW->>ALB: Forward to ALB
    ALB->>ALB: Select healthy target
    ALB->>EC2: Forward to EC2:5000
    EC2->>EC2: Render template
    EC2->>S3: Generate pre-signed URLs
    S3-->>EC2: Signed URLs returned
    EC2-->>ALB: HTML Response
    ALB-->>IGW: Forward response
    IGW-->>User: Display page
    User->>S3: Load images (pre-signed URLs)
    S3-->>User: Image data
```

### Flow 2: Fetching Events from External API

```mermaid
sequenceDiagram
    participant Cron as ⏰ Scheduled Task
    participant EC2 as 🖥️ EC2 Instance
    participant SSM as 🔐 SSM Parameter Store
    participant NAT as 🔀 NAT Gateway
    participant API as 🌐 External API
    participant S3 as 📦 S3 Bucket
    
    Cron->>EC2: Trigger fetch
    EC2->>SSM: GetParameter /unievent/api-key
    SSM-->>EC2: Decrypted API key
    EC2->>NAT: HTTPS request to API
    NAT->>API: Forward request
    API-->>NAT: Event data (JSON)
    NAT-->>EC2: Event data
    EC2->>EC2: Process & normalize data
    loop For each event image
        EC2->>NAT: Download image
        NAT->>API: Fetch image
        API-->>EC2: Image data
        EC2->>S3: Upload image (encrypted)
    end
    EC2->>S3: Save events.json
```

### Flow 3: Fault Tolerance (Instance Failure)

```mermaid
sequenceDiagram
    participant ALB as ⚖️ Load Balancer
    participant EC2A as 🖥️ EC2 Instance 1
    participant EC2B as 🖥️ EC2 Instance 2
    
    Note over ALB,EC2B: Normal Operation
    ALB->>EC2A: Health Check ✓
    ALB->>EC2B: Health Check ✓
    ALB->>EC2A: User Request (50%)
    ALB->>EC2B: User Request (50%)
    
    Note over EC2A: Instance 1 Fails!
    
    ALB->>EC2A: Health Check ✗ (1/3)
    ALB->>EC2B: Health Check ✓
    ALB->>EC2A: Health Check ✗ (2/3)
    ALB->>EC2B: Health Check ✓
    ALB->>EC2A: Health Check ✗ (3/3)
    
    Note over EC2A: Marked UNHEALTHY
    
    ALB->>EC2B: User Request (100%)
    ALB->>EC2B: User Request (100%)
    
    Note over ALB,EC2B: System remains available ✓
```

---

## ASCII Architecture Diagram

For environments that don't render Mermaid:

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                              INTERNET                                        │
│                                                                             │
│    👥 Users                                           🌐 External Event API │
│       │                                                        ▲            │
│       │ HTTP/HTTPS                                             │            │
│       ▼                                                        │            │
└───────┼────────────────────────────────────────────────────────┼────────────┘
        │                                                        │
┌───────┼────────────────────────────────────────────────────────┼────────────┐
│       │            VPC: UniEvent-VPC (10.0.0.0/16)             │            │
│       │                                                        │            │
│  ┌────▼────────────────────────────────────────────────────────┴──────┐    │
│  │                    🚪 Internet Gateway                              │    │
│  └────┬───────────────────────────────────────────────────────────────┘    │
│       │                                                                     │
│  ═════╪═══════════════════════════════════════════════════════════════     │
│       │              PUBLIC SUBNETS (Internet-Facing)                       │
│  ═════╪═══════════════════════════════════════════════════════════════     │
│       │                                                                     │
│  ┌────┴─────────────────────────────────────────────────────────────┐      │
│  │              ⚖️ Application Load Balancer (ALB)                   │      │
│  │              Security Group: 0.0.0.0/0 → Port 80                 │      │
│  │              Spans: us-east-1a + us-east-1b                      │      │
│  └────┬──────────────────────────────────┬──────────────────────────┘      │
│       │                                  │                                  │
│       │    ┌──────────────────┐         │                                  │
│       │    │  🔀 NAT Gateway   │         │                                  │
│       │    │  (us-east-1a)    │◄────────┼──────────────────┐               │
│       │    └────────┬─────────┘         │                  │               │
│       │             │ ▲                 │                  │               │
│  ═════╪═════════════╪═╪═════════════════╪══════════════════╪═══════════    │
│       │  PRIVATE    │ │  SUBNETS        │ (No Public IPs)  │               │
│  ═════╪═════════════╪═╪═════════════════╪══════════════════╪═══════════    │
│       │             │ │                 │                  │               │
│  ┌────▼─────────────┼─┼─────┐    ┌──────▼─────────────────┼──────┐        │
│  │  📍 us-east-1a   │ │     │    │  📍 us-east-1b         │      │        │
│  │  10.0.10.0/24    │ │     │    │  10.0.20.0/24          │      │        │
│  │                  │ │     │    │                        │      │        │
│  │  ┌───────────────┴─┴─┐   │    │   ┌────────────────────┴─┐    │        │
│  │  │ 🖥️ EC2 Instance 1 │   │    │   │ 🖥️ EC2 Instance 2    │    │        │
│  │  │   Flask App       │   │    │   │   Flask App          │    │        │
│  │  │   Port 5000       │   │    │   │   Port 5000          │    │        │
│  │  │   IAM: EC2-Role   │   │    │   │   IAM: EC2-Role      │    │        │
│  │  └─────────┬─────────┘   │    │   └──────────┬───────────┘    │        │
│  │            │             │    │              │                │        │
│  └────────────┼─────────────┘    └──────────────┼────────────────┘        │
│               │                                 │                          │
└───────────────┼─────────────────────────────────┼──────────────────────────┘
                │                                 │
                │  ┌──────────────────────────────┤
                │  │                              │
                ▼  ▼                              │
┌───────────────────────────────────┐   ┌────────▼─────────────────────────┐
│  📦 S3 Bucket                     │   │  🔐 SSM Parameter Store          │
│  unievent-images-{account-id}     │   │                                  │
│                                   │   │  /unievent/api-key (SecureString)│
│  ├── events/                      │   │  /unievent/api-endpoint          │
│  │   ├── evt-001.jpg             │   │  /unievent/s3-bucket             │
│  │   └── evt-002.jpg             │   │                                  │
│  └── data/                        │   │  KMS Encrypted ✓                │
│      └── events-latest.json       │   │                                  │
│                                   │   │                                  │
│  Private: Block Public Access ✓   │   └──────────────────────────────────┘
│  Encrypted: SSE-S3 ✓              │
└───────────────────────────────────┘

                    ┌──────────────────────────────────────┐
                    │  🛡️ IAM: UniEvent-EC2-Role            │
                    │                                      │
                    │  Permissions:                        │
                    │  • s3:GetObject, s3:PutObject        │
                    │  • ssm:GetParameter                  │
                    │  • kms:Decrypt (via SSM)             │
                    │                                      │
                    │  Attached to: Both EC2 Instances     │
                    └──────────────────────────────────────┘
```

---

## Detailed Component Diagram

### Components to Include

**VPC (Virtual Private Cloud)**
```
┌─── VPC: UniEvent-VPC (10.0.0.0/16) ────────────────────────────────┐
│                                                                      │
│  ┌─── Internet Gateway ───┐                                        │
│  │      (IGW)              │                                        │
│  └──────────┬──────────────┘                                        │
│             │                                                        │
│  ┌──────────▼──────────────────────────────────────────────────┐  │
│  │           Application Load Balancer                          │  │
│  │              (UniEvent-ALB)                                  │  │
│  │         Security Group: ALB-SG                               │  │
│  │         Inbound: 0.0.0.0/0:80,443                            │  │
│  └──────────┬──────────────────────┬──────────────────────────┘  │
│             │                       │                              │
│  ┌──────────┴──────┐     ┌─────────┴──────┐                      │
│  │  Public Subnet  │     │  Public Subnet  │                      │
│  │  (10.0.1.0/24)  │     │  (10.0.2.0/24)  │                      │
│  │   AZ: us-e-1a   │     │   AZ: us-e-1b   │                      │
│  │                  │     │                  │                      │
│  │  ┌──────────┐   │     │                  │                      │
│  │  │   NAT    │   │     │                  │                      │
│  │  │ Gateway  │   │     │                  │                      │
│  │  └────┬─────┘   │     │                  │                      │
│  └───────┼─────────┘     └──────────────────┘                      │
│          │                                                          │
│  ┌───────▼──────────────────────────────────────────────────────┐ │
│  │                      Route Tables                             │ │
│  │  Public RT: 0.0.0.0/0 -> IGW                                 │ │
│  │  Private RT: 0.0.0.0/0 -> NAT                                │ │
│  └───────────────────────────────────────────────────────────────┘ │
│                                                                     │
│  ┌──────────────────┐     ┌──────────────────┐                    │
│  │ Private Subnet   │     │ Private Subnet   │                    │
│  │ (10.0.10.0/24)   │     │ (10.0.20.0/24)   │                    │
│  │  AZ: us-e-1a     │     │  AZ: us-e-1b     │                    │
│  │                   │     │                   │                    │
│  │  ┌────────────┐  │     │  ┌────────────┐  │                    │
│  │  │ EC2 Inst 1 │  │     │  │ EC2 Inst 2 │  │                    │
│  │  │ (Flask App)│  │     │  │ (Flask App)│  │                    │
│  │  │ SG: App-SG │  │     │  │ SG: App-SG │  │                    │
│  │  │ Port: 5000 │  │     │  │ Port: 5000 │  │                    │
│  │  │            │  │     │  │            │  │                    │
│  │  │ IAM Role:  │  │     │  │ IAM Role:  │  │                    │
│  │  │ EC2-Role   │  │     │  │ EC2-Role   │  │                    │
│  │  └────────────┘  │     │  └────────────┘  │                    │
│  └──────────────────┘     └──────────────────┘                    │
│                                                                     │
└─────────────────────────────────────────────────────────────────────┘

   ┌──────────────┐         ┌──────────────────┐      ┌─────────────┐
   │  Amazon S3   │         │  SSM Parameter   │      │  External   │
   │  (Images)    │◄────────│     Store        │      │  Event API  │
   │              │         │   (API Keys)     │      │             │
   └──────────────┘         └──────────────────┘      └─────────────┘
```

---

## Traffic Flow Diagrams

### User Request Flow

```
1. User Browser
   │
   │ (HTTPS GET request)
   ▼
2. Internet
   │
   │ (Passes through)
   ▼
3. Internet Gateway
   │
   │ (Routes to public subnet)
   ▼
4. Application Load Balancer (Public Subnet)
   │
   │ (Health check: determines healthy targets)
   ├─── Target Group Health Status:
   │    ├─ EC2 Instance 1: healthy
   │    └─ EC2 Instance 2: healthy
   │
   │ (Round-robin distribution)
   ├──────┬──────┐
   │      │      │
   ▼      ▼      ▼
   50%    50%
   │      │
   ▼      ▼
5. EC2 Instance 1 OR Instance 2 (Private Subnet)
   │
   │ (Flask application processes request)
   ├─► Retrieves API key from SSM Parameter Store
   ├─► Fetches event data (from cache or S3)
   ├─► Generates S3 pre-signed URLs for images
   └─► Renders HTML template
   │
   │ (HTTP response)
   ▼
6. Response back through ALB
   │
   │
   ▼
7. Internet Gateway
   │
   │
   ▼
8. User Browser
   │
   │ (Browser renders page, fetches images)
   │
   ├─► Requests images from S3 pre-signed URLs
   │
   ▼
9. S3 Bucket (Direct access via pre-signed URL)
   │
   │ (Images downloaded)
   ▼
10. User Browser displays complete page
```

### Event Fetching Flow (Background Process)

```
1. Scheduled Task (Cron on EC2)
   │
   │ (Triggers event fetch script)
   ▼
2. EC2 Instance (Private Subnet)
   │
   │ (Needs API key)
   ├──► SSM Parameter Store
   │    │ (Retrieves /unievent/api-key)
   │    │ (KMS decrypts SecureString)
   │    └──► Returns decrypted API key
   │
   │ (Makes HTTP request with API key)
   ├──► NAT Gateway (Public Subnet)
   │    │
   │    ├──► Internet Gateway
   │    │    │
   │    │    └──► External Event API (Internet)
   │    │         │
   │    │         └──► Returns event data (JSON)
   │    │
   │    └──► Response routed back
   │
   │ (Process event data)
   ├─► Normalizes data format
   ├─► Extracts image URLs
   │
   │ (For each event image)
   ├──► Downloads image from external URL
   │    │ (via NAT Gateway)
   │    │
   │    └──► Uploads to S3 bucket
   │         │
   │         ├─► IAM Role authorizes s3:PutObject
   │         ├─► Encryption applied (SSE-S3)
   │         └─► Object stored: events/{event-id}.jpg
   │
   │ (Stores metadata)
   ├──► Option 1: In-memory cache (application variable)
   └──► Option 2: S3 JSON file (data/events-latest.json)
   │
   │ (Logs completion)
   └──► CloudWatch Logs (optional)
```

### Failure Scenario: EC2 Instance 1 Fails

```
Normal State:
   ALB
   ├──► EC2 Instance 1 (healthy) - 50% traffic
   └──► EC2 Instance 2 (healthy) - 50% traffic

t=0s: Instance 1 crashes
   ALB
   ├──► EC2 Instance 1 (responding) - 50% traffic
   └──► EC2 Instance 2 (healthy) - 50% traffic

t=30s: First health check fails
   ALB marks Instance 1 with 1 failed check
   ALB
   ├──► EC2 Instance 1 (warning) - still receiving traffic
   └──► EC2 Instance 2 (healthy)

t=60s: Second health check fails
   ALB marks Instance 1 with 2 failed checks
   ALB
   ├──► EC2 Instance 1 (warning) - still receiving traffic
   └──► EC2 Instance 2 (healthy)

t=90s: Third health check fails
   ALB marks Instance 1 as UNHEALTHY
   ALB
   ├──► EC2 Instance 1 (unhealthy) - NO TRAFFIC
   └──► EC2 Instance 2 (healthy) - 100% traffic

System continues operating normally ✅

Recovery:
   (Instance 1 restarted)
   
t=0s: First health check succeeds
   ALB marks Instance 1 with 1 success
   
t=30s: Second health check succeeds
   ALB marks Instance 1 as HEALTHY
   ALB
   ├──► EC2 Instance 1 (healthy) - 50% traffic restored
   └──► EC2 Instance 2 (healthy) - 50% traffic
```

---

## Security Boundaries

```
┌─────────────────────────────────────────────────────────┐
│                     Internet (Untrusted)                 │
└─────────────────┬───────────────────────────────────────┘
                  │
         ┌────────▼────────┐
         │ Security Layer 1 │
         │  Internet GW     │
         │  (NAT for public │
         │   IPs)           │
         └────────┬─────────┘
                  │
         ┌────────▼────────┐
         │ Security Layer 2 │
         │  ALB Security    │
         │  Group (ALB-SG)  │
         │  Allows: :80,443 │
         └────────┬─────────┘
                  │
    ┌─────────────┴─────────────┐
    │    Public Subnet Zone     │
    │  (Internet-facing only)   │
    └─────────────┬─────────────┘
                  │
         ┌────────▼────────┐
         │ Security Layer 3 │
         │  Network ACLs    │
         │  (Optional)      │
         └────────┬─────────┘
                  │
         ┌────────▼────────┐
         │ Security Layer 4 │
         │  EC2 App Security│
         │  Group (App-SG)  │
         │  Allows: ALB:5000│
         └────────┬─────────┘
                  │
    ┌─────────────▼─────────────┐
    │   Private Subnet Zone     │
    │ (Application instances)   │
    │   - No public IPs         │
    │   - Isolated from internet│
    └─────────────┬─────────────┘
                  │
         ┌────────▼────────┐
         │ Security Layer 5 │
         │  IAM Role        │
         │  (EC2-Role)      │
         │  Least privilege │
         └────────┬─────────┘
                  │
    ┌─────────────▼─────────────┐
    │     AWS Services          │
    │  - S3 (private bucket)    │
    │  - SSM (encrypted params) │
    └───────────────────────────┘
```

---

## Icon Legend for Visual Diagram

When creating a visual diagram, use these AWS Architecture Icons:

| Component | AWS Icon Name | Color |
|-----------|---------------|-------|
| VPC | Virtual Private Cloud | Blue |
| Internet Gateway | Internet Gateway | Orange |
| NAT Gateway | NAT Gateway | Orange |
| Application Load Balancer | Application Load Balancer | Orange |
| EC2 Instance | EC2 Instance | Orange |
| S3 Bucket | S3 Bucket | Green |
| Systems Manager | Systems Manager | Purple |
| Security Group | Security Group | Red |
| Route Table | Route Table | Blue |
| Subnet | Subnet | Blue (lighter) |
| IAM Role | IAM Role | Red/Pink |
| Users | Users | Orange |

**Connections:**
- Solid arrows: Active traffic flow
- Dashed arrows: On-demand or periodic access
- Red lines: Security boundaries
- Blue lines: Network routing

---

## Mermaid Diagram (Alternative)

For quick visualization in markdown-compatible tools:

```mermaid
graph TB
    subgraph Internet
        Users[👥 Users]
        ExtAPI[🌐 External Event API]
    end
    
    subgraph VPC[UniEvent VPC - 10.0.0.0/16]
        IGW[Internet Gateway]
        
        subgraph PublicAZ1[Public Subnet AZ-1a]
            ALB1[ALB Node 1]
            NAT[NAT Gateway]
        end
        
        subgraph PublicAZ2[Public Subnet AZ-1b]
            ALB2[ALB Node 2]
        end
        
        subgraph PrivateAZ1[Private Subnet AZ-1a]
            EC2-1[EC2 Instance 1<br/>Flask App]
        end
        
        subgraph PrivateAZ2[Private Subnet AZ-1b]
            EC2-2[EC2 Instance 2<br/>Flask App]
        end
    end
    
    subgraph AWSServices[AWS Services]
        S3[(S3 Bucket<br/>Event Images)]
        SSM[Systems Manager<br/>Parameter Store]
    end
    
    Users -->|HTTPS| IGW
    IGW --> ALB1
    IGW --> ALB2
    ALB1 --> EC2-1
    ALB1 --> EC2-2
    ALB2 --> EC2-1
    ALB2 --> EC2-2
    EC2-1 -->|API Calls| NAT
    EC2-2 -->|API Calls| NAT
    NAT --> IGW
    IGW --> ExtAPI
    EC2-1 <-->|IAM Auth| S3
    EC2-2 <-->|IAM Auth| S3
    EC2-1 -->|Read| SSM
    EC2-2 -->|Read| SSM
```

---

## Diagram Creation Instructions

### Using draw.io:

1. Open draw.io (diagrams.net)
2. Select "AWS Architecture" template
3. Drag and drop AWS icons as described above
4. Arrange components in layers (top to bottom: Internet → Public → Private → Services)
5. Connect components with arrows showing traffic flow
6. Add text labels for IP ranges, names, and security group rules
7. Use color coding:
   - Blue for VPC/network components
   - Orange for compute/load balancing
   - Green for storage
   - Red for security boundaries
8. Export as PNG or SVG for documentation

### Using Lucidchart:

1. Create new diagram with AWS Architecture shapes
2. Follow the text description layout above
3. Use AWS icon library for authenticity
4. Add legends and annotations
5. Export for report inclusion

### Using AWS Architecture Icons (PowerPoint/Visio):

1. Download AWS Architecture Icons from aws.amazon.com/architecture/icons
2. Create diagram in PowerPoint, Visio, or similar tool
3. Follow component placement as described
4. Save as high-resolution image

---

## Key Points to Emphasize in Visual Diagram

1. **EC2 instances in private subnets** (no public IP) - highlight with annotation
2. **ALB as single entry point** from internet - show clearly
3. **Multi-AZ deployment** - visually separate AZs
4. **Security group boundaries** - use dashed boxes or different colors
5. **IAM role attached to EC2** - show with icon/arrow
6. **Traffic flows** - use directional arrows
7. **Health checks** - optional: show with dotted line from ALB to EC2

---

<!-- TODO: Create visual diagram using preferred tool -->
<!-- TODO: Include diagram in final report -->
<!-- TODO: Ensure all components from assignment are visually represented -->
