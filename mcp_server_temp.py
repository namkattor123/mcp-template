#!/usr/bin/env python3
"""
MCP Server Template - Generated from OpenAPI Specification
Modified to use FastMCP with SSE transport

This template provides a complete MCP (Model Context Protocol) server implementation
that can be customized for any API by modifying the configuration sections below.

Author contact: namln10@viettel.com.vn

Key Features:
- Automatic tool generation from OpenAPI specs
- Multiple authentication methods (API Key, OAuth2, Basic Auth, etc.)
- Input validation using jsonschema
- Comprehensive error handling
- Token caching for OAuth2 flows
- SSE transport support

Generated on: 2025-08-18T17:37:56.000Z
"""

# ============================================================================
# IMPORTS AND DEPENDENCIES
# ============================================================================

import os
import re
import sys
import json
import logging
import signal
from functools import lru_cache
from urllib.parse import urljoin, urlencode
import time
from datetime import datetime, timedelta
from typing import Dict, Any, Optional

import requests
from jsonschema import validate, ValidationError
from fastmcp import FastMCP
# Thêm vào mcp_server.py

# ============================================================================
# PAGINATION SYSTEM
# ============================================================================

import math
from typing import Dict, Any, List, Optional

# Cache để lưu kết quả phân trang theo session
PAGINATION_CACHE = {}

class PaginationManager:
    """Quản lý phân trang cho response data"""
    
    def __init__(self, page_size: int = 10):
        self.page_size = page_size
    
    def paginate_data(self, data: Any, page: int = 1, page_size: Optional[int] = None) -> Dict:
        """
        Phân trang dữ liệu
        
        Args:
            data: Dữ liệu cần phân trang (list, dict, hoặc string)
            page: Số trang (bắt đầu từ 1)
            page_size: Kích thước trang (default: 10)
        
        Returns:
            Dict chứa dữ liệu đã phân trang và metadata
        """
        if page_size is None:
            page_size = self.page_size
        
        # Xử lý các loại data khác nhau
        if isinstance(data, str):
            # Phân trang string theo dòng
            lines = data.split('\n')
            return self._paginate_list(lines, page, page_size, join_with='\n')
        
        elif isinstance(data, list):
            return self._paginate_list(data, page, page_size)
        
        elif isinstance(data, dict):
            # Nếu dict có key 'data' hoặc 'result' là list
            if 'data' in data and isinstance(data['data'], list):
                paginated = self._paginate_list(data['data'], page, page_size)
                data['data'] = paginated['data']
                data['pagination'] = paginated['pagination']
                return data
            elif 'result' in data and isinstance(data['result'], list):
                paginated = self._paginate_list(data['result'], page, page_size)
                data['result'] = paginated['data']
                data['pagination'] = paginated['pagination']
                return data
            else:
                # Trả về nguyên bản nếu không thể phân trang
                return data
        
        else:
            # Không thể phân trang
            return {"data": data, "pagination": None}
    
    def _paginate_list(self, items: List, page: int, page_size: int, join_with: Optional[str] = None) -> Dict:
        """Helper để phân trang list"""
        total_items = len(items)
        total_pages = math.ceil(total_items / page_size)
        
        # Validate page number
        if page < 1:
            page = 1
        elif page > total_pages and total_pages > 0:
            page = total_pages
        
        # Calculate indices
        start_idx = (page - 1) * page_size
        end_idx = min(start_idx + page_size, total_items)
        
        # Get page data
        page_data = items[start_idx:end_idx]
        
        # Join if needed (for string data)
        if join_with is not None:
            page_data = join_with.join(page_data)
        
        return {
            "data": page_data,
            "pagination": {
                "current_page": page,
                "page_size": page_size,
                "total_pages": total_pages,
                "total_items": total_items,
                "has_next": page < total_pages,
                "has_prev": page > 1,
                "items_in_page": len(page_data) if isinstance(page_data, list) else 1
            }
        }

# Global pagination manager
pagination_mgr = PaginationManager(page_size=10)

# ============================================================================
# ENHANCED SOAP RESPONSE PARSER WITH PAGINATION
# ============================================================================

def parse_soap_response_with_pagination(soap_response: str, page: int = 1, page_size: int = 10) -> str:
    """Parse SOAP response và phân trang nếu cần"""
    match = re.search(r'<dataJson>([\s\S]*?)</dataJson>', soap_response)
    if match:
        data_json_raw = match.group(1)
        data_json_string = data_json_raw.replace('&quot;', '"')
        try:
            obj = json.loads(data_json_string)
            
            # Check if data is too large
            if isinstance(obj, list) and len(obj) > page_size:
                # Apply pagination
                paginated = pagination_mgr.paginate_data(obj, page, page_size)
                return json.dumps(paginated, indent=2, ensure_ascii=False)
            elif isinstance(obj, dict):
                # Check nested lists
                for key in ['data', 'result', 'items', 'records']:
                    if key in obj and isinstance(obj[key], list) and len(obj[key]) > page_size:
                        paginated = pagination_mgr.paginate_data(obj, page, page_size)
                        return json.dumps(paginated, indent=2, ensure_ascii=False)
            
            # Return as is if small data
            return json.dumps(obj, indent=2, ensure_ascii=False)
            
        except json.JSONDecodeError:
            # Nếu không phải JSON, phân trang theo dòng nếu quá dài
            lines = data_json_raw.split('\n')
            if len(lines) > page_size:
                paginated = pagination_mgr.paginate_data(data_json_raw, page, page_size)
                return json.dumps(paginated, indent=2, ensure_ascii=False)
            return data_json_raw
    return soap_response

