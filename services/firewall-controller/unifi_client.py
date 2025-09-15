import requests
import json
import time
from typing import Optional, Dict, Any
from dataclasses import dataclass
import logging

logger = logging.getLogger(__name__)

@dataclass
class UniFiConfig:
    host: str
    username: str
    password: str
    site: str = "default"
    verify_ssl: bool = False

class UniFiClient:
    def __init__(self, config: UniFiConfig):
        self.config = config
        self.session = requests.Session()
        self.session.verify = config.verify_ssl
        self.base_url = f"https://{config.host}:8443"
        self.logged_in = False
        
    def login(self) -> bool:
        """Login to UniFi Controller"""
        try:
            login_data = {
                "username": self.config.username,
                "password": self.config.password,
                "remember": False
            }
            
            response = self.session.post(
                f"{self.base_url}/api/login",
                json=login_data,
                timeout=30
            )
            
            if response.status_code == 200:
                self.logged_in = True
                logger.info("Successfully logged into UniFi Controller")
                return True
            else:
                logger.error(f"Login failed: {response.status_code} - {response.text}")
                return False
                
        except Exception as e:
            logger.error(f"Login error: {str(e)}")
            return False
    
    def logout(self):
        """Logout from UniFi Controller"""
        try:
            self.session.post(f"{self.base_url}/api/logout")
            self.logged_in = False
        except Exception as e:
            logger.error(f"Logout error: {str(e)}")
    
    def _ensure_logged_in(self):
        """Ensure we're logged in before making API calls"""
        if not self.logged_in:
            if not self.login():
                raise Exception("Failed to login to UniFi Controller")
    
    def get_clients(self) -> list:
        """Get all clients from UniFi Controller"""
        self._ensure_logged_in()
        
        try:
            response = self.session.get(
                f"{self.base_url}/api/s/{self.config.site}/rest/user",
                timeout=30
            )
            
            if response.status_code == 200:
                data = response.json()
                return data.get('data', [])
            else:
                logger.error(f"Failed to get clients: {response.status_code}")
                return []
                
        except Exception as e:
            logger.error(f"Error getting clients: {str(e)}")
            return []
    
    def get_client_by_mac(self, mac_address: str) -> Optional[Dict[Any, Any]]:
        """Get specific client by MAC address"""
        clients = self.get_clients()
        mac_lower = mac_address.lower().replace('-', ':')
        
        for client in clients:
            if client.get('mac', '').lower() == mac_lower:
                return client
        return None
    
    def assign_client_to_vlan(self, mac_address: str, vlan_id: int) -> bool:
        """Assign client to specific VLAN"""
        self._ensure_logged_in()
        
        try:
            # First, get the client
            client = self.get_client_by_mac(mac_address)
            if not client:
                logger.error(f"Client with MAC {mac_address} not found")
                return False
            
            # Update client VLAN assignment
            update_data = {
                "vlan": vlan_id,
                "usergroup_id": ""  # Clear any existing user group
            }
            
            response = self.session.put(
                f"{self.base_url}/api/s/{self.config.site}/rest/user/{client['_id']}",
                json=update_data,
                timeout=30
            )
            
            if response.status_code == 200:
                logger.info(f"Successfully assigned client {mac_address} to VLAN {vlan_id}")
                return True
            else:
                logger.error(f"Failed to assign VLAN: {response.status_code} - {response.text}")
                return False
                
        except Exception as e:
            logger.error(f"Error assigning VLAN: {str(e)}")
            return False
    
    def authorize_client(self, mac_address: str, minutes: int = 0) -> bool:
        """Authorize client for network access"""
        self._ensure_logged_in()
        
        try:
            auth_data = {
                "cmd": "authorize-guest",
                "mac": mac_address.lower().replace('-', ':'),
                "minutes": minutes  # 0 = unlimited
            }
            
            response = self.session.post(
                f"{self.base_url}/api/s/{self.config.site}/cmd/stamgr",
                json=auth_data,
                timeout=30
            )
            
            if response.status_code == 200:
                logger.info(f"Successfully authorized client {mac_address}")
                return True
            else:
                logger.error(f"Failed to authorize client: {response.status_code}")
                return False
                
        except Exception as e:
            logger.error(f"Error authorizing client: {str(e)}")
            return False
    
    def unauthorize_client(self, mac_address: str) -> bool:
        """Remove authorization for client"""
        self._ensure_logged_in()
        
        try:
            unauth_data = {
                "cmd": "unauthorize-guest",
                "mac": mac_address.lower().replace('-', ':')
            }
            
            response = self.session.post(
                f"{self.base_url}/api/s/{self.config.site}/cmd/stamgr",
                json=unauth_data,
                timeout=30
            )
            
            if response.status_code == 200:
                logger.info(f"Successfully unauthorized client {mac_address}")
                return True
            else:
                logger.error(f"Failed to unauthorize client: {response.status_code}")
                return False
                
        except Exception as e:
            logger.error(f"Error unauthorizing client: {str(e)}")
            return False
    
    def kick_client(self, mac_address: str) -> bool:
        """Disconnect client from network"""
        self._ensure_logged_in()
        
        try:
            kick_data = {
                "cmd": "kick-sta",
                "mac": mac_address.lower().replace('-', ':')
            }
            
            response = self.session.post(
                f"{self.base_url}/api/s/{self.config.site}/cmd/stamgr",
                json=kick_data,
                timeout=30
            )
            
            if response.status_code == 200:
                logger.info(f"Successfully kicked client {mac_address}")
                return True
            else:
                logger.error(f"Failed to kick client: {response.status_code}")
                return False
                
        except Exception as e:
            logger.error(f"Error kicking client: {str(e)}")
            return False

# VLAN Constants
class VLANs:
    QUARANTINE = 10   # New users awaiting registration
    EMAIL_ACCESS = 20 # Limited access for email verification
    FULL_ACCESS = 30  # Verified users with full internet
    BLOCKED = 40      # Blocked users