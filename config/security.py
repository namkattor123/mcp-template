"""
Security schemes configuration for MCP Server
"""

security_schemes = {
    "api_key": {
        "type": "apiKey",
        "name": "X-API-Key",
        "in": "header",
        "summary": "API Key authentication for accessing endpoints"
    },
    
    "oauth2_auth": {
        "type": "oauth2",
        "summary": "OAuth2 authentication with multiple flows",
        "flows": {
            "clientCredentials": {
                "tokenUrl": "https://api.example.com/oauth/token",
                "scopes": {
                    "read": "Read access to resources",
                    "write": "Write access to resources"
                }
            }
        }
    },
    
    "basic_auth": {
        "type": "http",
        "scheme": "basic",
        "summary": "HTTP Basic authentication"
    },
    
    "bearer_auth": {
        "type": "http",
        "scheme": "bearer",
        "bearerFormat": "JWT",
        "summary": "HTTP Bearer token authentication"
    }
}