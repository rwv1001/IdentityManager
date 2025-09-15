import os
import asyncio
import logging
from fastapi import FastAPI, HTTPException, BackgroundTasks
from pydantic import BaseModel
from typing import Optional
import asyncpg
from contextlib import asynccontextmanager

from unifi_client import UniFiClient, UniFiConfig, VLANs

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Database connection
db_pool = None

async def init_db():
    global db_pool
    db_host = os.getenv('DB_HOST', 'localhost')
    db_user = os.getenv('DB_USER', 'identity_manager')
    db_password = os.getenv('DB_PASSWORD', '')
    db_name = os.getenv('DB_NAME', 'identity_manager')
    
    db_pool = await asyncpg.create_pool(
        host=db_host,
        user=db_user,
        password=db_password,
        database=db_name,
        min_size=1,
        max_size=10
    )

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    await init_db()
    yield
    # Shutdown
    if db_pool:
        await db_pool.close()

app = FastAPI(title="Firewall Controller", lifespan=lifespan)

# Initialize UniFi client
unifi_config = UniFiConfig(
    host=os.getenv('UNIFI_HOST', '192.168.1.1'),
    username=os.getenv('UNIFI_USERNAME', 'admin'),
    password=os.getenv('UNIFI_PASSWORD', '')
)
unifi_client = UniFiClient(unifi_config)

class ClientRequest(BaseModel):
    mac_address: str
    user_id: Optional[int] = None

class VLANAssignmentRequest(BaseModel):
    mac_address: str
    vlan_id: int
    user_id: Optional[int] = None

@app.post("/assign-quarantine")
async def assign_quarantine(request: ClientRequest):
    """Assign new client to quarantine VLAN"""
    try:
        success = unifi_client.assign_client_to_vlan(request.mac_address, VLANs.QUARANTINE)
        if success:
            # Log the assignment in database
            async with db_pool.acquire() as conn:
                await conn.execute(
                    """INSERT INTO network_sessions (mac_address, vlan_id, status, start_time) 
                       VALUES ($1, $2, 'quarantine', NOW())
                       ON CONFLICT (mac_address) 
                       DO UPDATE SET vlan_id = $2, status = 'quarantine', start_time = NOW()""",
                    request.mac_address.lower(), VLANs.QUARANTINE
                )
            return {"success": True, "message": "Client assigned to quarantine VLAN"}
        else:
            raise HTTPException(status_code=500, detail="Failed to assign VLAN")
    except Exception as e:
        logger.error(f"Error assigning quarantine: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/assign-email-access")
async def assign_email_access(request: ClientRequest):
    """Assign client to email access VLAN with limited internet"""
    try:
        success = unifi_client.assign_client_to_vlan(request.mac_address, VLANs.EMAIL_ACCESS)
        if success:
            # Authorize for 10 minutes
            unifi_client.authorize_client(request.mac_address, 10)
            
            # Update database
            async with db_pool.acquire() as conn:
                await conn.execute(
                    """UPDATE network_sessions 
                       SET vlan_id = $2, status = 'email_access', email_access_start = NOW()
                       WHERE mac_address = $1""",
                    request.mac_address.lower(), VLANs.EMAIL_ACCESS
                )
            return {"success": True, "message": "Client assigned email access"}
        else:
            raise HTTPException(status_code=500, detail="Failed to assign email access")
    except Exception as e:
        logger.error(f"Error assigning email access: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/assign-full-access")
async def assign_full_access(request: ClientRequest):
    """Assign verified client to full access VLAN"""
    try:
        success = unifi_client.assign_client_to_vlan(request.mac_address, VLANs.FULL_ACCESS)
        if success:
            # Authorize unlimited access
            unifi_client.authorize_client(request.mac_address, 0)
            
            # Update database
            async with db_pool.acquire() as conn:
                await conn.execute(
                    """UPDATE network_sessions 
                       SET vlan_id = $2, status = 'verified', verified_at = NOW()
                       WHERE mac_address = $1""",
                    request.mac_address.lower(), VLANs.FULL_ACCESS
                )
                
                # Update user status if user_id provided
                if request.user_id:
                    await conn.execute(
                        "UPDATE users SET status = 'verified', verified_at = NOW() WHERE id = $1",
                        request.user_id
                    )
            
            return {"success": True, "message": "Client granted full access"}
        else:
            raise HTTPException(status_code=500, detail="Failed to assign full access")
    except Exception as e:
        logger.error(f"Error assigning full access: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/block-client")
