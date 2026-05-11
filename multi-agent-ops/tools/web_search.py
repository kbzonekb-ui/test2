"""Web search and HTTP request tool."""

import json

import httpx


async def http_get(url: str, headers: str = "{}") -> dict:
    try:
        parsed_headers = json.loads(headers) if isinstance(headers, str) else headers
        async with httpx.AsyncClient(timeout=30, follow_redirects=True) as client:
            response = await client.get(url, headers=parsed_headers)
            return {
                "status_code": response.status_code,
                "url": str(response.url),
                "headers": dict(response.headers),
                "body": response.text[:10000],
                "truncated": len(response.text) > 10000,
            }
    except Exception as e:
        return {"error": str(e)}


async def http_post(url: str, body: str = "{}", headers: str = "{}") -> dict:
    try:
        parsed_headers = json.loads(headers) if isinstance(headers, str) else headers
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.post(url, content=body, headers=parsed_headers)
            return {
                "status_code": response.status_code,
                "url": str(response.url),
                "headers": dict(response.headers),
                "body": response.text[:10000],
                "truncated": len(response.text) > 10000,
            }
    except Exception as e:
        return {"error": str(e)}


async def check_url(url: str) -> dict:
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.head(url)
            return {"url": url, "reachable": True, "status_code": response.status_code}
    except Exception as e:
        return {"url": url, "reachable": False, "error": str(e)}


TOOL_DEFINITIONS = [
    {
        "name": "http_get",
        "func": http_get,
        "description": "Send an HTTP GET request to a URL",
        "parameters": {
            "type": "object",
            "properties": {
                "url": {"type": "string", "description": "The URL to fetch"},
                "headers": {"type": "string", "description": "JSON string of HTTP headers"},
            },
            "required": ["url"],
        },
    },
    {
        "name": "http_post",
        "func": http_post,
        "description": "Send an HTTP POST request to a URL",
        "parameters": {
            "type": "object",
            "properties": {
                "url": {"type": "string", "description": "The URL to send to"},
                "body": {"type": "string", "description": "Request body"},
                "headers": {"type": "string", "description": "JSON string of HTTP headers"},
            },
            "required": ["url"],
        },
    },
    {
        "name": "check_url",
        "func": check_url,
        "description": "Check if a URL is reachable",
        "parameters": {
            "type": "object",
            "properties": {
                "url": {"type": "string", "description": "The URL to check"},
            },
            "required": ["url"],
        },
    },
]
