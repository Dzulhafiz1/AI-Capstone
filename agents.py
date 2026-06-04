# ── Agent runner ───────────────────────────────────────────────────────────────
# Handles building prompts and calling the OpenAI API for each agent.

from openai import OpenAI
import os
from utils import parse_array


def get_client():
    """Initialise and return the OpenAI client using the API key from environment."""
    key = os.getenv("OPENAI_API_KEY")
    return OpenAI(api_key=key) if key else None


MODEL = "gpt-4o-mini"


def run_agent(client, key, system_prompt, user_prompt):
    """Call one OpenAI agent with web search and return (key, results, error)."""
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


def build_food_prompt(category, plan_date, budget, area):
    """Build the user-facing prompt for the food agent."""
    area_str = ", ".join(area) if area and "Anywhere" not in area else "Anywhere in Singapore"
    area_rule = (
        f"LOCATION HARD RULE: EVERY suggestion must be physically located in {area_str}. "
        f"Do NOT suggest anything outside {area_str}. If you cannot find 6 spots in {area_str}, return fewer — do not pad with spots from other areas."
        if area and "Anywhere" not in area
        else "Location: Anywhere in Singapore."
    )
    return f"""Find {category} food spots in Singapore for {plan_date.strftime("%A, %d %B %Y")}.

{area_rule}

- MAXIMUM cost per person: ${budget}. Do not suggest anything above ${budget}. No exceptions.
- Search for trending, newly opened, or spots with deals on this date.
Return a JSON array only."""


def build_activity_prompt(activity_type, plan_date, budget, area):
    """Build the user-facing prompt for the activity agent."""
    if activity_type == "Indoor":
        type_rule = "INDOOR ONLY — every suggestion must be inside a building. No parks, no gardens, no beaches."
    else:
        type_rule = "OUTDOOR ONLY — every suggestion must be outside under the sky. No malls, no cinemas, no indoor venues."
    area_str = ", ".join(area) if area and "Anywhere" not in area else "Anywhere in Singapore"
    area_rule = (
        f"LOCATION HARD RULE: EVERY suggestion must be physically located in {area_str}. "
        f"Do NOT suggest anything outside {area_str}. If you cannot find 6 spots in {area_str}, return fewer — do not pad with spots from other areas."
        if area and "Anywhere" not in area
        else "Location: Anywhere in Singapore."
    )
    return f"""Find {activity_type} activities in Singapore for {plan_date.strftime("%A, %d %B %Y")}.

{type_rule}
{area_rule}

- MAXIMUM cost per person: ${budget}. Do not suggest anything above ${budget}. No exceptions.
- Search for current promotions or deals valid on this date.
Return a JSON array only."""


def build_events_prompt(plan_date):
    """Build the user-facing prompt for the events agent."""
    return f"Search for events happening in Singapore on {plan_date.strftime('%A, %d %B %Y')}. Return a JSON array only. If nothing found return []."