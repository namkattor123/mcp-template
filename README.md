# MCP Server Configuration and Customization Guide

## Table of Contents
1. [Environment Variables Guide](#environment-variables-guide)
2. [Customization Guide](#customization-guide)
3. [Tool Definition Structure](#tool-definition-structure)

---

## Environment Variables Guide

This MCP server uses environment variables for configuration and authentication. Create a `.env` file in the same directory as this script with the following variables:

### API Key Authentication
```
API_KEY_[SCHEME_NAME] = "your-api-key-here"
```
**Example:**
```
API_KEY_API_KEY = "abc123xyz789"
```

### Basic HTTP Authentication
```
BASIC_USERNAME_[SCHEME_NAME] = "your-username"
BASIC_PASSWORD_[SCHEME_NAME] = "your-password"
```
**Example:**
```
BASIC_USERNAME_BASIC_AUTH = "user@example.com"
BASIC_PASSWORD_BASIC_AUTH = "secretpassword"
```

### Bearer Token Authentication
```
BEARER_TOKEN_[SCHEME_NAME] = "your-bearer-token"
```
**Example:**
```
BEARER_TOKEN_BEARER_AUTH = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."
```

### OAuth2 Authentication
- **Option 1 - Pre-existing token:**
  ```
  OAUTH_TOKEN_[SCHEME_NAME] = "your-oauth-token"
  ```
  
- **Option 2 - Client credentials for automatic token acquisition:**
  ```
  OAUTH_CLIENT_ID_[SCHEME_NAME] = "your-client-id"
  OAUTH_CLIENT_SECRET_[SCHEME_NAME] = "your-client-secret"
  OAUTH_SCOPES_[SCHEME_NAME] = "read write admin"  (optional, space-separated)
  ```
  
- **Option 3 - Password flow:**
  ```
  OAUTH_CLIENT_ID_[SCHEME_NAME] = "your-client-id"
  OAUTH_CLIENT_SECRET_[SCHEME_NAME] = "your-client-secret"
  OAUTH_USERNAME_[SCHEME_NAME] = "your-username"
  OAUTH_PASSWORD_[SCHEME_NAME] = "your-password"
  OAUTH_SCOPES_[SCHEME_NAME] = "read write"  (optional)
  ```

### OpenID Connect
```
OPENID_TOKEN_[SCHEME_NAME] = "your-openid-token"
```

**Note:** Replace `[SCHEME_NAME]` with the actual name of your security scheme in uppercase, using underscores for special characters. For example, if your scheme is named "viettel-auth", use `VIETTEL_AUTH`.

### Debugging
- Set `DEBUG=1` to enable additional debug logging
- Set `LOG_LEVEL=debug` for verbose output

---

## Customization Guide

### How to Customize This Template
1. **Update Server Configuration:**
   - Modify `SERVER_NAME`, `SERVER_VERSION`, and `API_BASE_URL` constants.

2. **Define Your Tools:**
   - Replace example tools in `toolDefinitionMap` with your API endpoints.
   - Each tool needs: `name`, `description`, `inputSchema`, `method`, `pathTemplate`, `executionParameters`, and optional `requestBodyContentType/securityRequirements`.

3. **Configure Security Schemes:**
   - Update the `securitySchemes` object with your API's authentication methods.
   - Supported types: `apiKey`, `http` (basic/bearer), `oauth2`, `openIdConnect`.

4. **Set Up Environment Variables:**
   - Create a `.env` file with your API credentials.
   - Follow the naming convention described above.

5. **Handle Custom Response Processing:**
   - Modify the response processing section in `executeApiTool()` if your API returns special formats.

6. **Add Custom Validation:**
   - Extend the input validation section for complex validation logic.

7. **Install Dependencies:**
   ```bash
   npm install @modelcontextprotocol/sdk zod json-schema-to-zod axios dotenv
   ```

8. **Run the Server:**
   ```bash
   node index.js
   ```

---

## Tool Definition Structure

```json
{
  "name": "tool_name",                    // Unique identifier
  "description": "What this tool does",   // User-friendly description
  "inputSchema": {                        // JSON Schema for input validation
    "type": "object",
    "properties": { ... },
    "required": [ ... ]
  },
  "method": "get|post|put|delete|patch",  // HTTP method
  "pathTemplate": "/api/path/{param}",    // URL with parameter placeholders
  "executionParameters": [                // Parameter mapping
    { "name": "param", "in": "path|query|header" }
  ],
  "requestBodyContentType": "application/json",  // For POST/PUT (optional)
  "securityRequirements": [               // Authentication requirements (optional)
    { "scheme_name": ["scope1", "scope2"] }
  ]
}
```

### Parameter Locations
- **"path"**: URL path parameters (e.g., `/users/{userId}`)
- **"query"**: URL query parameters (e.g., `?limit=10&category=tech`)
- **"header"**: HTTP headers (e.g., `X-Custom-Header: value`)

### Security Requirements
- An array of objects representing OR conditions.
- Within each object, all schemes must be satisfied (AND condition).
- Example: `[{"api_key": []}, {"oauth2": ["read", "write"]}]` means "api_key OR (oauth2 with read and write scopes)".