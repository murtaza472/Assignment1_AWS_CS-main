# ✅ Pre-Deployment Checklist

## 🔧 **Prerequisites**

### **1. AWS Account Setup**
- [ ] AWS Free Tier account active
- [ ] AWS CLI installed on your Mac
- [ ] AWS credentials configured

### **2. Check AWS CLI Installation**
```bash
# Check if AWS CLI is installed
aws --version

# If not installed, install it:
curl "https://awscli.amazonaws.com/AWSCLIV2.pkg" -o "AWSCLIV2.pkg"
sudo installer -pkg AWSCLIV2.pkg -target /
```

### **3. Configure AWS Credentials**
```bash
aws configure
```
Enter your:
- **AWS Access Key ID**: (from AWS Console → IAM → Users → Security Credentials)
- **AWS Secret Access Key**: (from same location)
- **Default region**: `us-east-1` (recommended for free tier)
- **Default output format**: `json`

### **4. Test AWS Access**
```bash
# This should show your account info
aws sts get-caller-identity
```

---

## 🚀 **Deployment Options**

### **Option 1: Automated Script (Recommended)**
```bash
cd /Users/maddy/Desktop/CODE/Assignment1_AWS_CE
./deploy-to-aws.sh
```

### **Option 2: Manual Step-by-Step**
Follow the detailed guide in `AWS_DEPLOYMENT_GUIDE.md`

---

## 💰 **Free Tier Limits**

| Service | Free Tier Limit | Your Usage | Cost if Exceeded |
|---------|----------------|------------|------------------|
| **EC2 t2.micro** | 750 hours/month | ~730 hours | $0.0116/hour |
| **S3 Storage** | 5GB | ~100MB | $0.023/GB |
| **Data Transfer** | 15GB/month | ~1-2GB | $0.09/GB |
| **Total Est. Cost** | **$0/month** | - | **Max $5/month** |

---

## 🎯 **What Gets Deployed**

✅ **Flask Application** (running on EC2)
✅ **S3 Bucket** (for event images)
✅ **Security Groups** (firewall rules)
✅ **IAM Roles** (secure S3 access)
✅ **Ticketmaster API** (event fetching)

---

## 🔍 **After Deployment**

### **Check Your Application**
1. Open browser to: `http://YOUR_EC2_IP:8000`
2. Verify events are loading from Ticketmaster
3. Check that images are stored in S3

### **Monitor Usage**
- **AWS Console** → **Billing** → **Free Tier** (check usage)
- **CloudWatch** → **EC2** → **Monitoring** (check performance)

### **Troubleshooting**
```bash
# SSH into your server
ssh -i unievent-key.pem ec2-user@YOUR_EC2_IP

# Check application logs
tail -f app/app.log

# Check if app is running
ps aux | grep python3

# Restart if needed
pkill python3
cd app && nohup python3 main.py > app.log 2>&1 &
```

---

## 🎓 **For Your Assignment**

This deployment demonstrates:
- ✅ **EC2**: Web application hosting
- ✅ **S3**: Image storage and data persistence
- ✅ **VPC**: Network security (using default VPC)
- ✅ **IAM**: Service-to-service authentication
- ✅ **Security Groups**: Network access control

**Perfect for showing your professor a working AWS deployment!**

---

## 🗑️ **Cleanup When Done**

```bash
# Get your instance ID and bucket name from deployment output, then:

# Terminate EC2 instance
aws ec2 terminate-instances --instance-ids YOUR_INSTANCE_ID

# Delete S3 bucket
aws s3 rm s3://YOUR_BUCKET_NAME --recursive
aws s3 rb s3://YOUR_BUCKET_NAME

# Delete key pair
aws ec2 delete-key-pair --key-name unievent-key
rm unievent-key.pem
```

**Total cleanup time: 2 minutes**
**Prevents any unexpected charges!**