"""
API execution handler for MCP Server
"""

import json
import logging
from typing import Dict, Any
from urllib.parse import urljoin
import requests

from utils.soap_handler import build_soap_request, parse_soap_response
from utils.auth_handler import AuthHandler

logger = logging.getLogger(__name__)

async def execute_api_tool(tool_name: str, definition: dict, tool_args: dict, 
                          all_security_schemes: dict, api_base_url: str) -> str:
    """
    Executes an API tool with the provided arguments
    
    Args:
        tool_name: Name of the tool to execute
        definition: Tool definition
        tool_args: Arguments passed to the tool
        all_security_schemes: Available security schemes
        api_base_url: Base URL for the API
    
    Returns:
        String response from the API
    """
    try:
        # Check if this is a SOAP request
        if tool_name in ["get_status_by_application_code", "get_queue_by_application_code", 
                        "get_error_log_by_application_code", "get_update_log_by_application_code"]:
            
            # Extract parameters
            params = {}
            limit = tool_args.get("limit", 10)
            
            # Map application_code to APP_CODE for SOAP
            if "application_code" in tool_args:
                params["APP_CODE"] = tool_args["application_code"]
            
            # Add other params if needed
            for key, value in tool_args.items():
                if key not in ["application_code", "limit"]:
                    params[key.upper()] = value
            
            # Map tool names to SOAP operation codes
            code_mapping = {
                "get_status_by_application_code": "GET_STATUS_BY_APP_CODE",
                "get_queue_by_application_code": "GET_QUEUE_BY_APP_CODE",
                "get_error_log_by_application_code": "GET_ERROR_LOG_BY_APP_CODE",
                "get_update_log_by_application_code": "GET_UPDATE_LOG_BY_APP_CODE"
            }
            
            # Build SOAP request
            soap_body = build_soap_request(code_mapping[tool_name], params)
            
            headers = {
                "Content-Type": "text/xml;charset=UTF-8",
                "SOAPAction": "getDataJson"
            }
            
            request_url = urljoin(api_base_url, definition["path_template"])
            
            logger.debug(f"Executing SOAP request for {tool_name}")
            logger.debug(f"URL: {request_url}")
            logger.debug(f"Application Code: {params.get('APP_CODE')}")
            logger.debug(f"Result Limit: {limit}")
            
            try:
                response = requests.post(
                    request_url, 
                    data=soap_body, 
                    headers=headers,
                    timeout=30
                )
                
                if response.status_code == 404:
                    logger.error(f"404 NOT FOUND - URL may be incorrect: {request_url}")
                    return f"Error 404: Endpoint not found at {request_url}"
                
                if response.status_code >= 400:
                    logger.error(f"HTTP Error {response.status_code}: {response.reason}")
                    return f"HTTP Error {response.status_code}: {response.reason}"
                
                # Parse response with limit
                if response.text:
                    parsed_data = parse_soap_response(response.text, limit)
                    return f"Response (limited to {limit} records):\n{parsed_data}"
                else:
                    logger.warning("Empty response received")
                    return "Response: Empty response from server"
                    
            except requests.exceptions.Timeout:
                logger.error(f"Request timeout after 30 seconds")
                return "Error: Request timeout"
                
            except requests.exceptions.ConnectionError as e:
                logger.error(f"Connection error: {e}")
                return f"Error: Connection failed to {request_url}"
                
            except requests.exceptions.RequestException as e:
                logger.error(f"Request exception: {e}")
                return f"Request Error: {e}"
                
        else:
            # Handle REST API requests (if any)
            return await execute_rest_api(tool_name, definition, tool_args, 
                                         all_security_schemes, api_base_url)
            
    except Exception as e:
        logger.error(f"Unexpected error in execute_api_tool: {e}")
        return f"Error: {e}"

async def execute_rest_api(tool_name: str, definition: dict, tool_args: dict,
                          all_security_schemes: dict, api_base_url: str) -> str:
    """
    Execute REST API requests
    """
    try:
        method = definition.get("method", "get").upper()
        path_template = definition.get("path_template", "")
        
        # Build URL
        url = urljoin(api_base_url, path_template)
        
        # Apply security if needed
        headers = {}
        query_params = {}
        
        security_reqs = definition.get("security_requirements", [])
        if security_reqs:
            for req in security_reqs:
                for scheme_name in req:
                    if scheme_name in all_security_schemes:
                        await AuthHandler.apply_security_scheme(
                            scheme_name, 
                            all_security_schemes[scheme_name],
                            headers, 
                            query_params
                        )
        
        # Make request
        if method == "GET":
            response = requests.get(url, headers=headers, params={**query_params, **tool_args})
        elif method == "POST":
            response = requests.post(url, headers=headers, params=query_params, json=tool_args)
        elif method == "PUT":
            response = requests.put(url, headers=headers, params=query_params, json=tool_args)
        elif method == "DELETE":
            response = requests.delete(url, headers=headers, params=query_params)
        else:
            return f"Unsupported HTTP method: {method}"
        
        response.raise_for_status()
        return json.dumps(response.json(), indent=2)
        
    except Exception as e:
        logger.error(f"REST API error: {e}")
        return f"Error: {e}"