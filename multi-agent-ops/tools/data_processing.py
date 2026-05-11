"""Data processing tool — CSV, JSON analysis and transformation."""

import csv
import io
import json


async def analyze_csv(path: str, delimiter: str = ",") -> dict:
    try:
        with open(path, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f, delimiter=delimiter)
            rows = list(reader)
            if not rows:
                return {"error": "CSV file is empty", "path": path}

        columns = list(rows[0].keys())
        numeric_cols = []
        for col in columns:
            try:
                float(rows[0][col])
                numeric_cols.append(col)
            except (ValueError, TypeError):
                pass

        stats = {}
        for col in numeric_cols:
            values = []
            for r in rows:
                try:
                    values.append(float(r[col]))
                except (ValueError, TypeError):
                    pass
            if values:
                stats[col] = {
                    "count": len(values),
                    "min": min(values),
                    "max": max(values),
                    "sum": sum(values),
                    "avg": sum(values) / len(values),
                }

        return {
            "path": path,
            "row_count": len(rows),
            "columns": columns,
            "numeric_columns": numeric_cols,
            "stats": stats,
            "preview": rows[:5],
        }
    except FileNotFoundError:
        return {"error": f"File not found: {path}"}
    except Exception as e:
        return {"error": str(e)}


async def analyze_json(path: str) -> dict:
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)

        if isinstance(data, list):
            return {
                "type": "array",
                "count": len(data),
                "preview": data[:5],
                "path": path,
            }
        elif isinstance(data, dict):
            return {
                "type": "object",
                "keys": list(data.keys()),
                "key_count": len(data),
                "path": path,
            }
        else:
            return {"type": type(data).__name__, "value": str(data)[:500], "path": path}
    except FileNotFoundError:
        return {"error": f"File not found: {path}"}
    except json.JSONDecodeError as e:
        return {"error": f"Invalid JSON: {str(e)}"}
    except Exception as e:
        return {"error": str(e)}


async def aggregate_data(data_json: str, group_by: str = "") -> dict:
    try:
        data = json.loads(data_json)
        if not data:
            return {"error": "Empty data"}
        if group_by and group_by in data[0]:
            groups = {}
            for item in data:
                key = str(item[group_by])
                groups.setdefault(key, []).append(item)
            return {
                "grouped_by": group_by,
                "group_count": len(groups),
                "groups": {k: len(v) for k, v in groups.items()},
            }
        return {"count": len(data), "keys": list(data[0].keys()) if data else []}
    except Exception as e:
        return {"error": str(e)}


async def filter_data(data_json: str, field: str, value: str) -> dict:
    try:
        data = json.loads(data_json)
        filtered = [item for item in data if str(item.get(field, "")) == value]
        return {"original_count": len(data), "filtered_count": len(filtered), "result": filtered[:20]}
    except Exception as e:
        return {"error": str(e)}


TOOL_DEFINITIONS = [
    {
        "name": "analyze_csv",
        "func": analyze_csv,
        "description": "Analyze a CSV file — returns columns, row count, numeric stats, and preview",
        "parameters": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Path to the CSV file"},
                "delimiter": {"type": "string", "description": "CSV delimiter, default comma"},
            },
            "required": ["path"],
        },
    },
    {
        "name": "analyze_json",
        "func": analyze_json,
        "description": "Analyze a JSON file — returns structure information and preview",
        "parameters": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Path to the JSON file"},
            },
            "required": ["path"],
        },
    },
    {
        "name": "aggregate_data",
        "func": aggregate_data,
        "description": "Aggregate a JSON array by a field",
        "parameters": {
            "type": "object",
            "properties": {
                "data_json": {"type": "string", "description": "JSON array string"},
                "group_by": {"type": "string", "description": "Field to group by"},
            },
            "required": ["data_json", "group_by"],
        },
    },
    {
        "name": "filter_data",
        "func": filter_data,
        "description": "Filter a JSON array by field value",
        "parameters": {
            "type": "object",
            "properties": {
                "data_json": {"type": "string", "description": "JSON array string"},
                "field": {"type": "string", "description": "Field to filter on"},
                "value": {"type": "string", "description": "Value to match"},
            },
            "required": ["data_json", "field", "value"],
        },
    },
]
