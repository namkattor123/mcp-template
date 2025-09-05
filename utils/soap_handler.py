"""
SOAP request and response handler
"""

import os
import re
import json
import logging

logger = logging.getLogger(__name__)

# Import credentials from environment variables (secrets)
AOM_USERNAME = os.getenv("AOM_USERNAME", "")
AOM_PASSWORD = os.getenv("AOM_PASSWORD", "")

def build_soap_request(code: str, params: dict) -> str:
    """
    Build SOAP XML request with dynamic params and credentials from secrets
    
    Args:
        code: The operation code (e.g., GET_STATUS_BY_APPLICATION_CODE)
        params: Dictionary of parameters
    
    Returns:
        SOAP XML request string
    """
    if not AOM_USERNAME or not AOM_PASSWORD:
        logger.warning("AOM credentials not found in environment variables")
    
    # Build parameters XML
    params_xml = ""
    for param_name, param_value in params.items():
        # Skip limit parameter for SOAP request, only use it for result limiting
        if param_name != "limit":
            params_xml += f"""
           <params>
              <name>{param_name.upper()}</name>
              <value>{param_value}</value>
           </params>"""
    
    return f"""<soapenv:Envelope xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
                 xmlns:ser="http://service.webservice.aom.viettel.com/">
  <soapenv:Header/>
  <soapenv:Body>
     <ser:getDataJson>
        <authorityBO>
           <userName>{AOM_USERNAME}</userName>
           <password>{AOM_PASSWORD}</password>
           <requestId/>
        </authorityBO>
        <requestInputBO>
           <code>{code}</code>
           <compressData/>{params_xml}
        </requestInputBO>
     </ser:getDataJson>
  </soapenv:Body>
</soapenv:Envelope>"""

def parse_soap_response(soap_response: str, limit: int = 10) -> str:
    """
    Parse SOAP response and extract JSON data with result limiting
    
    Args:
        soap_response: Raw SOAP XML response
        limit: Maximum number of results to return
    
    Returns:
        Formatted JSON string with limited results
    """
    match = re.search(r'<dataJson>([\s\S]*?)</dataJson>', soap_response)
    if match:
        data_json_raw = match.group(1)
        # Decode &quot; => "
        data_json_string = data_json_raw.replace('&quot;', '"')
        try:
            obj = json.loads(data_json_string)
            
            # Apply limit to results if response is a list
            if isinstance(obj, list) and len(obj) > limit:
                obj = obj[:limit]
                logger.info(f"Limited results to {limit} records")
            
            # Apply limit to nested data if it's an object with a data/results field
            elif isinstance(obj, dict):
                for key in ['data', 'results', 'items', 'records']:
                    if key in obj and isinstance(obj[key], list) and len(obj[key]) > limit:
                        obj[key] = obj[key][:limit]
                        logger.info(f"Limited {key} to {limit} records")
                        break
            
            return json.dumps(obj, indent=2, ensure_ascii=False)
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse JSON from SOAP response: {e}")
            return data_json_raw
    
    logger.warning("No dataJson element found in SOAP response")
    return soap_response