# ============================================================================
# ENHANCED EXECUTE WITH PAGINATION
# ============================================================================

async def execute_api_tool_with_pagination(
    tool_name, 
    definition, 
    tool_args, 
    all_security_schemes,
    page: int = 1,
    page_size: int = 10,
    session_id: Optional[str] = None
):
    """Execute API tool với hỗ trợ phân trang"""
    
    try:
        # Check if SOAP request
        if tool_name in ["get_status_by_app_code", "get_queue_by_app_code", 
                        "get_error_log_by_app_code", "get_update_log_by_app_code"]:
            
            # Build params
            params = {}
            if "app_code" in tool_args:
                params["APP_CODE"] = tool_args["app_code"]
            for key, value in tool_args.items():
                if key != "app_code":
                    params[key.upper()] = value
            
            # Add pagination params to SOAP request if supported
            params["PAGE"] = str(page)
            params["PAGE_SIZE"] = str(page_size)
            
            code_mapping = {
                "get_status_by_app_code": "GET_STATUS_BY_APP_CODE",
                "get_queue_by_app_code": "GET_QUEUE_BY_APP_CODE",
                "get_error_log_by_app_code": "GET_ERROR_LOG_BY_APP_CODE",
                "get_update_log_by_app_code": "GET_UPDATE_LOG_BY_APP_CODE"
            }
            
            soap_body = build_soap_request(code_mapping[tool_name], params)
            
            headers = {
                "Content-Type": "text/xml;charset=UTF-8",
                "SOAPAction": "getDataJson"
            }
            
            request_url = API_BASE_URL
            
            logger.info(f"SOAP Request to: {request_url} (Page: {page}, Size: {page_size})")
            
            response = requests.post(
                request_url, 
                data=soap_body, 
                headers=headers,
                timeout=30,
                verify=False
            )
            
            if response.status_code >= 400:
                return f"HTTP Error {response.status_code}: {response.reason}"
            
            if response.text:
                # Parse with pagination
                parsed_data = parse_soap_response_with_pagination(
                    response.text, 
                    page=page, 
                    page_size=page_size
                )
                
                # Cache pagination info if session_id provided
                if session_id:
                    cache_key = f"{session_id}_{tool_name}"
                    PAGINATION_CACHE[cache_key] = {
                        "tool_name": tool_name,
                        "tool_args": tool_args,
                        "current_page": page,
                        "page_size": page_size,
                        "timestamp": time.time()
                    }
                    
                    # Clean old cache entries (older than 1 hour)
                    current_time = time.time()
                    keys_to_delete = []
                    for key, value in PAGINATION_CACHE.items():
                        if current_time - value.get("timestamp", 0) > 3600:
                            keys_to_delete.append(key)
                    for key in keys_to_delete:
                        del PAGINATION_CACHE[key]
                
                # Format response with pagination info
                try:
                    result_obj = json.loads(parsed_data)
                    if "pagination" in result_obj:
                        pagination_info = result_obj["pagination"]
                        footer = f"\n\n📄 Trang {pagination_info['current_page']}/{pagination_info['total_pages']} | Tổng: {pagination_info['total_items']} items"
                        if pagination_info["has_next"]:
                            footer += "\n💡 Dùng 'get_next_page' để xem trang tiếp theo"
                        return f"Response:\n{parsed_data}{footer}"
                except:
                    pass
                
                return f"Response:\n{parsed_data}"
            else:
                return "Response: Empty response from server"
                
    except Exception as e:
        logger.error(f"Error during execution: {e}", exc_info=True)
        return f"Tool execution error: {e}"

# Configure logging to stderr for debugging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    stream=sys.stderr
)
logger = logging.getLogger(__name__)

# Global token cache
_oauth_token_cache = {}

# ============================================================================
# SERVER CONFIGURATION
# ============================================================================

# Trong mcp_server.py, update phần configuration:
import os

# Server Configuration từ environment variables
SERVER_NAME = os.getenv("SERVER_NAME", "aom-server")
SERVER_VERSION = os.getenv("SERVER_VERSION", "2.0.0")
API_BASE_URL = os.getenv("API_BASE_URL", "https://api.spotify.com/v1")
LOG_LEVEL = os.getenv("LOG_LEVEL", "DEBUG")

# Set log level
logging.basicConfig(
    level=getattr(logging, LOG_LEVEL),
    format='%(asctime)s - %(levelname)s - %(message)s',
    stream=sys.stderr
)
# Initialize FastMCP server
mcp = FastMCP(SERVER_NAME)

# ============================================================================
# TOOL DEFINITIONS
# ============================================================================

