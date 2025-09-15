const express = require('express');
const cors = require('cors');
const crypto = require('crypto');
const { v4: uuidv4 } = require('uuid');
const axios = require('axios');
require('dotenv').config();

const EmailService = require('./emailService');

const app = express();
const PORT = process.env.PORT || 3001;

// Middleware
app.use(cors());
app.use(express.json());

// Initialize email service
const emailService = new EmailService(
    process.env.GRAPH_CLIENT_ID,
    process.env.GRAPH_CLIENT_SECRET,
    process.env.GRAPH_TENANT_ID,
    process.env.GRAPH_SENDER_EMAIL
);

// In-memory store for verification tokens (in production, use Redis)
const verificationTokens = new Map();

// Cleanup expired tokens every minute
setInterval(() => {
    const now = Date.now();
    for (const [token, data] of verificationTokens.entries()) {
        if (now > data.expiresAt) {
            verificationTokens.delete(token);
        }
    }
}, 60000);

// Generate verification token
function generateVerificationToken() {
    return crypto.randomBytes(32).toString('hex');
}

// Send verification email
app.post('/send-verification', async (req, res) => {
    try {
        const { email, name, macAddress, userId } = req.body;
        
        if (!email || !name) {
            return res.status(400).json({ error: 'Email and name are required' });
        }

        // Generate verification token
        const token = generateVerificationToken();
        const expiresAt = Date.now() + (10 * 60 * 1000); // 10 minutes
        
        // Store token with user data
        verificationTokens.set(token, {
            email,
            name,
            macAddress,
            userId,
            createdAt: Date.now(),
            expiresAt
        });

        // Get email provider information for firewall rules
        const providerInfo = emailService.getEmailProviderDomains(email);
        
        // Send email
        const emailSent = await emailService.sendVerificationEmail(email, name, token);
        
        if (emailSent) {
            // Notify firewall controller to set up email access
            try {
                await axios.post(`${process.env.FIREWALL_CONTROLLER_URL}/assign-email-access`, {
                    mac_address: macAddress,
                    user_id: userId
                });
                
                // TODO: Configure firewall rules for specific email provider domains
                // This would involve calling UniFi API to create temporary firewall rules
                console.log(`Email access configured for ${macAddress} with provider:`, providerInfo);
                
            } catch (firewallError) {
                console.error('Failed to configure firewall for email access:', firewallError.message);
            }
            
            res.json({ 
                success: true, 
                message: 'Verification email sent',
                expiresIn: 600, // 10 minutes in seconds
                providerDomains: providerInfo.domains
            });
        } else {
            res.status(500).json({ error: 'Failed to send verification email' });
        }
    } catch (error) {
        console.error('Error sending verification email:', error);
        res.status(500).json({ error: 'Internal server error' });
    }
});

// Verify email token
app.get('/verify', async (req, res) => {
    try {
        const { token } = req.query;
        
        if (!token) {
            return res.status(400).json({ error: 'Verification token is required' });
        }

        const tokenData = verificationTokens.get(token);
        
        if (!tokenData) {
            return res.status(404).json({ error: 'Invalid or expired verification token' });
        }

        if (Date.now() > tokenData.expiresAt) {
            verificationTokens.delete(token);
            return res.status(410).json({ error: 'Verification token has expired' });
        }

        // Token is valid, grant full access
        try {
            await axios.post(`${process.env.FIREWALL_CONTROLLER_URL}/assign-full-access`, {
                mac_address: tokenData.macAddress,
                user_id: tokenData.userId
            });
            
            // Remove the token as it's been used
            verificationTokens.delete(token);
            
            // Redirect to success page
            res.redirect(`${process.env.CAPTIVE_PORTAL_URL || 'http://localhost:3000'}/success`);
            
        } catch (firewallError) {
            console.error('Failed to grant full access:', firewallError.message);
            res.status(500).json({ error: 'Failed to grant network access' });
        }
        
    } catch (error) {
        console.error('Error verifying token:', error);
        res.status(500).json({ error: 'Internal server error' });
    }
});

// Check token status
app.get('/token-status/:token', (req, res) => {
    const { token } = req.params;
    const tokenData = verificationTokens.get(token);
    
    if (!tokenData) {
        return res.json({ valid: false, expired: true });
    }
    
    const now = Date.now();
    const timeRemaining = Math.max(0, tokenData.expiresAt - now);
    
    res.json({
        valid: timeRemaining > 0,
        expired: timeRemaining === 0,
        timeRemaining: Math.floor(timeRemaining / 1000), // seconds
        email: tokenData.email,
        name: tokenData.name
    });
});

// Resend verification email
app.post('/resend-verification', async (req, res) => {
    try {
        const { token } = req.body;
        
        if (!token) {
            return res.status(400).json({ error: 'Token is required' });
        }

        const tokenData = verificationTokens.get(token);
        
        if (!tokenData) {
            return res.status(404).json({ error: 'Token not found' });
        }

        // Generate new token
        const newToken = generateVerificationToken();
        const expiresAt = Date.now() + (10 * 60 * 1000); // 10 minutes
        
        // Update token data
        const updatedTokenData = {
            ...tokenData,
            expiresAt,
            createdAt: Date.now()
        };
        
        // Remove old token and add new one
        verificationTokens.delete(token);
        verificationTokens.set(newToken, updatedTokenData);
        
        // Send new email
        const emailSent = await emailService.sendVerificationEmail(
            tokenData.email, 
            tokenData.name, 
            newToken
        );
        
        if (emailSent) {
            res.json({ 
                success: true, 
                message: 'Verification email resent',
                newToken,
                expiresIn: 600
            });
        } else {
            res.status(500).json({ error: 'Failed to resend verification email' });
        }
    } catch (error) {
        console.error('Error resending verification email:', error);
        res.status(500).json({ error: 'Internal server error' });
    }
});

// Health check
app.get('/health', (req, res) => {
    res.json({ 
        status: 'healthy',
        service: 'email-service',
        activeTokens: verificationTokens.size,
        timestamp: new Date().toISOString()
    });
});

// Get email provider info (for testing)
app.get('/provider-info/:email', (req, res) => {
    const { email } = req.params;
    const providerInfo = emailService.getEmailProviderDomains(email);
    res.json(providerInfo);
});

app.listen(PORT, () => {
    console.log(`Email service running on port ${PORT}`);
    console.log(`Graph API configured for tenant: ${process.env.GRAPH_TENANT_ID}`);
    console.log(`Sender email: ${process.env.GRAPH_SENDER_EMAIL}`);
});