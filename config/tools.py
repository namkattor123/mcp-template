"""
Tool definitions and registration for MCP Server
"""

from typing import Optional
from fastmcp import FastMCP

# Tool definitions map
tool_definition_map = {
    "get_status_by_application_code": {
        "name": "get_status_by_application_code",
       "description": "Tool dùng để lấy các cảnh báo trạng thái (down/up) của ứng dụng đang có từ hệ thống AOM trạng thái của ứng dụng theo mã (service_code, app_code, mã của ứng dụng, ứng dụng có mã)",
        "input_schema": {
            "type": "object",
            "properties": {
                "application_code": {
                    "type": "string",
                    "description": "Application code (e.g., VTN_CNTT_VAS_456)"
                },
                "limit": {
                    "type": "integer",
                    "description": "Maximum number of results to return",
                    "default": 10
                }
            },
            "required": ["application_code"]
        },
        "method": "post",
        "path_template": "AOM_Webservice/AomWebservice",
        "execution_parameters": [],
        "request_body_content_type": "text/xml;charset=UTF-8",
        "security_requirements": []
    },
    
    "get_queue_by_application_code": {
        "name": "get_queue_by_application_code",
       "description": "Tool dùng để lấy các cảnh báo tồn queue theo thời gian của ứng dụng đang có từ hệ thống AOM trạng thái của ứng dụng theo mã (service_code, app_code, mã của ứng dụng, ứng dụng có mã)",
        "input_schema": {
            "type": "object",
            "properties": {
                "application_code": {
                    "type": "string",
                    "description": "Application code (e.g., VTN_CNTT_BSS_004)"
                },
                "limit": {
                    "type": "integer",
                    "description": "Maximum number of results to return",
                    "default": 10
                }
            },
            "required": ["application_code"]
        },
        "method": "post",
        "path_template": "AOM_Webservice/AomWebservice",
        "execution_parameters": [],
        "request_body_content_type": "text/xml;charset=UTF-8",
        "security_requirements": []
    },
    
    "get_error_log_by_application_code": {
        "name": "get_error_log_by_application_code",
       "description": "Tool dùng để lấy các cảnh báo mã log lỗi của ứng dụng đang có từ hệ thống AOM trạng thái của ứng dụng theo mã (service_code, app_code, mã của ứng dụng, ứng dụng có mã)",
        "input_schema": {
            "type": "object",
            "properties": {
                "application_code": {
                    "type": "string",
                    "description": "Application code (e.g., VTN_CNTT_VAS_063)"
                },
                "limit": {
                    "type": "integer",
                    "description": "Maximum number of results to return",
                    "default": 10
                }
            },
            "required": ["application_code"]
        },
        "method": "post",
        "path_template": "AOM_Webservice/AomWebservice",
        "execution_parameters": [],
        "request_body_content_type": "text/xml;charset=UTF-8",
        "security_requirements": []
    },
    
    "get_update_log_by_application_code": {
        "name": "get_update_log_by_application_code",
       "description": "Tool dùng để lấy các cảnh báo cập nhật log của ứng dụng đang có từ hệ thống AOM trạng thái của ứng dụng theo mã (service_code, app_code, mã của ứng dụng, ứng dụng có mã)",
        "input_schema": {
            "type": "object",
            "properties": {
                "application_code": {
                    "type": "string",
                    "description": "Application code (e.g., VTN_CNTT_VAS_043)"
                },
                "limit": {
                    "type": "integer",
                    "description": "Maximum number of results to return",
                    "default": 10
                }
            },
            "required": ["application_code"]
        },
        "method": "post",
        "path_template": "AOM_Webservice/AomWebservice",
        "execution_parameters": [],
        "request_body_content_type": "text/xml;charset=UTF-8",
        "security_requirements": []
    },
    
    "get_module_by_module_group_code": {
        "name": "get_module_by_module_group_code",
       "description": "Tool dùng để lấy thông tin module theo mã nhóm module từ hệ thống DCIM",
        "input_schema": {
            "type": "object",
            "properties": {
                "module_group_code": {
                    "type": "string",
                    "description": "Module group code (e.g., VTN_CNTT_VAS_043_G1)"
                },
                "limit": {
                    "type": "integer",
                    "description": "Maximum number of results to return",
                    "default": 10
                }
            },
            "required": ["application_code"]
        },
        "method": "post",
        "path_template": "AOM_Webservice/AomWebservice",
        "execution_parameters": [],
        "request_body_content_type": "text/xml;charset=UTF-8",
        "security_requirements": []
    },
    
    "get_module_by_ip": {
        "name": "get_module_by_ip",
       "description": "Tool dùng để lấy thông tin module theo địa chỉ IP từ hệ thống DCIM",
        "input_schema": {
            "type": "object",
            "properties": {
                "ip": {
                    "type": "string",
                    "description": "IP address of the module (e.g., 192.168.1.1)"
                },
                "limit": {
                    "type": "integer",
                    "description": "Maximum number of results to return",
                    "default": 10
                }
            },
            "required": ["application_code"]
        },
        "method": "post",
        "path_template": "AOM_Webservice/AomWebservice",
        "execution_parameters": [],
        "request_body_content_type": "text/xml;charset=UTF-8",
        "security_requirements": []
    }
    
}

