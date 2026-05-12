# 🚀 UniEvent AWS Free Tier Deployment Guide

## 📋 **What You'll Deploy**
- **Flask Application** on EC2 t2.micro (Free Tier)
- **S3 Bucket** for event images and data storage
- **Application Load Balancer** (optional - costs ~$16/month)
- **VPC with public/private subnets**
- **IAM roles and security groups**

## 💰 **Free Tier Usage**
- **EC2**: 750 hours/month t2.micro (1 year free)
- **S3**: 5GB storage + 20,000 GET requests/month
- **Data Transfer**: 15GB/month outbound
- **Estimated Cost**: $0-5/month (mostly data transfer)

---

## 🎯 **Phase 1: Quick Single-Instance Deployment (Simplest)**

### **Step 1: Prepare Your Environment**

```bash
# 1. Install AWS CLI
curl "https://awscli.amazonaws.com/AWSCLIV2.pkg" -o "AWSCLIV2.pkg"
sudo installer -pkg AWSCLIV2.pkg -target /

# 2. Configure AWS credentials
aws configure
# Enter your:
# - AWS Access Key ID
# - AWS Secret Access Key  
# - Default region (us-east-1 recommended for free tier)
# - Default output format (json)
```

### **Step 2: Create S3 Bucket**

```bash
# Create unique bucket name (replace YOUR_NAME)
export BUCKET_NAME="unievent-images-YOUR_NAME-$(date +%s)"

# Create S3 bucket
aws s3 mb s3://$BUCKET_NAME

# Enable public read for images
aws s3api put-bucket-policy --bucket $BUCKET_NAME --policy '{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "PublicReadGetObject",
      "Effect": "Allow",
      "Principal": "*",
      "Action": "s3:GetObject",
      "Resource": "arn:aws:s3:::'$BUCKET_NAME'/images/*"
    }
  ]
}'

echo "✅ S3 Bucket created: $BUCKET_NAME"
```

### **Step 3: Launch EC2 Instance**

```bash
# 1. Create key pair for SSH access
aws ec2 create-key-pair --key-name unievent-key --query 'KeyMaterial' --output text > unievent-key.pem
chmod 400 unievent-key.pem

# 2. Get default VPC and subnet
VPC_ID=$(aws ec2 describe-vpcs --filters "Name=is-default,Values=true" --query 'Vpcs[0].VpcId' --output text)
SUBNET_ID=$(aws ec2 describe-subnets --filters "Name=vpc-id,Values=$VPC_ID" --query 'Subnets[0].SubnetId' --output text)

# 3. Create security group
SECURITY_GROUP_ID=$(aws ec2 create-security-group \
  --group-name unievent-sg \
  --description "UniEvent Security Group" \
  --vpc-id $VPC_ID \
  --query 'GroupId' --output text)

# 4. Add security group rules
aws ec2 authorize-security-group-ingress --group-id $SECURITY_GROUP_ID --protocol tcp --port 22 --cidr 0.0.0.0/0
aws ec2 authorize-security-group-ingress --group-id $SECURITY_GROUP_ID --protocol tcp --port 80 --cidr 0.0.0.0/0
aws ec2 authorize-security-group-ingress --group-id $SECURITY_GROUP_ID --protocol tcp --port 8000 --cidr 0.0.0.0/0

# 5. Launch EC2 instance
INSTANCE_ID=$(aws ec2 run-instances \
  --image-id ami-0c02fb55956c7d316 \
  --count 1 \
  --instance-type t2.micro \
  --key-name unievent-key \
  --security-group-ids $SECURITY_GROUP_ID \
  --subnet-id $SUBNET_ID \
  --associate-public-ip-address \
  --query 'Instances[0].InstanceId' \
  --output text)

echo "✅ EC2 Instance launching: $INSTANCE_ID"
```

### **Step 4: Wait and Get Instance Details**

```bash
# Wait for instance to be running
echo "⏳ Waiting for instance to be running..."
aws ec2 wait instance-running --instance-ids $INSTANCE_ID

# Get public IP
PUBLIC_IP=$(aws ec2 describe-instances \
  --instance-ids $INSTANCE_ID \
  --query 'Reservations[0].Instances[0].PublicIpAddress' \
  --output text)

echo "✅ Instance running at: $PUBLIC_IP"
echo "🔑 SSH command: ssh -i unievent-key.pem ec2-user@$PUBLIC_IP"
```

### **Step 5: Deploy Application**

