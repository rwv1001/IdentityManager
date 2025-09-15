# Copilot Instructions for IdentityManager

## Project Overview
IdentityManager is a network access control and monitoring system designed to:
- Provide captive portal registration for ethernet/WiFi users
- Verify user identity via email before granting network access
- Log network activity for cease & desist (C&D) notice compliance
- Integrate with UniFi Dream Machine Pro, access points, and managed switches

## System Architecture
The system uses a microservices architecture deployed via Docker:

### Core Services
- **captive-portal**: React/Node.js web interface for user registration
- **email-service**: Node.js service handling verification emails (10-min window)
- **firewall-controller**: Python service managing UniFi API and network access rules
- **network-monitor**: Python service logging user activity with timestamp ranges
- **admin-api**: API for C&D lookups, user management, and admin functions
- **database**: PostgreSQL with optimized schema for activity logging
- **redis**: Session management and temporary access tokens

### Network Integration
- **UniFi Controller API**: Primary integration for Dream Machine Pro and APs
- **Dynamic VLAN Assignment**: Uses UniFi API to assign users to restricted/full access VLANs
- **Captive Portal**: Integrated with UniFi's built-in captive portal system

## Database Schema Patterns
Key tables follow this structure:
- `users`: Basic identity (name, email, verification status)
- `network_sessions`: User MAC/IP associations with time ranges
- `connection_logs`: Public IP/port mappings with start/end timestamps
- Use timestamp ranges instead of per-packet logs to prevent bloat

## Development Workflows
```bash
# Start development stack
docker-compose -f docker-compose.dev.yml up

# Run tests
docker-compose exec admin-api npm test
docker-compose exec firewall-controller python -m pytest

# Database migrations
docker-compose exec database psql -U identity_manager -f migrations/latest.sql
```

## Integration Points
- **UniFi API**: Authentication via `firewall-controller/unifi_client.py`
- **Microsoft Graph API**: Email service uses Graph API with OAuth2 authentication
- **VLAN Management**: Dynamic assignment via UniFi Controller API
- **Network Monitoring**: Netflow/sFlow parsing for activity logs
- **Admin Interface**: Role-based access for C&D queries and user blocking

## Key Conventions
- All timestamps stored in UTC with proper indexing for C&D queries
- MAC addresses normalized to lowercase with colons
- Email verification tokens expire after 10 minutes (configurable)
- Network access states: `pending`, `email_sent`, `verified`, `blocked`
- Admin roles: `query_only`, `user_manager`, `super_admin`

## Critical Workflows
1. **User Registration**: Captive portal → email verification → firewall rule update
2. **C&D Lookup**: Public IP/port/timestamp → query logs → return user details
3. **Access Revocation**: Admin interface → firewall rule removal → user notification
4. **Guest Reset**: Guest master interface → clear user session → allow re-registration
