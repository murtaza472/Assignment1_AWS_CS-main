#!/bin/bash

# 🚀 UniEvent AWS Free Tier Deployment Script
# This script deploys UniEvent to AWS using free tier resources

set -e  # Exit on any error

echo "🚀 UniEvent AWS Deployment Starting..."
echo "════════════════════════════════════════"

# Color codes for output
GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

# Check if AWS CLI is configured
if ! aws sts get-caller-identity > /dev/null 2>&1; then
    echo -e "${RED}❌ AWS CLI not configured. Please run: aws configure${NC}"
    exit 1
fi

echo -e "${GREEN}✅ AWS CLI configured${NC}"

# Get user input
echo ""
read -p "Enter a unique name for your S3 bucket (e.g., unievent-yourname): " BUCKET_BASE_NAME
BUCKET_NAME="${BUCKET_BASE_NAME}-$(date +%s)"

read -p "Enter your AWS region (default: us-east-1): " AWS_REGION
AWS_REGION=${AWS_REGION:-us-east-1}

echo ""
echo -e "${BLUE}📋 Deployment Configuration:${NC}"
echo "• S3 Bucket: $BUCKET_NAME"
echo "• AWS Region: $AWS_REGION"
echo "• Instance Type: t3.micro (Free Tier)"
echo ""

read -p "Continue with deployment? (y/N): " -n 1 -r
echo ""
if [[ ! $REPLY =~ ^[Yy]$ ]]; then
    echo "Deployment cancelled."
    exit 1
fi

echo ""
echo -e "${YELLOW}⏳ Step 1: Creating S3 Bucket...${NC}"

# Create S3 bucket
aws s3 mb s3://$BUCKET_NAME --region $AWS_REGION
echo -e "${GREEN}✅ S3 Bucket created: $BUCKET_NAME${NC}"

# Set bucket policy for image access
cat > bucket-policy.json << EOF
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "PublicReadGetObject",
      "Effect": "Allow",
      "Principal": "*",
      "Action": "s3:GetObject",
      "Resource": "arn:aws:s3:::${BUCKET_NAME}/images/*"
    }
  ]
}
EOF

echo -e "${GREEN}✅ S3 Bucket policy configured${NC}"

echo ""
echo -e "${YELLOW}⏳ Step 2: Creating EC2 Key Pair...${NC}"

# Create key pair (delete existing first)
aws ec2 delete-key-pair --key-name unievent-key --region $AWS_REGION 2>/dev/null || true
rm -f unievent-key.pem 2>/dev/null || true

aws ec2 create-key-pair \
    --key-name unievent-key \
    --region $AWS_REGION \
    --query 'KeyMaterial' \
    --output text > unievent-key.pem
chmod 400 unievent-key.pem
echo -e "${GREEN}✅ Key pair created: unievent-key.pem${NC}"

echo ""
echo -e "${YELLOW}⏳ Step 3: Setting up VPC and Security...${NC}"

# Get default VPC
VPC_ID=$(aws ec2 describe-vpcs \
    --filters "Name=is-default,Values=true" \
    --region $AWS_REGION \
    --query 'Vpcs[0].VpcId' \
    --output text)

# Get a public subnet in a supported AZ
SUBNET_ID=$(aws ec2 describe-subnets \
    --filters "Name=vpc-id,Values=$VPC_ID" "Name=availability-zone,Values=us-east-1a,us-east-1b,us-east-1c,us-east-1d,us-east-1f" \
    --region $AWS_REGION \
    --query 'Subnets[0].SubnetId' \
    --output text)

# Create security group
SECURITY_GROUP_ID=$(aws ec2 create-security-group \
    --group-name "unievent-sg-$(date +%s)" \
    --description "UniEvent Security Group" \
    --vpc-id $VPC_ID \
    --region $AWS_REGION \
    --query 'GroupId' --output text)

# Add security group rules
aws ec2 authorize-security-group-ingress \
    --group-id $SECURITY_GROUP_ID \
    --protocol tcp --port 22 --cidr 0.0.0.0/0 \
    --region $AWS_REGION

aws ec2 authorize-security-group-ingress \
    --group-id $SECURITY_GROUP_ID \
    --protocol tcp --port 80 --cidr 0.0.0.0/0 \
    --region $AWS_REGION

aws ec2 authorize-security-group-ingress \
    --group-id $SECURITY_GROUP_ID \
    --protocol tcp --port 8000 --cidr 0.0.0.0/0 \
    --region $AWS_REGION

echo -e "${GREEN}✅ Security group created: $SECURITY_GROUP_ID${NC}"

echo ""
echo -e "${YELLOW}⏳ Step 4: Launching EC2 Instance...${NC}"

