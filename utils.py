import json
import urllib.parse
from datetime import date, timedelta


def maps_url(query):
    """Build a Google Maps search URL from a place name."""
    return f"https://www.google.com/maps/search/?api=1&query={urllib.parse.quote(query)}"


def is_this_weekend(d):
    """Return True if the given date is this coming Saturday or Sunday."""
    today = date.today()
    sat = today + timedelta(days=(5 - today.weekday()) % 7)
    return d in (sat, sat + timedelta(days=1))


def parse_array(raw):
    """Extract and parse a JSON array from raw response text, handling fences and extra content."""
    if not raw or not raw.strip():
        return []
    raw = raw.strip()
    if "```" in raw:
        parts = raw.split("```")
        for part in parts:
            part = part.strip()
            if part.startswith("json"):
                part = part[4:].strip()
            if part.startswith("["):
                raw = part
                break
    start = raw.find("[")
    end   = raw.rfind("]")
    if start == -1 or end == -1 or end <= start:
        return []
    try:
        result = json.loads(raw[start:end+1].strip())
        return result if isinstance(result, list) else []
    except json.JSONDecodeError:
        return []