# UniFi VLAN Configuration for IdentityManager

## Overview
This guide explains how to configure VLANs on your Dream Machine Pro for dynamic user access control without additional firewall appliances.

## VLAN Architecture

### Required VLANs
- **VLAN 10** (Quarantine): New users awaiting email verification
- **VLAN 20** (Email Access): Limited access for email verification (10-minute window)
- **VLAN 30** (Full Access): Verified users with complete internet access
- **VLAN 40** (Blocked): Users denied access by administrators

### Network Configuration

#### 1. Create VLANs in UniFi Controller
```
VLAN 10 - Quarantine Network
- Subnet: 192.168.10.0/24
- Gateway: 192.168.10.1
- DHCP Range: 192.168.10.100-192.168.10.200

VLAN 20 - Email Access Network  
- Subnet: 192.168.20.0/24
- Gateway: 192.168.20.1
- DHCP Range: 192.168.20.100-192.168.20.200

VLAN 30 - Full Access Network
- Subnet: 192.168.30.0/24
- Gateway: 192.168.30.1
- DHCP Range: 192.168.30.100-192.168.30.200

VLAN 40 - Blocked Network
- Subnet: 192.168.40.0/24
- Gateway: 192.168.40.1
- DHCP Range: 192.168.40.100-192.168.40.200
```

#### 2. Firewall Rules by VLAN

**VLAN 10 (Quarantine)**:
- Allow DNS (port 53) to gateway
- Allow HTTP/HTTPS to captive portal server
- Block all other traffic

**VLAN 20 (Email Access)**:
- Allow DNS (port 53)
- Allow HTTP/HTTPS (ports 80, 443) to common email providers:
  - *.outlook.com, *.office.com (Microsoft)
  - *.gmail.com, *.google.com (Google)
  - *.yahoo.com, *.aol.com (Yahoo/AOL)
- Allow IMAP/IMAPS (ports 143, 993)
- Allow POP3/POP3S (ports 110, 995)
- Allow SMTP/SMTPS (ports 25, 465, 587)
- Block all other traffic

**VLAN 30 (Full Access)**:
- Allow all internet traffic
- Standard firewall rules apply

**VLAN 40 (Blocked)**:
- Allow DNS to gateway only
- Allow HTTP/HTTPS to captive portal for "contact admin" page
- Block all other traffic

#### 3. Captive Portal Configuration

**Enable Captive Portal**:
- Configure on VLANs 10 and 40
- Redirect URL: `http://your-server-ip:3000/register`
- Use UniFi's built-in captive portal detection

**Dynamic VLAN Assignment**:
- Implemented via UniFi Controller API
- firewall-controller service manages user VLAN assignments
- MAC address-based assignment using UniFi API

## API Integration Points

### UniFi Controller API Endpoints Used:
- `/api/s/default/rest/user` - Manage client assignments
- `/api/s/default/cmd/stamgr` - Authorize/unauthorize clients
- `/api/s/default/rest/firewallrule` - Manage firewall rules
- `/api/s/default/rest/firewallgroup` - Manage firewall groups

### Email Provider Detection
The system automatically detects email providers from email addresses to open appropriate access:

```javascript
const emailProviders = {
  'gmail.com': ['*.google.com', '*.gmail.com'],
  'outlook.com': ['*.outlook.com', '*.office.com', '*.live.com'],
  'yahoo.com': ['*.yahoo.com', '*.aol.com'],
  // Add more providers as needed
};
```

## Implementation Flow

1. **User Connects**: Assigned to VLAN 10 (Quarantine)
2. **Registration**: Captive portal collects name/email
3. **Email Verification Window**: Moved to VLAN 20 with provider-specific access
4. **Verification Complete**: Moved to VLAN 30 (Full Access)
5. **Failed/Timeout**: Moved to VLAN 40 (Blocked) with admin contact info

## Network Monitoring

All VLAN traffic is monitored via:
- UniFi Deep Packet Inspection (DPI)
- NetFlow/sFlow exports to network-monitor service
- Connection logs with public IP/port mappings for C&D compliance