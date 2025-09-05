#!/usr/bin/env python3
"""
MCP Server - Refactored Version
"""

import os
import sys
import logging
import signal

from fastmcp import FastMCP

# Import configurations and handlers
from config.tools import tool_definition_map, register_tools
from config.security import security_schemes
from utils.auth_handler import AuthHandler

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    stream=sys.stderr
)
logger = logging.getLogger(__name__)

# Server Configuration
SERVER_NAME = os.getenv("SERVER_NAME", "aom-api")
SERVER_VERSION = os.getenv("SERVER_VERSION", "1.0.0")
API_BASE_URL = os.getenv("API_BASE_URL", "https://api.example.com/v1")
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
DEFAULT_RESULT_LIMIT = 10

# Set log level
logging.getLogger().setLevel(getattr(logging, LOG_LEVEL))

# Initialize FastMCP server
mcp = FastMCP(SERVER_NAME)

# ============================================================================
# SERVER LIFECYCLE
# ============================================================================

def main():
    """Main function to initialize and start the MCP server"""
    try:
        # Register all tools from config/tools.py
        register_tools(mcp, API_BASE_URL, DEFAULT_RESULT_LIMIT)
        
        tool_count = len(tool_definition_map) + 2  # +2 for health_check and list_available_tools
        security_count = len(security_schemes)
        
        logger.info("=" * 70)
        logger.info(f"{SERVER_NAME} MCP Server (v{SERVER_VERSION}) started")
        logger.info(f"API Base URL: {API_BASE_URL}")
        logger.info(f"Available Tools: {tool_count}")
        logger.info(f"Security Schemes: {security_count}")
        logger.info(f"Default Result Limit: {DEFAULT_RESULT_LIMIT}")
        logger.info(f"Transport: SSE (http://0.0.0.0:8000/sse)")
        logger.info("=" * 70)
        
        tool_names = list(tool_definition_map.keys())
        logger.info(f"Registered tools: {', '.join(tool_names)}")
        
        # Run the FastMCP server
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
    """Cleanup function for graceful shutdown"""
    logger.info("Shutting down MCP server...")
    # Clear any cached tokens
    AuthHandler.clear_cache()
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
        logger.error(f"Fatal error: {e}")
        sys.exit(1)