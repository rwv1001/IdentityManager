const { Client } = require('@microsoft/microsoft-graph-client');
const { AuthenticationProvider } = require('@microsoft/microsoft-graph-client');
const { ConfidentialClientApplication } = require('@azure/msal-node');

class GraphAuthProvider {
    constructor(clientId, clientSecret, tenantId) {
        this.clientApp = new ConfidentialClientApplication({
            auth: {
                clientId: clientId,
                clientSecret: clientSecret,
                authority: `https://login.microsoftonline.com/${tenantId}`
            }
        });
    }

    async getAccessToken() {
        try {
            const clientCredentialRequest = {
                scopes: ['https://graph.microsoft.com/.default']
            };

            const response = await this.clientApp.acquireTokenSilent(clientCredentialRequest);
            return response.accessToken;
        } catch (error) {
            console.log('Silent token acquisition failed, trying to acquire token using client credentials');
            try {
                const response = await this.clientApp.acquireTokenByClientCredential(clientCredentialRequest);
                return response.accessToken;
            } catch (err) {
                console.error('Error acquiring token:', err);
                throw err;
            }
        }
    }
}

// Custom authentication provider for Microsoft Graph
class CustomAuthProvider {
    constructor(authProvider) {
        this.authProvider = authProvider;
    }

    async getAccessToken() {
        return await this.authProvider.getAccessToken();
    }
}

class EmailService {
    constructor(clientId, clientSecret, tenantId, senderEmail) {
        this.senderEmail = senderEmail;
        this.authProvider = new GraphAuthProvider(clientId, clientSecret, tenantId);
        this.graphClient = Client.initWithMiddleware({
            authProvider: new CustomAuthProvider(this.authProvider)
        });
    }

    async sendVerificationEmail(recipientEmail, recipientName, verificationToken) {
        try {
            const verificationUrl = `${process.env.CAPTIVE_PORTAL_URL || 'https://your-domain.duckdns.org'}/verify?token=${verificationToken}`;
            
            const emailBody = this.createVerificationEmailBody(recipientName, verificationUrl);
            
            const message = {
                subject: 'Network Access Verification Required',
                body: {
                    contentType: 'HTML',
                    content: emailBody
                },
                toRecipients: [{
                    emailAddress: {
                        address: recipientEmail,
                        name: recipientName
                    }
                }],
                from: {
                    emailAddress: {
                        address: this.senderEmail,
                        name: 'Network Access System'
                    }
                }
            };

            await this.graphClient
                .api('/me/sendMail')
                .post({
                    message: message,
                    saveToSentItems: false
                });

            console.log(`Verification email sent to ${recipientEmail}`);
            return true;
        } catch (error) {
            console.error('Error sending email:', error);
            return false;
        }
    }

    createVerificationEmailBody(recipientName, verificationUrl) {
        return `
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Network Access Verification</title>
    <style>
        body { font-family: Arial, sans-serif; line-height: 1.6; margin: 0; padding: 20px; background-color: #f4f4f4; }
        .container { max-width: 600px; margin: 0 auto; background: white; padding: 30px; border-radius: 10px; box-shadow: 0 0 10px rgba(0,0,0,0.1); }
        .header { text-align: center; border-bottom: 2px solid #007bff; padding-bottom: 20px; margin-bottom: 30px; }
        .button { display: inline-block; background-color: #007bff; color: white; padding: 12px 30px; text-decoration: none; border-radius: 5px; font-weight: bold; margin: 20px 0; }
        .button:hover { background-color: #0056b3; }
        .warning { background-color: #fff3cd; border: 1px solid #ffeaa7; color: #856404; padding: 15px; border-radius: 5px; margin: 20px 0; }
        .footer { text-align: center; margin-top: 30px; font-size: 0.9em; color: #666; border-top: 1px solid #ddd; padding-top: 20px; }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>Network Access Verification</h1>
        </div>
        
        <p>Hello ${recipientName || 'Network User'},</p>
        
        <p>You have requested access to our network. To complete your registration and gain full internet access, please verify your email address by clicking the button below:</p>
        
        <div style="text-align: center;">
            <a href="${verificationUrl}" class="button">Verify Email Address</a>
        </div>
        
        <div class="warning">
            <strong>⚠️ Important:</strong> This verification link will expire in 10 minutes. You currently have limited access to check your email only.
        </div>
        
        <p>If you cannot click the button above, copy and paste this link into your browser:</p>
        <p style="word-break: break-all; background-color: #f8f9fa; padding: 10px; border-radius: 3px; font-family: monospace;">
            ${verificationUrl}
        </p>
        
        <p>Once verified, you will have full access to the internet through our network.</p>
        
        <p>If you did not request network access, please ignore this email.</p>
        
        <div class="footer">
            <p>This is an automated message from the Network Access System.</p>
            <p>For assistance, please contact the network administrator.</p>
        </div>
    </div>
</body>
</html>`;
    }

    // Email provider detection for firewall rules
    getEmailProviderDomains(email) {
        const domain = email.split('@')[1].toLowerCase();
        
        const providerMap = {
            // Google
            'gmail.com': {
                domains: ['*.google.com', '*.gmail.com', '*.googlemail.com'],
                ports: [993, 995, 587, 465, 143, 110] // IMAPS, POP3S, SMTP, SMTPS, IMAP, POP3
            },
            'googlemail.com': {
                domains: ['*.google.com', '*.gmail.com', '*.googlemail.com'],
                ports: [993, 995, 587, 465, 143, 110]
            },
            
            // Microsoft
            'outlook.com': {
                domains: ['*.outlook.com', '*.office.com', '*.live.com', '*.hotmail.com'],
                ports: [993, 995, 587, 465, 143, 110]
            },
            'hotmail.com': {
                domains: ['*.outlook.com', '*.office.com', '*.live.com', '*.hotmail.com'],
                ports: [993, 995, 587, 465, 143, 110]
            },
            'live.com': {
                domains: ['*.outlook.com', '*.office.com', '*.live.com', '*.hotmail.com'],
                ports: [993, 995, 587, 465, 143, 110]
            },
            
            // Yahoo
            'yahoo.com': {
                domains: ['*.yahoo.com', '*.aol.com', '*.verizon.net'],
                ports: [993, 995, 587, 465, 143, 110]
            },
            'aol.com': {
                domains: ['*.yahoo.com', '*.aol.com', '*.verizon.net'],
                ports: [993, 995, 587, 465, 143, 110]
            },
            
            // Apple
            'icloud.com': {
                domains: ['*.icloud.com', '*.me.com', '*.mac.com'],
                ports: [993, 587, 143]
            },
            'me.com': {
                domains: ['*.icloud.com', '*.me.com', '*.mac.com'],
                ports: [993, 587, 143]
            },
            
            // Common business domains
            'protonmail.com': {
                domains: ['*.protonmail.com', '*.proton.me'],
                ports: [993, 587, 143]
            }
        };

        // Check for exact domain match
        if (providerMap[domain]) {
            return providerMap[domain];
        }

        // For unknown domains, provide standard email ports and the domain itself
        return {
            domains: [`*.${domain}`],
            ports: [993, 995, 587, 465, 143, 110] // Standard email ports
        };
    }
}

module.exports = EmailService;