"""
Tool definitions map - Define your API endpoints as MCP tools here

Each tool should include:
- name: Unique identifier for the tool
- description: Human-readable description of what the tool does
- input_schema: JSON Schema defining the expected input parameters
- method: HTTP method (get, post, put, delete, etc.)
- path_template: URL path with parameter placeholders like {id}
- execution_parameters: List defining how parameters are passed (path, query, header)
- request_body_content_type: Content type for POST/PUT requests (optional)
- security_requirements: Authentication requirements (optional)
"""
tool_definition_map = {
    # Example tool - TODO: Replace with your actual API endpoints
     "get_status_by_app_code": {
       "name": "get_status_by_app_code",
       "description": "Tool dùng để lấy các cảnh báo trạng thái của ứng dụng đang có từ hệ thống AOM trạng thái của ứng dụng theo mã (service_code, app_code, mã của ứng dụng, ứng dụng có mã)",
       "input_schema": {
           "type": "object",
           "properties": {
               "app_code": {
                   "type": "string",
                   "description": "Application code (e.g., VTN_CNTT_VAS_456)"
               }
           },
           "required": ["app_code"]
       },
       "method": "post",
       "path_template": "AOM_Webservice/AomWebservice",  # TODO: Update path
       "execution_parameters": [],
       "request_body_content_type": "text/xml;charset=UTF-8",
       "security_requirements": []
   },
   
   # Thêm GET_QUEUE_BY_APP_CODE
   "get_queue_by_app_code": {
       "name": "get_queue_by_app_code",
       "description": "Tool dùng để lấy các cảnh báo tồn queue theo thời gian của ứng dụng đang có từ hệ thống AOM trạng thái của ứng dụng theo mã (service_code, app_code, mã của ứng dụng, ứng dụng có mã)",
       "input_schema": {
           "type": "object",
           "properties": {
               "app_code": {
                   "type": "string",
                   "description": "Application code (e.g., VTN_CNTT_BSS_004)"
               }
           },
           "required": ["app_code"]
       },
       "method": "post",
       "path_template": "AOM_Webservice/AomWebservice",
       "execution_parameters": [],
       "request_body_content_type": "text/xml;charset=UTF-8",
       "security_requirements": []
   },
   
   # Thêm GET_ERROR_LOG_BY_APP_CODE
   "get_error_log_by_app_code": {
       "name": "get_error_log_by_app_code",
       "description": "Tool dùng để lấy các cảnh báo mã log lỗi của ứng dụng đang có từ hệ thống AOM trạng thái của ứng dụng theo mã (service_code, app_code, mã của ứng dụng, ứng dụng có mã)",
       "input_schema": {
           "type": "object",
           "properties": {
               "app_code": {
                   "type": "string",
                   "description": "Application code (e.g., VTN_CNTT_VAS_063)"
               }
           },
           "required": ["app_code"]
       },
       "method": "post",
       "path_template": "AOM_Webservice/AomWebservice",
       "execution_parameters": [],
       "request_body_content_type": "text/xml;charset=UTF-8",
       "security_requirements": []
   },
   
   # Thêm GET_UPDATE_LOG_BY_APP_CODE
   "get_update_log_by_app_code": {
       "name": "get_update_log_by_app_code",
       "description": "Tool dùng để lấy các cảnh báo cập nhật log của ứng dụng đang có từ hệ thống AOM trạng thái của ứng dụng theo mã (service_code, app_code, mã của ứng dụng, ứng dụng có mã)",
       "input_schema": {
           "type": "object",
           "properties": {
               "app_code": {
                   "type": "string",
                   "description": "Application code (e.g., VTN_CNTT_VAS_043)"
               }
           },
           "required": ["app_code"]
       },
       "method": "post",
       "path_template": "AOM_Webservice/AomWebservice",
       "execution_parameters": [],
       "request_body_content_type": "text/xml;charset=UTF-8",
       "security_requirements": []
   },    
    # TODO: Add more tool definitions here following the same pattern
}

# ============================================================================
# SECURITY SCHEMES
# ============================================================================

"""
Security schemes configuration - Define authentication methods here

Common types:
- apiKey: Simple API key authentication
- http: Basic or Bearer token authentication
- oauth2: OAuth2 flows (client credentials, authorization code, etc.)
- openIdConnect: OpenID Connect authentication
"""
security_schemes = {
    # API Key authentication example
   "spotify_oauth": {
       "type": "oauth2",
       "summary": "Spotify OAuth2 authentication",
       "flows": {
           "clientCredentials": {
               "tokenUrl": "https://accounts.spotify.com/api/token",
               "scopes": {
                   "user-read-private": "Read user profile",
                   "user-read-email": "Read user email"
               }
           }
       }
   },
    "api_key": {
        "type": "apiKey",
        "name": "X-API-Key",           # TODO: Update header name
        "in": "header",                # Can be "header", "query", or "cookie"
        "summary": "API Key authentication for accessing endpoints"
    },
    
    # OAuth2 authentication example
    "oauth2_auth": {
        "type": "oauth2",
        "summary": "OAuth2 authentication with multiple flows",
        "flows": {
            "clientCredentials": {
                "tokenUrl": "https://api.example.com/oauth/token",  # TODO: Update token URL
                "scopes": {
                    "read": "Read access to resources",
                    "write": "Write access to resources",
                    "admin": "Administrative access"
                }
            }
        }
    },
    
    # Basic HTTP authentication example
    "basic_auth": {
        "type": "http",
        "scheme": "basic",
        "summary": "HTTP Basic authentication"
    },
    
    # Bearer token authentication example
    "bearer_auth": {
        "type": "http",
        "scheme": "bearer",
        "bearerFormat": "JWT",         # Optional: specify token format
        "summary": "HTTP Bearer token authentication"
    }
    
    # TODO: Add or modify security schemes as needed
}

