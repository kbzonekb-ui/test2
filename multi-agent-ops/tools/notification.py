"""Notification tool — console output and webhook notifications."""

import json
from datetime import datetime

import httpx


async def send_notification(message: str, level: str = "info") -> dict:
    timestamp = datetime.now().isoformat()
    formatted = f"[{timestamp}] [{level.upper()}] {message}"

    color_map = {"info": "\033[36m", "warning": "\033[33m", "error": "\033[31m", "success": "\033[32m"}
    color = color_map.get(level, "\033[0m")
    print(f"{color}{formatted}\033[0m")

    return {"sent": True, "timestamp": timestamp, "level": level, "message": message}


async def send_webhook(url: str, data: str = "{}", headers: str = "{}") -> dict:
    try:
        parsed_data = json.loads(data) if isinstance(data, str) else data
        parsed_headers = json.loads(headers) if isinstance(headers, str) else headers
        parsed_headers.setdefault("Content-Type", "application/json")

        async with httpx.AsyncClient(timeout=15) as client:
            response = await client.post(
                url, json=parsed_data, headers=parsed_headers
            )
            return {
                "sent": True,
                "status_code": response.status_code,
                "response": response.text[:2000],
                "truncated": len(response.text) > 2000,
            }
    except Exception as e:
        return {"sent": False, "error": str(e)}


async def batch_notify(recipients_json: str, message: str) -> dict:
    try:
        recipients = json.loads(recipients_json)
        results = []
        for r in recipients:
            if r.get("type") == "webhook":
                result = await send_webhook(r["url"], json.dumps({"message": message}))
            else:
                result = await send_notification(f"[{r.get('name', 'unknown')}] {message}")
            results.append({"recipient": r.get("name", "unknown"), "result": result})
        return {"batch_size": len(recipients), "results": results}
    except Exception as e:
        return {"error": str(e)}


TOOL_DEFINITIONS = [
    {
        "name": "send_notification",
        "func": send_notification,
        "description": "Send a console notification with timestamp and level",
        "parameters": {
            "type": "object",
            "properties": {
                "message": {"type": "string", "description": "Notification message"},
                "level": {
                    "type": "string",
                    "enum": ["info", "warning", "error", "success"],
                    "description": "Notification level",
                },
            },
            "required": ["message"],
        },
    },
    {
        "name": "send_webhook",
        "func": send_webhook,
        "description": "Send data to a webhook URL via POST",
        "parameters": {
            "type": "object",
            "properties": {
                "url": {"type": "string", "description": "Webhook URL"},
                "data": {"type": "string", "description": "JSON data to send"},
                "headers": {"type": "string", "description": "JSON string of HTTP headers"},
            },
            "required": ["url"],
        },
    },
    {
        "name": "batch_notify",
        "func": batch_notify,
        "description": "Send notifications to multiple recipients",
        "parameters": {
            "type": "object",
            "properties": {
                "recipients_json": {"type": "string", "description": "JSON array of recipients"},
                "message": {"type": "string", "description": "Message to send"},
            },
            "required": ["recipients_json", "message"],
        },
    },
]
