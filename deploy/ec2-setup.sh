#!/bin/bash
# ==================================================================
# UniEvent EC2 Setup Script
# ==================================================================
# This script prepares an Amazon Linux 2 or Ubuntu EC2 instance
# for running the UniEvent Flask application.
#
# Usage:
#   1. SSH into your EC2 instance
#   2. Download this script: wget <script-url> or copy/paste content
#   3. Make it executable: chmod +x ec2-setup.sh
#   4. Run it: sudo ./ec2-setup.sh
#
# This script will:
#   - Update system packages
#   - Install Python 3.9+
#   - Install pip and virtualenv
#   - Install Git (for cloning repository)
#   - Install Nginx (as reverse proxy)
#   - Create application directory structure
#   - Set up basic security (firewall rules)
# ==================================================================

set -e  # Exit on any error

echo "========================================"
echo "UniEvent EC2 Setup Script"
echo "========================================"

# Detect OS
if [ -f /etc/os-release ]; then
    . /etc/os-release
    OS=$ID
else
    echo "Cannot detect OS. Exiting."
    exit 1
fi

echo "Detected OS: $OS"

# ==================================================================
# STEP 1: Update System Packages
# ==================================================================

echo ""
echo "Step 1: Updating system packages..."

if [ "$OS" = "amzn" ] || [ "$OS" = "rhel" ] || [ "$OS" = "centos" ]; then
    # Amazon Linux 2 or RHEL-based
    sudo yum update -y
    echo "✓ System packages updated (yum)"
    
elif [ "$OS" = "ubuntu" ] || [ "$OS" = "debian" ]; then
    # Ubuntu or Debian-based
    sudo apt-get update -y
    sudo apt-get upgrade -y
    echo "✓ System packages updated (apt)"
else
    echo "Unsupported OS: $OS"
    exit 1
fi

# ==================================================================
# STEP 2: Install Python 3.9+
# ==================================================================

echo ""
echo "Step 2: Installing Python 3..."

if [ "$OS" = "amzn" ] || [ "$OS" = "rhel" ] || [ "$OS" = "centos" ]; then
    # Amazon Linux 2
    sudo yum install -y python3 python3-pip python3-devel
    
elif [ "$OS" = "ubuntu" ] || [ "$OS" = "debian" ]; then
    # Ubuntu
    sudo apt-get install -y python3 python3-pip python3-venv python3-dev
fi

# Verify Python installation
python3 --version
pip3 --version
echo "✓ Python 3 installed"

# ==================================================================
# STEP 3: Install Virtual Environment Tools
# ==================================================================

echo ""
echo "Step 3: Installing virtualenv..."

pip3 install --user virtualenv
echo "✓ virtualenv installed"

# ==================================================================
# STEP 4: Install Git
# ==================================================================

echo ""
echo "Step 4: Installing Git..."

if [ "$OS" = "amzn" ] || [ "$OS" = "rhel" ] || [ "$OS" = "centos" ]; then
    sudo yum install -y git
elif [ "$OS" = "ubuntu" ] || [ "$OS" = "debian" ]; then
    sudo apt-get install -y git
fi

git --version
echo "✓ Git installed"

# ==================================================================
# STEP 5: Install Nginx (Optional - for production)
# ==================================================================

echo ""
echo "Step 5: Installing Nginx..."

if [ "$OS" = "amzn" ] || [ "$OS" = "rhel" ] || [ "$OS" = "centos" ]; then
    # Amazon Linux 2
    sudo amazon-linux-extras install -y nginx1
elif [ "$OS" = "ubuntu" ] || [ "$OS" = "debian" ]; then
    sudo apt-get install -y nginx
fi

# Don't start nginx yet (we'll configure it first)
sudo systemctl enable nginx
echo "✓ Nginx installed (not started yet)"

# ==================================================================
# STEP 6: Create Application Directory
# ==================================================================

echo ""
echo "Step 6: Creating application directory..."

# Create application directory
sudo mkdir -p /opt/unievent
sudo chown ec2-user:ec2-user /opt/unievent 2>/dev/null || sudo chown ubuntu:ubuntu /opt/unievent 2>/dev/null || true
cd /opt/unievent

echo "✓ Application directory created: /opt/unievent"

# ==================================================================
# STEP 7: Install AWS CLI (for SSM Parameter Store access)
# ==================================================================

echo ""
echo "Step 7: Installing AWS CLI..."

if [ "$OS" = "amzn" ]; then
    # Amazon Linux 2 usually has AWS CLI pre-installed
    aws --version && echo "✓ AWS CLI already installed" || {
        sudo yum install -y aws-cli
        echo "✓ AWS CLI installed"
    }
elif [ "$OS" = "ubuntu" ] || [ "$OS" = "debian" ]; then
    # Ubuntu - install AWS CLI v2
    curl "https://awscli.amazonaws.com/awscli-exe-linux-x86_64.zip" -o "awscliv2.zip"
    unzip -q awscliv2.zip
    sudo ./aws/install
    rm -rf aws awscliv2.zip
    echo "✓ AWS CLI v2 installed"
fi

aws --version

# ==================================================================
# STEP 8: Configure Firewall (Optional)
# ==================================================================

echo ""
echo "Step 8: Configuring firewall (if needed)..."

# Note: EC2 security groups handle most firewall rules
# This is just for local iptables (usually not needed)

if command -v firewall-cmd &> /dev/null; then
    # FirewallD (Amazon Linux 2)
    sudo firewall-cmd --permanent --add-service=http
    sudo firewall-cmd --permanent --add-service=https
    sudo firewall-cmd --reload
    echo "✓ Firewall configured (firewalld)"
elif command -v ufw &> /dev/null; then
    # UFW (Ubuntu)
    sudo ufw allow 22/tcp   # SSH
    sudo ufw allow 80/tcp   # HTTP
    sudo ufw allow 443/tcp  # HTTPS
    # Don't enable UFW automatically (might lock you out)
    echo "✓ Firewall rules added (ufw) - run 'sudo ufw enable' manually if needed"
else
    echo "ℹ No firewall tool found (using EC2 Security Groups)"
fi

# ==================================================================
# SUMMARY
# ==================================================================

echo ""
echo "========================================"
echo "EC2 Setup Complete!"
echo "========================================"
echo ""
echo "Next steps:"
echo "  1. Clone your repository:"
echo "     cd /opt/unievent"
echo "     git clone <your-repo-url> ."
echo ""
echo "  2. Copy and configure environment variables:"
echo "     cp deploy/.env.example .env"
echo "     nano .env  # Edit with your values"
echo ""
echo "  3. Run the application setup script:"
echo "     cd /opt/unievent"
echo "     bash deploy/run-app.sh"
echo ""
echo "  4. Set up systemd service (optional):"
echo "     sudo cp deploy/systemd-unievent.service /etc/systemd/system/"
echo "     sudo systemctl enable unievent"
echo "     sudo systemctl start unievent"
echo ""
echo "  5. Configure Nginx (optional):"
echo "     sudo cp deploy/nginx-unievent.conf /etc/nginx/conf.d/"
echo "     sudo nginx -t"
echo "     sudo systemctl restart nginx"
echo ""
echo "========================================"
