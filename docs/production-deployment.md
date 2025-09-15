# Production Deployment Guide for IdentityManager

## Prerequisites

1. **Ubuntu Server 20.04+ with Docker**
   ```bash
   # Install Docker and Docker Compose
   sudo apt update
   sudo apt install docker.io docker-compose
   sudo systemctl enable docker
   sudo usermod -aG docker $USER
   ```

2. **DuckDNS Domain Setup**
   - Register domain at https://www.duckdns.org
   - Configure IP updates (see docs/ssl-setup.md)

3. **Azure App Registration for Microsoft Graph**
   - Client ID, Client Secret, and Tenant ID required
   - Permissions: Mail.Send, Mail.ReadWrite

4. **UniFi Network Setup**
   - Dream Machine Pro with admin access
   - VLANs configured as per docs/unifi-vlan-setup.md

## Deployment Steps

### 1. Clone and Configure

```bash
# Clone repository
git clone https://github.com/rwv1001/IdentityManager.git
cd IdentityManager

# Copy environment template
cp .env.example .env

# Edit configuration
nano .env
```

### 2. SSL Certificate Setup

```bash
# Install certbot
sudo apt install certbot

# Generate certificates (replace your-domain.duckdns.org)
sudo certbot certonly --standalone \
  --email admin@english.op.org \
  --agree-tos --no-eff-email \
  -d your-domain.duckdns.org \
  -d admin.your-domain.duckdns.org \
  -d guest.your-domain.duckdns.org

# Copy certificates
sudo cp /etc/letsencrypt/live/your-domain.duckdns.org/fullchain.pem config/ssl/your-domain.duckdns.org.pem
sudo cp /etc/letsencrypt/live/your-domain.duckdns.org/privkey.pem config/ssl/your-domain.duckdns.org.key
sudo chown $(whoami):$(whoami) config/ssl/*

# Update nginx.conf with your domain
sed -i 's/your-domain.duckdns.org/your-actual-domain.duckdns.org/g' config/nginx.conf
```

### 3. Network Configuration

```bash
# Configure firewall
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
sudo ufw allow 22/tcp
sudo ufw enable

# Configure UniFi Controller
# - Enable captive portal on quarantine and blocked VLANs
# - Set redirect URL to https://your-domain.duckdns.org/register
# - Configure NetFlow/sFlow export to your server IP:2055
```

### 4. Database Initialization

```bash
# Start database first
docker-compose up -d database

# Wait for database startup
sleep 30

# Check database logs
docker-compose logs database
```

### 5. Start All Services

```bash
# Build and start all services
docker-compose up -d

# Check status
docker-compose ps

# View logs
docker-compose logs -f
```

### 6. Initial Admin Setup

```bash
# Connect to database to set admin password
docker-compose exec database psql -U identity_manager -d identity_manager

# Update admin password (replace with bcrypt hash)
UPDATE admin_users SET password_hash = '$2b$12$your_bcrypt_hash_here' WHERE username = 'admin';
\q

# Access admin interface at https://admin.your-domain.duckdns.org
```

### 7. Health Checks

```bash
# Test captive portal
curl -k https://your-domain.duckdns.org

# Test admin API
curl -k https://admin.your-domain.duckdns.org/api/health

# Test firewall controller
curl http://localhost:8000/health

# Test email service
curl http://localhost:3001/health
```

## Service URLs

- **Captive Portal**: https://your-domain.duckdns.org
- **Admin Interface**: https://admin.your-domain.duckdns.org
- **Guest Master**: https://guest.your-domain.duckdns.org

## Monitoring and Maintenance

### 1. Log Monitoring

```bash
# Service logs
docker-compose logs -f [service-name]

# Database logs
docker-compose logs database

# Nginx access logs
docker-compose exec nginx tail -f /var/log/nginx/access.log
```

### 2. Database Maintenance

```bash
# Database backup
docker-compose exec database pg_dump -U identity_manager identity_manager > backup.sql

# Cleanup old logs (run monthly)
docker-compose exec database psql -U identity_manager -d identity_manager -c "SELECT cleanup_old_logs(365);"
```

### 3. Certificate Renewal

```bash
# Add to crontab
echo "0 2 * * 0 /usr/bin/certbot renew --quiet --post-hook 'cd /path/to/IdentityManager && docker-compose restart nginx'" | sudo crontab -
```

### 4. Updates

```bash
# Pull latest code
git pull origin main

# Rebuild and restart
docker-compose down
docker-compose up -d --build
```

## Troubleshooting

### Common Issues

1. **SSL Certificate Issues**
   ```bash
   # Check certificate
   openssl x509 -in config/ssl/your-domain.duckdns.org.pem -text -noout
   
   # Test SSL
   openssl s_client -connect your-domain.duckdns.org:443
   ```

2. **UniFi Connection Issues**
   ```bash
   # Test UniFi API
   docker-compose exec firewall-controller curl -k https://192.168.1.1:8443/api/login
   ```

3. **Database Connection Issues**
   ```bash
   # Check database
   docker-compose exec database psql -U identity_manager -d identity_manager -c "SELECT 1;"
   ```

4. **Email Service Issues**
   ```bash
   # Test Graph API
   docker-compose logs email-service
   ```

### Performance Tuning

1. **Database Optimization**
   ```sql
   -- Monitor slow queries
   SELECT query, mean_time, calls FROM pg_stat_statements ORDER BY mean_time DESC LIMIT 10;
   
   -- Analyze table statistics
   ANALYZE users;
   ANALYZE network_sessions;
   ANALYZE connection_logs;
   ```

2. **Resource Limits**
   ```yaml
   # Add to docker-compose.yml services
   deploy:
     resources:
       limits:
         memory: 512M
         cpus: '0.5'
   ```

## Security Considerations

- Change default admin password immediately
- Regularly update SSL certificates
- Monitor access logs for suspicious activity
- Implement fail2ban for additional protection
- Keep Docker images updated
- Regular database backups
- Network segmentation for management interfaces