def register_tools(mcp: FastMCP, api_base_url: str, default_limit: int = 10):
    """
    Register all tools with the FastMCP server
    
    Args:
        mcp: FastMCP server instance
        api_base_url: Base URL for API calls
        default_limit: Default result limit
    """
    import json
    from utils.api_executor import execute_api_tool
    from config.security import security_schemes
    
    @mcp.tool
    async def get_status_by_application_code(application_code: str, limit: Optional[int] = default_limit) -> str:
        """Get status by application code with result limit"""
        return await execute_api_tool(
            "get_status_by_application_code",
            tool_definition_map["get_status_by_application_code"],
            {"application_code": application_code, "limit": limit},
            security_schemes,
            api_base_url
        )

    @mcp.tool
    async def get_queue_by_application_code(application_code: str, limit: Optional[int] = default_limit) -> str:
        """Get queue by application code with result limit"""
        return await execute_api_tool(
            "get_queue_by_application_code",
            tool_definition_map["get_queue_by_application_code"],
            {"application_code": application_code, "limit": limit},
            security_schemes,
            api_base_url
        )

    @mcp.tool
    async def get_error_log_by_application_code(application_code: str, limit: Optional[int] = default_limit) -> str:
        """Get error logs by application code with result limit"""
        return await execute_api_tool(
            "get_error_log_by_application_code",
            tool_definition_map["get_error_log_by_application_code"],
            {"application_code": application_code, "limit": limit},
            security_schemes,
            api_base_url
        )

    @mcp.tool
    async def get_update_log_by_application_code(application_code: str, limit: Optional[int] = default_limit) -> str:
        """Get update logs by application code with result limit"""
        return await execute_api_tool(
            "get_update_log_by_application_code",
            tool_definition_map["get_update_log_by_application_code"],
            {"application_code": application_code, "limit": limit},
            security_schemes,
            api_base_url
        )
    @mcp.tool
    async def get_service_by_ip(ip: str, offset: Optional[int] = 0, limit: Optional[int] = default_limit) -> str:
        """Get service information by IP address from DCIM system"""
        import os
        dcim_url = os.getenv("DCIM_URL", "http://localhost:8080")
        return await execute_api_tool(
            "get_service_by_ip",
            tool_definition_map["get_service_by_ip"],
            {"ip": ip, "offset": offset, "limit": limit},
            security_schemes,
            dcim_url
        )
    
    @mcp.tool
    async def get_service_by_group(group: str, offset: Optional[int] = 0, limit: Optional[int] = default_limit) -> str:
        """Get service information by group from DCIM system"""
        import os
        dcim_url = os.getenv("DCIM_URL", "http://localhost:8080")
        return await execute_api_tool(
            "get_service_by_group",
            tool_definition_map["get_service_by_group"],
            {"group": group, "offset": offset, "limit": limit},
            security_schemes,
            dcim_url
        )
    @mcp.tool
    async def health_check() -> str:
        """Check if the MCP server is running"""
        return f"{mcp.name} MCP Server is running"

    @mcp.tool
    async def list_available_tools() -> str:
        """List all available tools in this server"""
        tools = []
        for name, definition in tool_definition_map.items():
            tools.append({
                "name": name,
                "description": definition.get("description", "No description")
            })
        return json.dumps(tools, indent=2)