# ============================================================================
# OAUTH2 TOKEN MANAGEMENT
# ============================================================================

async def acquire_oauth2_token(scheme_name, scheme):
    """
    Acquires an OAuth2 token using client credentials flow
    """
    global _oauth_token_cache
    try:
        env_prefix = scheme_name.replace('_', '-').upper()
        client_id = os.environ.get(f"OAUTH_CLIENT_ID_{env_prefix}")
        client_secret = os.environ.get(f"OAUTH_CLIENT_SECRET_{env_prefix}")
        scopes = os.environ.get(f"OAUTH_SCOPES_{env_prefix}")

        if not client_id or not client_secret:
            logger.error(f"Missing OAuth2 client credentials for scheme '{scheme_name}'")
            logger.error(f"Required environment variables: OAUTH_CLIENT_ID_{env_prefix}, OAUTH_CLIENT_SECRET_{env_prefix}")
            return None

        cache_key = f"{scheme_name}_{client_id}"
        cached_token = _oauth_token_cache.get(cache_key)
        now = time.time()

        if cached_token and cached_token["expires_at"] > now:
            seconds_remaining = int(cached_token["expires_at"] - now)
            logger.info(f"Using cached OAuth2 token for '{scheme_name}' (expires in {seconds_remaining} seconds)")
            return cached_token["token"]

        token_url = None
        grant_type = None

        if scheme.get("flows", {}).get("clientCredentials", {}).get("tokenUrl"):
            token_url = scheme["flows"]["clientCredentials"]["tokenUrl"]
            grant_type = "client_credentials"
            logger.info(f"Using client credentials flow for '{scheme_name}'")
        elif scheme.get("flows", {}).get("password", {}).get("tokenUrl"):
            token_url = scheme["flows"]["password"]["tokenUrl"]
            grant_type = "password"
            logger.info(f"Using password flow for '{scheme_name}'")
        else:
            logger.error(f"No supported OAuth2 flow found for '{scheme_name}'")
            return None

        data = {"grant_type": grant_type}
        if scopes:
            data["scope"] = scopes

        if grant_type == "password":
            username = os.environ.get(f"OAUTH_USERNAME_{env_prefix}")
            password = os.environ.get(f"OAUTH_PASSWORD_{env_prefix}")
            if username and password:
                data["username"] = username
                data["password"] = password
            else:
                logger.error(f"Missing username/password for OAuth2 password flow: OAUTH_USERNAME_{env_prefix}, OAUTH_PASSWORD_{env_prefix}")
                return None

        logger.info(f"Requesting OAuth2 token from {token_url}")

        auth = requests.auth.HTTPBasicAuth(client_id, client_secret)

        response = requests.post(token_url, data=data, auth=auth)
        response.raise_for_status()
        response_data = response.json()

        if "access_token" in response_data:
            token = response_data["access_token"]
            expires_in = response_data.get("expires_in", 3600)  # Default to 1 hour
            
            # Cache the token with 1-minute buffer
            _oauth_token_cache[cache_key] = {
                "token": token,
                "expires_at": now + expires_in - 60
            }
            
            logger.info(f"Successfully acquired OAuth2 token for '{scheme_name}' (expires in {expires_in} seconds)")
            return token
        else:
            logger.error(f"Failed to acquire OAuth2 token for '{scheme_name}': No access_token in response")
            return None

    except requests.exceptions.RequestException as e:
        logger.error(f"Error acquiring OAuth2 token for '{scheme_name}': {e}")
        return None
    except Exception as e:
        logger.error(f"Unexpected error acquiring OAuth2 token for '{scheme_name}': {e}")
        return None

# ============================================================================
# TOOL EXECUTION ENGINE
# ============================================================================

