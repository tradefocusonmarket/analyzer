# Options Trading Analyzer — Setup Guide

## Local Development Setup

### Prerequisites
- Python 3.10+ installed
- pip package manager
- ~2GB disk space (for FinBERT model, downloaded on first run)

### Quick Start

```bash
# 1. Clone or navigate to the project
cd /path/to/analyzer

# 2. (Optional) Create a virtual environment
python3 -m venv venv
source venv/bin/activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Start the server
python3 app.py

# 5. Open in browser
# http://localhost:8005
# Login: bkarna / malangwa
```

### Dependencies Installed
| Package | Purpose |
|---------|---------|
| fastapi, uvicorn | Web framework + ASGI server |
| yfinance | Stock price, options chain, company data |
| pandas, numpy, scipy | Data processing |
| ta | Technical analysis indicators |
| mibian | Options Greeks (Black-Scholes) |
| transformers, torch | FinBERT sentiment analysis (runs locally) |
| feedparser | Yahoo Finance RSS parsing |
| cachetools | TTL cache (30 min) |
| jinja2 | HTML template engine |

### Notes
- **First run**: FinBERT model (~420MB) downloads automatically on first analysis
- **Port**: Runs on **8005** by default; change in `app.py` line `uvicorn.run(..., port=8005)`
- **Market hours**: Best data during market hours (9:30 AM–4 PM ET). Off-hours data shows last traded prices and OI may be stale

---

## EC2 Deployment (AWS)

### 1. Launch EC2 Instance

- **AMI**: Amazon Linux 2023 or Ubuntu 22.04
- **Instance type**: `t3.medium` (2 vCPU, 4GB RAM) — minimum for FinBERT
  - `t3.small` works but FinBERT will be slow
- **Storage**: 15GB+ (OS + FinBERT model + Python packages)
- **Security Group**: Open port **8005** (Custom TCP) from your IP

```
Inbound Rules:
- SSH (22) — your IP
- Custom TCP (8005) — your IP (or 0.0.0.0/0 for public access)
```

### 2. Connect & Install

```bash
# SSH into instance
ssh -i your-key.pem ec2-user@<public-ip>

# Update system
sudo yum update -y          # Amazon Linux
# OR
sudo apt update && sudo apt upgrade -y  # Ubuntu

# Install Python 3.10+
sudo yum install python3.11 python3.11-pip -y   # Amazon Linux
# OR
sudo apt install python3 python3-pip python3-venv -y  # Ubuntu
```

### 3. Deploy Application

```bash
# Create app directory
mkdir -p ~/analyzer && cd ~/analyzer

# Transfer files (from your local machine)
# Option A: SCP
scp -i your-key.pem -r /path/to/analyzer/* ec2-user@<public-ip>:~/analyzer/

# Option B: Git (if you push to a repo)
git clone <your-repo-url> .

# Create virtual environment
python3 -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### 4. Run the Server

#### Quick Test
```bash
python3 app.py
# Visit http://<public-ip>:8005
```

#### Production (systemd service)
```bash
# Create service file
sudo tee /etc/systemd/system/analyzer.service > /dev/null <<EOF
[Unit]
Description=Options Trading Analyzer
After=network.target

[Service]
Type=simple
User=ec2-user
WorkingDirectory=/home/ec2-user/analyzer
ExecStart=/home/ec2-user/analyzer/venv/bin/python3 app.py
Restart=always
RestartSec=5
Environment=PYTHONUNBUFFERED=1

[Install]
WantedBy=multi-user.target
EOF

# Enable and start
sudo systemctl daemon-reload
sudo systemctl enable analyzer
sudo systemctl start analyzer

# Check status
sudo systemctl status analyzer

# View logs
journalctl -u analyzer -f
```

### 5. (Optional) Nginx Reverse Proxy + HTTPS

```bash
# Install nginx
sudo yum install nginx -y   # Amazon Linux
sudo apt install nginx -y   # Ubuntu

# Configure
sudo tee /etc/nginx/conf.d/analyzer.conf > /dev/null <<EOF
server {
    listen 80;
    server_name your-domain.com;

    location / {
        proxy_pass http://127.0.0.1:8005;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_read_timeout 120s;
    }
}
EOF

sudo systemctl restart nginx

# For HTTPS, install certbot:
# sudo yum install certbot python3-certbot-nginx -y
# sudo certbot --nginx -d your-domain.com
```

### 6. Security Considerations

- **Change the login credentials** in `app.py` (`VALID_USERNAME` / `VALID_PASSWORD`)
- **Change the session secret key** in `app.py` (`secret_key=...`)
- **Restrict Security Group** to your IP only (don't use 0.0.0.0/0 in production)
- **Use HTTPS** via nginx + Let's Encrypt for any public deployment
- Consider adding rate limiting to `/analyze` endpoint

### Troubleshooting

| Issue | Fix |
|-------|-----|
| Port 8005 not accessible | Check Security Group inbound rules |
| FinBERT download fails | Ensure instance has internet access (NAT gateway if in private subnet) |
| Out of memory on t3.small | Upgrade to t3.medium or disable FinBERT in `news_engine.py` |
| Slow first analysis | Normal — FinBERT model loads on first request (~10s) |
