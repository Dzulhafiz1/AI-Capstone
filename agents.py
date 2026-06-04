# ── Agent runner ───────────────────────────────────────────────────────────────
from openai import OpenAI
import os
from utils import parse_array

def get_client():
    key = os.getenv("OPENAI_API_KEY")
    return OpenAI(api_key=key) if key else None

MODEL = "gpt-4o-mini"
MAX_RETRIES = 2

def _run_once(client, key, system_prompt, user_prompt):
    """Single attempt to call the OpenAI agent."""
    try:
        response = client.responses.create(
            model=MODEL,
            tools=[{"type": "web_search_preview"}],
            instructions=system_prompt,
            input=user_prompt,
            temperature=0.3,
        )
        return key, parse_array(response.output_text or ""), None
    except Exception as e:
        return key, [], str(e)

def run_agent(client, key, system_prompt, user_prompt):
    """Call one agent with auto-retry if results come back empty."""
    last_err = None
    for attempt in range(MAX_RETRIES + 1):
        k, data, err = _run_once(client, key, system_prompt, user_prompt)
        if data:  # got results — return immediately
            return k, data, None
        last_err = err
    # All attempts exhausted — return empty with a clear error message
    return key, [], last_err or "No results found after retries"

def build_food_prompt(category, plan_date, budget, area):
    area_str = ", ".join(area) if area and "Anywhere" not in area else "Anywhere in Singapore"
    area_rule = (
        f"LOCATION HARD RULE: EVERY suggestion must be physically located in {area_str}. "
        f"Do NOT suggest anything outside {area_str}. Return as many as you can find in {area_str}, minimum 3."
        if area and "Anywhere" not in area
        else "Location: Anywhere in Singapore."
    )
    return f"""Find {category} food spots in Singapore for {plan_date.strftime("%A, %d %B %Y")}.

{area_rule}

- MAXIMUM cost per person: ${budget}. Do not suggest anything above ${budget}. No exceptions.
- Search for trending, newly opened, or spots with deals on this date.
- Return between 4 and 6 results. Do NOT return an empty array — if you are unsure about some details, include the place anyway with what you know.
Return a JSON array only."""

def build_activity_prompt(activity_type, plan_date, budget, area):
    if activity_type == "Indoor":
        type_rule = "INDOOR ONLY — every suggestion must be inside a building. No parks, no gardens, no beaches."
    else:
        type_rule = "OUTDOOR ONLY — every suggestion must be outside under the sky. No malls, no cinemas, no indoor venues."
    area_str = ", ".join(area) if area and "Anywhere" not in area else "Anywhere in Singapore"
    area_rule = (
        f"LOCATION HARD RULE: EVERY suggestion must be physically located in {area_str}. "
        f"Do NOT suggest anything outside {area_str}. Return as many as you can find in {area_str}, minimum 3."
        if area and "Anywhere" not in area
        else "Location: Anywhere in Singapore."
    )
    return f"""Find {activity_type} activities in Singapore for {plan_date.strftime("%A, %d %B %Y")}.

{type_rule}
{area_rule}

- MAXIMUM cost per person: ${budget}. Do not suggest anything above ${budget}. No exceptions.
- Search for current promotions or deals valid on this date.
- Return between 4 and 6 results. Do NOT return an empty array — if you are unsure about some details, include the place anyway with what you know.
Return a JSON array only."""

def build_events_prompt(plan_date):
    return f"""Search for events happening in Singapore on or around {plan_date.strftime('%A, %d %B %Y')}.

Search using multiple queries like:
- "Singapore events {plan_date.strftime('%B %Y')}"
- "Singapore things to do this weekend"
- "Singapore festivals exhibitions markets {plan_date.strftime('%B %Y')}"

Include any event that covers this date — multi-day festivals, recurring weekly markets, ongoing exhibitions, concerts, food fairs, pop-ups.
Return between 4 and 6 results. Do NOT return an empty array — always find something happening in Singapore.
Return a JSON array only."""