async def execute_api_tool(tool_name, definition, tool_args, all_security_schemes):
   """
   Executes an API tool with the provided arguments
   """
   try:
       # Kiểm tra nếu là SOAP request
       if tool_name in ["get_status_by_app_code", "get_queue_by_app_code", 
                        "get_error_log_by_app_code", "get_update_log_by_app_code"]:
           
           # Lấy tất cả params từ tool_args
           params = {}
           if "app_code" in tool_args:
               params["APP_CODE"] = tool_args["app_code"]
           # Thêm các params khác nếu có
           for key, value in tool_args.items():
               if key != "app_code":
                   params[key.upper()] = value
           
           code_mapping = {
               "get_status_by_app_code": "GET_STATUS_BY_APP_CODE",
               "get_queue_by_app_code": "GET_QUEUE_BY_APP_CODE",
               "get_error_log_by_app_code": "GET_ERROR_LOG_BY_APP_CODE",
               "get_update_log_by_app_code": "GET_UPDATE_LOG_BY_APP_CODE"
           }
           
           soap_body = build_soap_request(code_mapping[tool_name], params, "6f2efd0770ec8d37c22a0e885a32707f", "bed0c2ddbfff2e0e3077e2dc2885b38a")
           
           headers = {
               "Content-Type": "text/xml;charset=UTF-8",
               "SOAPAction": "getDataJson"
           }
           
           request_url = urljoin(API_BASE_URL, definition["path_template"])
           logger.info("="*50)
           logger.info(f"SOAP REQUEST DETAILS:")
           logger.info(f"Tool Name: {tool_name}")
           logger.info(f"URL: {request_url}")
           logger.info(f"Headers: {json.dumps(headers, indent=2)}")
           logger.info(f"SOAP Body:\n{soap_body}")
           logger.info("="*50)
           
           try:
               logging.error(f"SEND REQUEST SUCCESS TO AOM")
               response = requests.post(request_url, data=soap_body, headers=headers)
               logger.info("="*50)
               logger.info(f"RESPONSE DETAILS:")
               logger.info(f"Status Code: {response.status_code}")
               logger.info(f"Status Reason: {response.reason}")
               logger.info(f"Response Headers: {json.dumps(dict(response.headers), indent=2)}")
               logger.info(f"Response Content Length: {len(response.content)}")
               logger.info(f"Response Text (full):\n{response.text}")
               logger.info(f"Response Raw Content:\n{response.content}")
               logger.info("="*50)
                # Check for specific status codes
               if response.status_code == 404:
                   logger.error(f"404 NOT FOUND - URL may be incorrect: {request_url}")
                   return f"Error 404: Endpoint not found at {request_url}"
               
               if response.status_code >= 400:
                   logger.error(f"HTTP Error {response.status_code}: {response.reason}")
                   return f"HTTP Error {response.status_code}: {response.reason}\nResponse: {response.text}"
               
               # Parse response
               if response.text:
                   parsed_data = parse_soap_response(response.text)
                   return f"Response:\n{parsed_data}"
               else:
                   logger.warning("Empty response received")
                   return "Response: Empty response from server"
                   
           except requests.exceptions.Timeout as e:
               logger.error(f"REQUEST TIMEOUT after 30 seconds: {e}")
               return f"Error: Request timeout - {e}"
               
           except requests.exceptions.ConnectionError as e:
               logger.error(f"CONNECTION ERROR: {e}")
               logger.error(f"Failed to connect to: {request_url}")
               return f"Error: Connection failed to {request_url} - {e}"
               
           except requests.exceptions.RequestException as e:
               logger.error(f"REQUEST EXCEPTION: {type(e).__name__}")
               logger.error(f"Error details: {e}")
               logger.error(f"Full traceback:", exc_info=True)
               return f"Request Error: {type(e).__name__} - {e}"
               
           except Exception as e:
               logger.error(f"UNEXPECTED ERROR: {type(e).__name__}")
               logger.error(f"Error details: {e}")
               logger.error(f"Full traceback:", exc_info=True)
               return f"Unexpected Error: {type(e).__name__} - {e}"
               # Parse SOAP response
            #    parsed_data = parse_soap_response(response.text)
            #    return f"Response:\n{parsed_data}"
               
           except requests.exceptions.RequestException as e:
               logging.error(f"SEND REQUEST FAILED TO AOM")
               return format_api_error(e)
       # [Phần code REST API giữ nguyên như cũ từ STEP 1 đến STEP 5]
   except Exception as e:
       return format_api_error(e)
# ============================================================================
# AUTHENTICATION HELPER FUNCTIONS
# ============================================================================

def can_satisfy_security_scheme(scheme_name, scheme):
    """
    Checks if we can satisfy a security scheme based on available environment variables
    """
    if not scheme:
        return False

    env_prefix = scheme_name.replace('_', '-').upper()

    if scheme["type"] == "apiKey":
        return bool(os.environ.get(f"API_KEY_{env_prefix}"))
    
    if scheme["type"] == "http":
        scheme_type = scheme.get("scheme", "").lower()
        if scheme_type == "bearer":
            return bool(os.environ.get(f"BEARER_TOKEN_{env_prefix}"))
        elif scheme_type == "basic":
            return bool(os.environ.get(f"BASIC_USERNAME_{env_prefix}") and 
                        os.environ.get(f"BASIC_PASSWORD_{env_prefix}"))
    
    if scheme["type"] == "oauth2":
        if os.environ.get(f"OAUTH_TOKEN_{env_prefix}"):
            return True
        if (os.environ.get(f"OAUTH_CLIENT_ID_{env_prefix}") and 
            os.environ.get(f"OAUTH_CLIENT_SECRET_{env_prefix}")):
            return bool(scheme.get("flows", {}).get("clientCredentials") or 
                        scheme.get("flows", {}).get("password"))

    if scheme["type"] == "openIdConnect":
        return bool(os.environ.get(f"OPENID_TOKEN_{env_prefix}"))
    
    return False

