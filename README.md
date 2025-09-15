# IdentityManager

A comprehensive network access control and monitoring system for cease & desist compliance.

## Features

- **Captive Portal Registration**: Users register with name/email before network access
- **Email Verification**: 10-minute verification window with limited email access
- **Network Monitoring**: Efficient logging of user activity for C&D trace-back
- **Admin Interface**: Role-based access for user management and activity queries
- **Guest Management**: Reset capabilities for blocked users
- **Network Integration**: Works with UniFi Dream Machine Pro, access points, and switches

## Quick Start

```bash
# Start all services
docker-compose up -d

# View logs
docker-compose logs -f

# Access admin interface
open http://localhost:8080/admin
```

## Architecture

The system consists of microservices running in Docker containers:

- **captive-portal**: User registration web interface
- **email-service**: Handles verification emails and SMTP
- **firewall-controller**: Manages UniFi API and network access rules
- **network-monitor**: Logs user activity with efficient timestamp ranges
- **admin-api**: Provides C&D lookup and user management APIs
- **database**: PostgreSQL with optimized schema for activity logging
- **redis**: Session management and temporary tokens

## Network Requirements

- UniFi Dream Machine Pro (primary gateway)
- UniFi Access Points for WiFi captive portal
- Optional: pfSense/OPNsense for advanced firewall control
- Ubuntu server with Docker for hosting services

## Documentation

- [Setup Guide](docs/setup.md)
- [Network Integration](docs/network-integration.md)
- [API Documentation](docs/api.md)
- [Database Schema](docs/database.md)

## Development

See [.github/copilot-instructions.md](.github/copilot-instructions.md) for AI agent guidance.