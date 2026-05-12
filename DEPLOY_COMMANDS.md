# 🚀 AWS Deployment Commands - Copy & Paste Ready

## Prerequisites
Make sure AWS CLI is installed and configured with your credentials.

## Option 1: Automated Script (Recommended)
```bash
# Make the script executable and run it
chmod +x deploy-to-aws.sh
./deploy-to-aws.sh
```

## Option 2: Manual Step-by-Step Commands

### Step 1: Configure AWS (if not done)
```bash
aws configure
```

### Step 2: Set Variables (Replace YOUR_NAME with your actual name)
```bash
export BUCKET_NAME="unievent-images-YOUR_NAME-$(date +%s)"
export AWS_REGION="us-east-1"
```

### Step 3: Create S3 Bucket
```bash
aws s3 mb s3://$BUCKET_NAME --region $AWS_REGION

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

aws s3api put-bucket-policy --bucket $BUCKET_NAME --policy file://bucket-policy.json
rm bucket-policy.json
echo "✅ S3 Bucket created: $BUCKET_NAME"
```

### Step 4: Create EC2 Key Pair
```bash
aws ec2 create-key-pair \
    --key-name unievent-key \
    --region $AWS_REGION \
    --query 'KeyMaterial' \
    --output text > unievent-key.pem
chmod 400 unievent-key.pem
echo "✅ Key pair created: unievent-key.pem"
```

### Step 5: Setup VPC and Security Group
```bash
VPC_ID=$(aws ec2 describe-vpcs \
    --filters "Name=is-default,Values=true" \
    --region $AWS_REGION \
    --query 'Vpcs[0].VpcId' \
    --output text)

SUBNET_ID=$(aws ec2 describe-subnets \
    --filters "Name=vpc-id,Values=$VPC_ID" \
    --region $AWS_REGION \
    --query 'Subnets[0].SubnetId' \
    --output text)

SECURITY_GROUP_ID=$(aws ec2 create-security-group \
    --group-name "unievent-sg-$(date +%s)" \
    --description "UniEvent Security Group" \
    --vpc-id $VPC_ID \
    --region $AWS_REGION \
    --query 'GroupId' --output text)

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

echo "✅ Security group created: $SECURITY_GROUP_ID"
```

### Step 6: Create IAM Role for S3 Access
```bash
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

sleep 10
echo "✅ IAM role created"
```

### Step 7: Launch EC2 Instance
```bash
AMI_ID=$(aws ec2 describe-images \
    --owners amazon \
    --filters "Name=name,Values=amzn2-ami-hvm-*-x86_64-gp2" "Name=state,Values=available" \
    --region $AWS_REGION \
    --query 'Images | sort_by(@, &CreationDate) | [-1].ImageId' \
    --output text)

INSTANCE_ID=$(aws ec2 run-instances \
    --image-id $AMI_ID \
    --count 1 \
    --instance-type t2.micro \
    --key-name unievent-key \
    --security-group-ids $SECURITY_GROUP_ID \
    --subnet-id $SUBNET_ID \
    --associate-public-ip-address \
    --iam-instance-profile Name=UniEventEC2Profile \
    --region $AWS_REGION \
    --tag-specifications 'ResourceType=instance,Tags=[{Key=Name,Value=UniEvent-Server}]' \
    --query 'Instances[0].InstanceId' \
    --output text)

echo "✅ EC2 Instance launching: $INSTANCE_ID"
```

### Step 8: Wait for Instance and Get IP
```bash
echo "⏳ Waiting for instance to be ready..."
aws ec2 wait instance-running --instance-ids $INSTANCE_ID --region $AWS_REGION

PUBLIC_IP=$(aws ec2 describe-instances \
    --instance-ids $INSTANCE_ID \
    --region $AWS_REGION \
    --query 'Reservations[0].Instances[0].PublicIpAddress' \
    --output text)

echo "✅ Instance running at: $PUBLIC_IP"
sleep 30
```

### Step 9: Deploy Application
```bash
tar -czf unievent-app.tar.gz app/ deploy/

scp -i unievent-key.pem -o StrictHostKeyChecking=no unievent-app.tar.gz ec2-user@$PUBLIC_IP:~/

ssh -i unievent-key.pem -o StrictHostKeyChecking=no ec2-user@$PUBLIC_IP << EOF
tar -xzf unievent-app.tar.gz
cd deploy
chmod +x *.sh
sudo ./ec2-setup.sh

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

pip3 install --user -r requirements.txt
nohup python3 main.py > app.log 2>&1 &
echo "✅ Application deployed!"
EOF

rm unievent-app.tar.gz

echo ""
echo "🎉 DEPLOYMENT COMPLETED!"
echo "• Application URL: http://$PUBLIC_IP:8000"
echo "• SSH Access: ssh -i unievent-key.pem ec2-user@$PUBLIC_IP"
```

## Quick Commands After Deployment

### Check Application Status
```bash
ssh -i unievent-key.pem ec2-user@$PUBLIC_IP 'tail -f app/app.log'
```

### Restart Application
```bash
ssh -i unievent-key.pem ec2-user@$PUBLIC_IP 'pkill python3; cd app && nohup python3 main.py > app.log 2>&1 &'
```

### Clean Up Resources (When Done)
```bash
aws ec2 terminate-instances --instance-ids $INSTANCE_ID --region $AWS_REGION
aws s3 rm s3://$BUCKET_NAME --recursive
aws s3 rb s3://$BUCKET_NAME --region $AWS_REGION
aws ec2 delete-security-group --group-id $SECURITY_GROUP_ID --region $AWS_REGION
aws ec2 delete-key-pair --key-name unievent-key --region $AWS_REGION
aws iam remove-role-from-instance-profile --instance-profile-name UniEventEC2Profile --role-name UniEventEC2Role
aws iam delete-instance-profile --instance-profile-name UniEventEC2Profile
aws iam detach-role-policy --role-name UniEventEC2Role --policy-arn arn:aws:iam::aws:policy/AmazonS3FullAccess
aws iam delete-role --role-name UniEventEC2Role
rm unievent-key.pem
```

## Quick Start (Just Run This)
```bash
# Option 1: Use the automated script
chmod +x deploy-to-aws.sh
./deploy-to-aws.sh

# Option 2: Quick manual deployment
export BUCKET_NAME="unievent-$(whoami)-$(date +%s)" && \
aws s3 mb s3://$BUCKET_NAME && \
aws ec2 create-key-pair --key-name unievent-key --query 'KeyMaterial' --output text > unievent-key.pem && \
chmod 400 unievent-key.pem && \
echo "Now run the full commands above or use the script!"
```