async def apply_security_scheme(scheme_name, scheme, scopes_array, headers, query_params):
    """
    Applies a security scheme to the request
    """
    env_prefix = scheme_name.replace('_', '-').upper()
    
    if scheme["type"] == "apiKey":
        api_key = os.environ.get(f"API_KEY_{env_prefix}")
        if api_key:
            if scheme["in"] == "header":
                headers[scheme["name"]] = api_key
            elif scheme["in"] == "query":
                query_params[scheme["name"]] = api_key
            elif scheme["in"] == "cookie":
                headers["Cookie"] = f"{scheme['name']}={api_key}"
            logger.info(f"Applied API key '{scheme_name}' in {scheme['in']} '{scheme['name']}'")
            
    elif scheme["type"] == "http":
        scheme_type = scheme.get("scheme", "").lower()
        if scheme_type == "bearer":
            token = os.environ.get(f"BEARER_TOKEN_{env_prefix}")
            if token:
                headers["Authorization"] = f"Bearer {token}"
                logger.info(f"Applied Bearer token for '{scheme_name}'")
        elif scheme_type == "basic":
            username = os.environ.get(f"BASIC_USERNAME_{env_prefix}")
            password = os.environ.get(f"BASIC_PASSWORD_{env_prefix}")
            if username and password:
                import base64
                credentials = base64.b64encode(f"{username}:{password}".encode()).decode()
                headers["Authorization"] = f"Basic {credentials}"
                logger.info(f"Applied Basic authentication for '{scheme_name}'")

    elif scheme["type"] == "oauth2":
        token = os.environ.get(f"OAUTH_TOKEN_{env_prefix}")
        if not token:
            token = await acquire_oauth2_token(scheme_name, scheme)
        
        if token:
            headers["Authorization"] = f"Bearer {token}"
            logger.info(f"Applied OAuth2 token for '{scheme_name}'")
            if scopes_array:
                logger.debug(f"Requested scopes: {', '.join(scopes_array)}")
    
    elif scheme["type"] == "openIdConnect":
        open_id_token = os.environ.get(f"OPENID_TOKEN_{env_prefix}")
        if open_id_token:
            headers["Authorization"] = f"Bearer {open_id_token}"
            logger.info(f"Applied OpenID Connect token for '{scheme_name}'")
            if scopes_array:
                logger.debug(f"Requested scopes: {', '.join(scopes_array)}")

def format_security_requirements(security_requirements):
    """
    Formats security requirements for human-readable logging
    """
    return " OR ".join([
        "[" + " AND ".join([
            f"{name} (scopes: {', '.join(scopes)})" if scopes else name
            for name, scopes in req.items()
        ]) + "]" for req in security_requirements
    ])

# ============================================================================
# UTILITY FUNCTIONS
# ============================================================================

def format_api_error(error):
    """
    Formats API errors for better readability and debugging
    """
    message = "API request failed."
    if isinstance(error, requests.exceptions.HTTPError):
        message = f"API Error: Status {error.response.status_code} ({error.response.reason or 'No status text'})"
        try:
            response_data = error.response.json()
            message += f"\nResponse: {json.dumps(response_data, indent=2)}"
        except json.JSONDecodeError:
            message += f"\nResponse: {error.response.text}"
    elif isinstance(error, requests.exceptions.ConnectionError):
        message = f"Network Error: No response received from server. ({error})"
    else:
        message = f"Request Setup Error: {error}"
    
    return message

# ============================================================================
# DYNAMIC TOOL REGISTRATION WITH FASTMCP
# ============================================================================