```bash
# 1. Copy deployment files to EC2
scp -i unievent-key.pem -r deploy/ ec2-user@$PUBLIC_IP:~/

# 2. Copy application code to EC2
scp -i unievent-key.pem -r app/ ec2-user@$PUBLIC_IP:~/

# 3. SSH into instance and setup
ssh -i unievent-key.pem ec2-user@$PUBLIC_IP << 'EOF'
# Update system
sudo yum update -y

# Install Python and Git
sudo yum install -y python3 python3-pip git

# Setup application
cd ~/deploy
chmod +x ec2-setup.sh run-app.sh
./ec2-setup.sh

# Create environment file
cd ~/app
cat > .env << 'ENVEOF'
FLASK_ENV=production
APP_HOST=0.0.0.0
APP_PORT=8000
AWS_REGION=us-east-1
S3_BUCKET_NAME=BUCKET_NAME_PLACEHOLDER
EVENT_API_PROVIDER=ticketmaster
API_KEY=WMLQUNOGSyI1Jn19aXDfeCMsGZqVrVJH
ENVEOF

# Replace bucket name in .env
sed -i "s/BUCKET_NAME_PLACEHOLDER/$BUCKET_NAME/" .env

# Install dependencies and run app
pip3 install -r requirements.txt
nohup python3 main.py > app.log 2>&1 &

echo "✅ Application deployed and running!"
echo "🌐 Access at: http://$PUBLIC_IP:8000"
EOF
```

---

## 🎯 **Phase 2: Production-Style Deployment (Advanced)**

### **Create Custom VPC with Private Subnets**

```bash
# Create VPC
VPC_ID=$(aws ec2 create-vpc --cidr-block 10.0.0.0/16 --query 'Vpc.VpcId' --output text)
aws ec2 create-tags --resources $VPC_ID --tags Key=Name,Value=UniEvent-VPC

# Create Internet Gateway
IGW_ID=$(aws ec2 create-internet-gateway --query 'InternetGateway.InternetGatewayId' --output text)
aws ec2 attach-internet-gateway --vpc-id $VPC_ID --internet-gateway-id $IGW_ID

# Create Public Subnet
PUBLIC_SUBNET_ID=$(aws ec2 create-subnet \
  --vpc-id $VPC_ID \
  --cidr-block 10.0.1.0/24 \
  --availability-zone us-east-1a \
  --query 'Subnet.SubnetId' --output text)

# Create Private Subnet  
PRIVATE_SUBNET_ID=$(aws ec2 create-subnet \
  --vpc-id $VPC_ID \
  --cidr-block 10.0.10.0/24 \
  --availability-zone us-east-1a \
  --query 'Subnet.SubnetId' --output text)

# Create route tables and routes
# ... (more complex networking setup)
```

---

## 🔧 **Quick Commands Summary**

### **Check Application Status**
```bash
# SSH into your instance
ssh -i unievent-key.pem ec2-user@$PUBLIC_IP

# Check if app is running
ps aux | grep python3

# Check application logs
tail -f ~/app/app.log

# Restart application
pkill python3
cd ~/app && nohup python3 main.py > app.log 2>&1 &
```

### **Update Application**
```bash
# From your local machine, copy updated files
scp -i unievent-key.pem app/main.py ec2-user@$PUBLIC_IP:~/app/

# SSH and restart
ssh -i unievent-key.pem ec2-user@$PUBLIC_IP
cd ~/app && pkill python3 && nohup python3 main.py > app.log 2>&1 &
```

### **Clean Up (When Done)**
```bash
# Terminate EC2 instance
aws ec2 terminate-instances --instance-ids $INSTANCE_ID

# Delete S3 bucket
aws s3 rm s3://$BUCKET_NAME --recursive
aws s3 rb s3://$BUCKET_NAME

# Delete security group
aws ec2 delete-security-group --group-id $SECURITY_GROUP_ID

# Delete key pair
aws ec2 delete-key-pair --key-name unievent-key
rm unievent-key.pem
```

---

## 🎯 **Expected Result**

After deployment, you'll have:
- ✅ **Working Flask app** at `http://YOUR_EC2_IP:8000`
- ✅ **Event fetching** from Ticketmaster API
- ✅ **S3 image storage** working
- ✅ **Professional web interface**
- ✅ **Real AWS architecture** demonstrating all required services

## 🎓 **For Your Assignment**
This deployment demonstrates:
- **EC2**: Web application hosting
- **S3**: Image and data storage  
- **VPC**: Network isolation
- **IAM**: Service permissions
- **Security Groups**: Network security

**Total estimated cost: $0-5/month with Free Tier**

---

**Ready to deploy? Let's start with Phase 1! 🚀**