async def block_client(request: ClientRequest):
    """Block client by assigning to blocked VLAN"""
    try:
        success = unifi_client.assign_client_to_vlan(request.mac_address, VLANs.BLOCKED)
        if success:
            # Remove authorization
            unifi_client.unauthorize_client(request.mac_address)
            
            # Update database
            async with db_pool.acquire() as conn:
                await conn.execute(
                    """UPDATE network_sessions 
                       SET vlan_id = $2, status = 'blocked', blocked_at = NOW()
                       WHERE mac_address = $1""",
                    request.mac_address.lower(), VLANs.BLOCKED
                )
                
                # Update user status if user_id provided
                if request.user_id:
                    await conn.execute(
                        "UPDATE users SET status = 'blocked', blocked_at = NOW() WHERE id = $1",
                        request.user_id
                    )
            
            return {"success": True, "message": "Client blocked"}
        else:
            raise HTTPException(status_code=500, detail="Failed to block client")
    except Exception as e:
        logger.error(f"Error blocking client: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/reset-client")
async def reset_client(request: ClientRequest):
    """Reset client back to quarantine for re-registration"""
    try:
        success = unifi_client.assign_client_to_vlan(request.mac_address, VLANs.QUARANTINE)
        if success:
            # Remove authorization
            unifi_client.unauthorize_client(request.mac_address)
            # Kick client to force reconnection
            unifi_client.kick_client(request.mac_address)
            
            # Update database
            async with db_pool.acquire() as conn:
                await conn.execute(
                    """UPDATE network_sessions 
                       SET vlan_id = $2, status = 'quarantine', reset_at = NOW(),
                           email_access_start = NULL, verified_at = NULL, blocked_at = NULL
                       WHERE mac_address = $1""",
                    request.mac_address.lower(), VLANs.QUARANTINE
                )
            
            return {"success": True, "message": "Client reset to quarantine"}
        else:
            raise HTTPException(status_code=500, detail="Failed to reset client")
    except Exception as e:
        logger.error(f"Error resetting client: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/client-status/{mac_address}")
async def get_client_status(mac_address: str):
    """Get current client status from database"""
    try:
        async with db_pool.acquire() as conn:
            result = await conn.fetchrow(
                """SELECT ns.*, u.name, u.email, u.status as user_status
                   FROM network_sessions ns
                   LEFT JOIN users u ON ns.user_id = u.id
                   WHERE ns.mac_address = $1""",
                mac_address.lower()
            )
            
            if result:
                return dict(result)
            else:
                return {"mac_address": mac_address, "status": "unknown"}
    except Exception as e:
        logger.error(f"Error getting client status: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/unifi-clients")
async def get_unifi_clients():
    """Get all clients from UniFi Controller"""
    try:
        clients = unifi_client.get_clients()
        return {"clients": clients}
    except Exception as e:
        logger.error(f"Error getting UniFi clients: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    try:
        # Test UniFi connection
        if unifi_client.login():
            unifi_status = "connected"
            unifi_client.logout()
        else:
            unifi_status = "disconnected"
        
        # Test database connection
        async with db_pool.acquire() as conn:
            await conn.execute("SELECT 1")
            db_status = "connected"
        
        return {
            "status": "healthy",
            "unifi": unifi_status,
            "database": db_status
        }
    except Exception as e:
        logger.error(f"Health check failed: {str(e)}")
        return {
            "status": "unhealthy",
            "error": str(e)
        }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)