def register_tools_with_fastmcp():
    """
    Dynamically register all tools from tool_definition_map with FastMCP
    """
    import inspect
    from typing import Optional, Any
    
    for tool_name, definition in tool_definition_map.items():
        # Get input schema properties
        input_schema = definition.get("input_schema", {})
        properties = input_schema.get("properties", {})
        required_params = input_schema.get("required", [])
        
        # Build function signature dynamically
        params = []
        annotations = {}
        defaults = {}
        
        for prop_name, prop_schema in properties.items():
            # Determine Python type from JSON schema type
            json_type = prop_schema.get("type", "string")
            type_mapping = {
                "string": str,
                "number": float,
                "integer": int,
                "boolean": bool,
                "object": dict,
                "array": list
            }
            python_type = type_mapping.get(json_type, Any)
            
            # Check if parameter is optional
            if prop_name not in required_params:
                python_type = Optional[python_type]
                default_value = prop_schema.get("default", None)
                defaults[prop_name] = default_value
            
            params.append(prop_name)
            annotations[prop_name] = python_type
        
        # Create function with specific parameters
        def create_tool_wrapper(name, def_copy, param_names, param_annotations, param_defaults):
            # Build the function dynamically with exec
            func_code = f"""
async def {name}({', '.join([f'{p}=param_defaults.get("{p}", inspect.Parameter.empty)' if p in param_defaults else p for p in param_names])}):
    '''
    {def_copy.get("description", "API tool function")}
    '''
    # Collect all parameters into kwargs
    kwargs = {{}}
    for param_name in param_names:
        if param_name in locals():
            value = locals()[param_name]
            if value is not None:
                kwargs[param_name] = value
    
    # Call the execute function
    return await execute_api_tool("{name}", def_copy, kwargs, security_schemes)
"""
            
            # Create local namespace for exec
            local_namespace = {
                'execute_api_tool': execute_api_tool,
                'def_copy': def_copy,
                'security_schemes': security_schemes,
                'param_names': param_names,
                'param_defaults': param_defaults,
                'inspect': inspect
            }
            
            # Execute the function code
            exec(func_code, local_namespace)
            
            # Get the created function
            tool_func = local_namespace[name]
            
            # Add annotations
            tool_func.__annotations__ = param_annotations
            tool_func.__annotations__['return'] = str
            
            return tool_func
        
        # Create the tool function
        tool_func = create_tool_wrapper(
            tool_name, 
            definition.copy(), 
            params,
            annotations,
            defaults
        )
        
        # Register with FastMCP
        mcp.tool(tool_func)
        
        logger.info(f"Registered tool with FastMCP: {tool_name}")

# ============================================================================
# Xử lý SOAP request
# ============================================================================

def build_soap_request(code: str, params: dict, username: str, password: str) -> str:
   """Build SOAP XML request với params và credentials động"""
   params_xml = ""
   for param_name, param_value in params.items():
       params_xml += f"""
           <params>
              <name>{param_name}</name>
              <value>{param_value}</value>
           </params>"""
   
   return f"""<soapenv:Envelope xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
                 xmlns:ser="http://service.webservice.aom.viettel.com/">
  <soapenv:Header/>
  <soapenv:Body>
     <ser:getDataJson>
        <authorityBO>
           <userName>{username}</userName>
           <password>{password}</password>
           <requestId/>
        </authorityBO>
        <requestInputBO>
           <code>{code}</code>
           <compressData/>{params_xml}
        </requestInputBO>
     </ser:getDataJson>
  </soapenv:Body>
</soapenv:Envelope>"""

# ============================================================================
# Thêm hàm parse SOAP response
# ============================================================================

def parse_soap_response(soap_response: str) -> str:
   """Parse SOAP response và extract JSON data"""
   match = re.search(r'<dataJson>([\s\S]*?)</dataJson>', soap_response)
   if match:
       data_json_raw = match.group(1)
       # Decode &quot; => "
       data_json_string = data_json_raw.replace('&quot;', '"')
       try:
           obj = json.loads(data_json_string)
           return json.dumps(obj, indent=2)
       except json.JSONDecodeError:
           return data_json_raw
   return soap_response

# ============================================================================
# ADDITIONAL EXAMPLE TOOLS (Optional - can be removed)
# ============================================================================
@mcp.tool
async def get_status_by_app_code(app_code: str) -> str:
   """Get status by application code"""
   return await execute_api_tool(
       "get_status_by_app_code",
       tool_definition_map["get_status_by_app_code"],
       {"app_code": app_code},
       security_schemes
   )

@mcp.tool
async def get_queue_by_app_code(app_code: str) -> str:
   """Get queue by application code"""
   return await execute_api_tool(
       "get_queue_by_app_code",
       tool_definition_map["get_queue_by_app_code"],
       {"app_code": app_code},
       security_schemes
   )

@mcp.tool
async def get_error_log_by_app_code(app_code: str) -> str:
   """Get error logs by application code"""
   return await execute_api_tool(
       "get_error_log_by_app_code",
       tool_definition_map["get_error_log_by_app_code"],
       {"app_code": app_code},
       security_schemes
   )

@mcp.tool
async def get_update_log_by_app_code(app_code: str) -> str:
   """Get update logs by application code"""
   return await execute_api_tool(
       "get_update_log_by_app_code",
       tool_definition_map["get_update_log_by_app_code"],
       {"app_code": app_code},
       security_schemes
   )

@mcp.tool
async def health_check() -> str:
    """
    Check if the MCP server is running
    
    Returns:
        Server status message
    """
    return f"{SERVER_NAME} MCP Server v{SERVER_VERSION} is running"

@mcp.tool
async def list_available_tools() -> str:
    """
    List all available tools in this server
    
    Returns:
        JSON list of tool names and descriptions
    """
    tools = []
    for name, definition in tool_definition_map.items():
        tools.append({
            "name": name,
            "description": definition.get("description", "No description")
        })
    return json.dumps(tools, indent=2)
# ============================================================================
# TOOLS FOR PAGINATION
# ============================================================================

