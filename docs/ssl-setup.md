# SSL Certificate Setup for DuckDNS + Let's Encrypt

## Prerequisites
- Domain configured at DuckDNS (e.g., your-domain.duckdns.org)
- Port 80 and 443 forwarded to your IdentityManager server
- Docker and docker-compose installed

## Setup Steps

### 1. Initial Certificate Generation

```bash
# Create SSL directory
mkdir -p config/ssl

# Install certbot (if not using Docker)
sudo apt update && sudo apt install certbot

# Generate initial certificate using standalone mode
sudo certbot certonly --standalone --email your-email@english.op.org \
  --agree-tos --no-eff-email \
  -d your-domain.duckdns.org \
  -d admin.your-domain.duckdns.org \
  -d guest.your-domain.duckdns.org

# Copy certificates to config directory
sudo cp /etc/letsencrypt/live/your-domain.duckdns.org/fullchain.pem config/ssl/your-domain.duckdns.org.pem
sudo cp /etc/letsencrypt/live/your-domain.duckdns.org/privkey.pem config/ssl/your-domain.duckdns.org.key
sudo chown $(whoami):$(whoami) config/ssl/*
```

### 2. Using Certbot with Docker (Alternative)

Create `docker-compose.certbot.yml`:

```yaml
version: '3.8'
services:
  certbot:
    image: certbot/certbot
    ports:
      - "80:80"
    volumes:
      - ./config/ssl:/etc/letsencrypt
      - ./config/certbot-webroot:/var/www/certbot
    command: certonly --webroot --webroot-path=/var/www/certbot --email your-email@english.op.org --agree-tos --no-eff-email -d your-domain.duckdns.org -d admin.your-domain.duckdns.org -d guest.your-domain.duckdns.org
```

Run once to generate certificates:
```bash
docker-compose -f docker-compose.certbot.yml up
```

### 3. Configure nginx.conf

Update the following lines in `config/nginx.conf`:

```nginx
server_name your-domain.duckdns.org;
server_name admin.your-domain.duckdns.org;
server_name guest.your-domain.duckdns.org;
```

Replace `your-domain` with your actual DuckDNS domain.

### 4. Certificate Renewal

Add to crontab for automatic renewal:

```bash
# Edit crontab
crontab -e

# Add this line (runs twice daily)
0 0,12 * * * /usr/bin/certbot renew --quiet --post-hook "docker-compose restart nginx"
```

### 5. DuckDNS Configuration

Update your DuckDNS domain to point to your server's public IP:

```bash
# Create update script
cat > update-duckdns.sh << EOF
#!/bin/bash
TOKEN="your-duckdns-token"
DOMAIN="your-domain"
curl "https://www.duckdns.org/update?domains=\$DOMAIN&token=\$TOKEN&ip="
EOF

chmod +x update-duckdns.sh

# Add to crontab for IP updates
echo "*/5 * * * * /path/to/update-duckdns.sh" | crontab -
```

### 6. Firewall Configuration

Ensure your firewall allows the necessary traffic:

```bash
# UFW (Ubuntu)
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
sudo ufw allow 22/tcp
sudo ufw enable

# Or iptables
sudo iptables -A INPUT -p tcp --dport 80 -j ACCEPT
sudo iptables -A INPUT -p tcp --dport 443 -j ACCEPT
sudo iptables -A INPUT -p tcp --dport 22 -j ACCEPT
```

### 7. Testing SSL Configuration

```bash
# Test SSL configuration
openssl s_client -connect your-domain.duckdns.org:443 -servername your-domain.duckdns.org

# Check certificate expiration
echo | openssl s_client -connect your-domain.duckdns.org:443 2>/dev/null | openssl x509 -noout -dates
```

## Docker Compose Integration

The main `docker-compose.yml` includes nginx with volume mounts for SSL certificates:

```yaml
nginx:
  image: nginx:alpine
  ports:
    - "80:80"
    - "443:443"
  volumes:
    - ./config/nginx.conf:/etc/nginx/nginx.conf
    - ./config/ssl:/etc/ssl/certs
    - ./config/certbot-webroot:/var/www/certbot
```

## Subdomain Access

Once configured, your services will be available at:

- **Main Captive Portal**: https://your-domain.duckdns.org
- **Admin Interface**: https://admin.your-domain.duckdns.org
- **Guest Master**: https://guest.your-domain.duckdns.org

## Security Notes

- Certificates auto-renew every 90 days
- Strong SSL ciphers and security headers configured
- Rate limiting applied to prevent abuse
- Admin interface has additional security restrictions
- HSTS headers enforce HTTPS connections