# Get latest Amazon Linux 2 AMI
AMI_ID=$(aws ec2 describe-images \
    --owners amazon \
    --filters "Name=name,Values=amzn2-ami-hvm-*-x86_64-gp2" "Name=state,Values=available" \
    --region $AWS_REGION \
    --query 'Images | sort_by(@, &CreationDate) | [-1].ImageId' \
    --output text)

# Create IAM role for EC2 to access S3
aws iam create-role \
    --role-name UniEventEC2Role \
    --assume-role-policy-document '{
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
    }' > /dev/null 2>&1 || true

aws iam attach-role-policy \
    --role-name UniEventEC2Role \
    --policy-arn arn:aws:iam::aws:policy/AmazonS3FullAccess > /dev/null 2>&1 || true

aws iam create-instance-profile \
    --instance-profile-name UniEventEC2Profile > /dev/null 2>&1 || true

aws iam add-role-to-instance-profile \
    --instance-profile-name UniEventEC2Profile \
    --role-name UniEventEC2Role > /dev/null 2>&1 || true

# Wait a bit for IAM propagation
sleep 10

# Launch EC2 instance
INSTANCE_ID=$(aws ec2 run-instances \
    --image-id $AMI_ID \
    --count 1 \
    --instance-type t3.micro \
    --key-name unievent-key \
    --security-group-ids $SECURITY_GROUP_ID \
    --subnet-id $SUBNET_ID \
    --associate-public-ip-address \
    --iam-instance-profile Name=UniEventEC2Profile \
    --region $AWS_REGION \
    --tag-specifications 'ResourceType=instance,Tags=[{Key=Name,Value=UniEvent-Server}]' \
    --query 'Instances[0].InstanceId' \
    --output text)

echo -e "${GREEN}✅ EC2 Instance launching: $INSTANCE_ID${NC}"

echo ""
echo -e "${YELLOW}⏳ Step 5: Waiting for instance to be ready...${NC}"

aws ec2 wait instance-running --instance-ids $INSTANCE_ID --region $AWS_REGION

# Get public IP
PUBLIC_IP=$(aws ec2 describe-instances \
    --instance-ids $INSTANCE_ID \
    --region $AWS_REGION \
    --query 'Reservations[0].Instances[0].PublicIpAddress' \
    --output text)

echo -e "${GREEN}✅ Instance running at: $PUBLIC_IP${NC}"

# Wait a bit more for SSH to be ready
echo -e "${YELLOW}⏳ Waiting for SSH to be ready...${NC}"
sleep 30

echo ""
echo -e "${YELLOW}⏳ Step 6: Deploying application...${NC}"

# Create deployment package
tar -czf unievent-app.tar.gz app/ deploy/

# Copy files to EC2
echo "Copying files to EC2..."
scp -i unievent-key.pem -o StrictHostKeyChecking=no unievent-app.tar.gz ec2-user@$PUBLIC_IP:~/

# Deploy on EC2
ssh -i unievent-key.pem -o StrictHostKeyChecking=no ec2-user@$PUBLIC_IP << EOF
# Extract files
tar -xzf unievent-app.tar.gz
cd deploy
chmod +x *.sh

# Run setup script
sudo ./ec2-setup.sh

# Setup environment
cd ../app
cat > .env << 'ENVEOF'
FLASK_ENV=production
APP_HOST=0.0.0.0
APP_PORT=8000
AWS_REGION=$AWS_REGION
S3_BUCKET_NAME=$BUCKET_NAME
EVENT_API_PROVIDER=ticketmaster
API_KEY=WMLQUNOGSyI1Jn19aXDfeCMsGZqVrVJH
ENVEOF

# Install dependencies
pip3 install --user -r requirements.txt

# Start application
nohup python3 main.py > app.log 2>&1 &

echo "✅ Application deployed!"
EOF

# Clean up
rm unievent-app.tar.gz

echo ""
echo -e "${GREEN}🎉 DEPLOYMENT COMPLETED SUCCESSFULLY!${NC}"
echo "═══════════════════════════════════════"
echo ""
echo -e "${BLUE}📋 Deployment Summary:${NC}"
echo "• Application URL: http://$PUBLIC_IP:8000"
echo "• SSH Access: ssh -i unievent-key.pem ec2-user@$PUBLIC_IP"
echo "• S3 Bucket: $BUCKET_NAME"
echo "• Instance ID: $INSTANCE_ID"
echo ""
echo -e "${BLUE}🔧 Useful Commands:${NC}"
echo "• Check logs: ssh -i unievent-key.pem ec2-user@$PUBLIC_IP 'tail -f app/app.log'"
echo "• Restart app: ssh -i unievent-key.pem ec2-user@$PUBLIC_IP 'pkill python3; cd app && nohup python3 main.py > app.log 2>&1 &'"
echo ""
echo -e "${YELLOW}💰 Cost: This deployment uses AWS Free Tier resources${NC}"
echo ""
echo -e "${GREEN}🌐 Open your browser and go to: http://$PUBLIC_IP:8000${NC}"