@mcp.tool
async def get_next_page(session_id: str, tool_name: str) -> str:
    """
    Lấy trang tiếp theo của kết quả trước đó
    
    Args:
        session_id: Session ID của request
        tool_name: Tên tool đã gọi trước đó
    
    Returns:
        Trang dữ liệu tiếp theo
    """
    cache_key = f"{session_id}_{tool_name}"
    if cache_key in PAGINATION_CACHE:
        cached = PAGINATION_CACHE[cache_key]
        current_page = cached.get("current_page", 1)
        next_page = current_page + 1
        
        # Re-execute tool with new page
        return await execute_with_pagination(
            tool_name=cached["tool_name"],
            tool_args=cached["tool_args"],
            page=next_page
        )
    else:
        return json.dumps({
            "error": "Không tìm thấy dữ liệu phân trang cho session này",
            "hint": "Vui lòng thực hiện query mới"
        })

@mcp.tool
async def get_page(session_id: str, tool_name: str, page_number: int) -> str:
    """
    Lấy trang cụ thể của kết quả
    
    Args:
        session_id: Session ID của request
        tool_name: Tên tool
        page_number: Số trang cần lấy
    
    Returns:
        Dữ liệu của trang được chỉ định
    """
    cache_key = f"{session_id}_{tool_name}"
    if cache_key in PAGINATION_CACHE:
        cached = PAGINATION_CACHE[cache_key]
        return await execute_with_pagination(
            tool_name=cached["tool_name"],
            tool_args=cached["tool_args"],
            page=page_number
        )
    else:
        return json.dumps({
            "error": "Không tìm thấy dữ liệu cho session này",
            "hint": "Vui lòng thực hiện query mới"
        })

# ============================================================================
# UPDATED TOOL DEFINITIONS WITH PAGINATION
# ============================================================================

@mcp.tool
async def get_error_log_by_app_code_with_pagination(
    app_code: str, 
    page: int = 1, 
    page_size: int = 10,
    session_id: Optional[str] = None
) -> str:
    """
    Get error logs by application code với phân trang
    
    Args:
        app_code: Application code
        page: Số trang (default: 1)
        page_size: Kích thước trang (default: 10)
        session_id: Session ID để lưu cache phân trang
    """
    return await execute_api_tool_with_pagination(
        "get_error_log_by_app_code",
        tool_definition_map["get_error_log_by_app_code"],
        {"app_code": app_code},
        {},
        page=page,
        page_size=page_size,
        session_id=session_id
    )

@mcp.tool
async def get_update_log_by_app_code_with_pagination(
    app_code: str,
    page: int = 1,
    page_size: int = 10,
    session_id: Optional[str] = None
) -> str:
    """
    Get update logs by application code với phân trang
    
    Args:
        app_code: Application code
        page: Số trang (default: 1)
        page_size: Kích thước trang (default: 10)
        session_id: Session ID để lưu cache phân trang
    """
    return await execute_api_tool_with_pagination(
        "get_update_log_by_app_code",
        tool_definition_map["get_update_log_by_app_code"],
        {"app_code": app_code},
        {},
        page=page,
        page_size=page_size,
        session_id=session_id
    )

# ============================================================================
# SERVER LIFECYCLE MANAGEMENT
# ============================================================================

def main():
    """
    Main function to initialize and start the MCP server with SSE transport
    """
    try:
        # Register all tools from tool_definition_map
        register_tools_with_fastmcp()
        
        tool_count = len(tool_definition_map) + 2  # +2 for health_check and list_available_tools
        security_count = len(security_schemes)
        
        logger.info("============================================================================")
        logger.info(f"{SERVER_NAME} MCP Server (v{SERVER_VERSION}) started successfully")
        logger.info(f"API Base URL: {API_BASE_URL or 'Not specified'}")
        logger.info(f"Available Tools: {tool_count}")
        logger.info(f"Security Schemes: {security_count}")
        logger.info(f"Transport: SSE (Server-Sent Events)")
        logger.info(f"Server will run on: http://0.0.0.0:8000/sse")
        logger.info("============================================================================")
        
        tool_names = list(tool_definition_map.keys())
        logger.info(f"Registered tools: {', '.join(tool_names)}")
        
        scheme_names = list(security_schemes.keys())
        if scheme_names:
            logger.info(f"Available authentication methods: {', '.join(scheme_names)}")
        
        # Run the FastMCP server with SSE transport
        mcp.run(
            transport="sse",
            host="0.0.0.0",
            port=8000
        )

    except Exception as e:
        logger.error(f"Fatal error during server startup: {e}")
        import traceback
        logger.error(traceback.format_exc())
        sys.exit(1)

def cleanup(signum, frame):
    """
    Cleanup function for graceful shutdown
    """
    logger.info("Shutting down MCP server gracefully...")
    
    global _oauth_token_cache
    _oauth_token_cache.clear()
    logger.info("Cleared OAuth token cache")
    
    # Additional cleanup tasks can be added here
    sys.exit(0)

# ============================================================================
# SIGNAL HANDLERS AND STARTUP
# ============================================================================

if __name__ == "__main__":
    signal.signal(signal.SIGINT, cleanup)
    signal.signal(signal.SIGTERM, cleanup)
    
    try:
        main()
    except Exception as e:
        logger.error(f"Fatal error in main execution: {e}")
        sys.exit(1)