import streamlit as st
from datetime import date
from concurrent.futures import ThreadPoolExecutor, as_completed
from dotenv import load_dotenv
from pathlib import Path

from prompts import FOOD_AGENT_PROMPTS, ACTIVITY_AGENT_PROMPTS, EVENTS_AGENT_PROMPT
from agents import get_client, run_agent, build_food_prompt, build_activity_prompt, build_events_prompt
from utils import maps_url, is_this_weekend

load_dotenv(dotenv_path=Path(__file__).parent / ".env")

st.set_page_config(page_title="SG Day Planner", layout="centered")

# ── Constants ──────────────────────────────────────────────────────────────────
FOOD_CATS    = ["Malay", "Chinese", "Western", "Japanese", "Korean", "Indian", "Desserts"]
ACT_CATS     = ["Indoor", "Outdoor"]
AREA_OPTIONS = ["Anywhere", "Central", "East", "West", "North", "North-East"]
TIME_COLOURS = {"Morning": "#fff3cd", "Afternoon": "#d1ecf1", "Evening": "#e2d9f3",
                "Breakfast": "#fff3cd", "Lunch": "#d1ecf1", "Dinner": "#e2d9f3"}
TIME_TEXT    = {"Morning": "#856404", "Afternoon": "#0c5460", "Evening": "#4a3776",
                "Breakfast": "#856404", "Lunch": "#0c5460", "Dinner": "#4a3776"}

client = get_client()

# ── Rendering ──────────────────────────────────────────────────────────────────
def time_tag(label):
    bg = TIME_COLOURS.get(label, "#f0f2f6")
    fg = TIME_TEXT.get(label, "#555")
    return f'<span style="background:{bg};color:{fg};border-radius:20px;padding:2px 9px;font-size:0.73rem;font-weight:600;margin-right:4px">{label}</span>'

def tag_pill(label):
    return f'<span style="background:#f0f2f6;color:#555;border-radius:20px;padding:2px 9px;font-size:0.73rem;margin-right:4px">{label}</span>'

def render_card(item, show_date=False):
    with st.container(border=True):
        time_labels  = [t for t in item.get("tags", []) if t in TIME_COLOURS]
        other_labels = [t for t in item.get("tags", []) if t not in TIME_COLOURS]

        header = "".join(time_tag(t) for t in time_labels)
        if show_date and item.get("date_label"):
            header += f'<span style="background:#d4edda;color:#155724;border-radius:20px;padding:2px 9px;font-size:0.73rem;font-weight:600;margin-right:4px">{item["date_label"]}</span>'
        if header:
            st.markdown(header, unsafe_allow_html=True)

        left, right = st.columns([5, 1])
        with left:
            st.markdown(f"**{item.get('title', '')}**")
            st.caption(item.get("detail", ""))
            if item.get("highlight"):
                st.markdown(
                    f'<div style="background:#fff8e7;border-left:3px solid #ffd166;'
                    f'padding:4px 10px;border-radius:0 8px 8px 0;font-size:0.8rem;'
                    f'color:#555;margin:4px 0">{item["highlight"]}</div>',
                    unsafe_allow_html=True
                )
            pills = ""
            if item.get("area"):
                pills += f'<span style="background:#f0f2f6;color:#555;border-radius:20px;padding:2px 9px;font-size:0.73rem;margin-right:4px">{item["area"]}</span>'
            pills += "".join(tag_pill(t) for t in other_labels)
            if pills:
                st.markdown(pills, unsafe_allow_html=True)
            if item.get("address"):
                st.caption(item["address"])
        with right:
            st.metric("Cost", item.get("cost", "—"))
            if item.get("maps_query"):
                st.link_button("Maps", maps_url(item["maps_query"]), use_container_width=True)

# ── CSS ────────────────────────────────────────────────────────────────────────
st.markdown("""
<style>
    .main > div { padding-top: 1.5rem; }
    a { color: #e63946 !important; text-decoration: none; }
    a:hover { text-decoration: underline; }
    div[data-testid="stMetricValue"] { font-size: 0.95rem !important; }
    div[data-testid="stVerticalBlock"] > div { gap: 0.25rem; }
</style>
""", unsafe_allow_html=True)

# ── Session state ──────────────────────────────────────────────────────────────
for key, val in [("results", {}), ("food_cat", None), ("act_cat", None),
                 ("last_search_params", None)]:
    if key not in st.session_state:
        st.session_state[key] = val

# ── Header ─────────────────────────────────────────────────────────────────────
st.markdown("## SG Day Planner")
st.caption("Pick what you're in the mood for — get live recommendations.")
if not client:
    st.warning("No API key found. Add OPENAI_API_KEY to your .env file.")
st.divider()

# ── Food chips ─────────────────────────────────────────────────────────────────
st.markdown("### What are you craving?")
st.caption("Pick one — or skip if you're not looking for food.")

food_cols = st.columns(len(FOOD_CATS))
for i, cat in enumerate(FOOD_CATS):
    with food_cols[i]:
        selected = st.session_state.food_cat == cat
        if st.button(cat, key=f"food_{cat}", use_container_width=True,
                     type="primary" if selected else "secondary"):
            st.session_state.food_cat = None if selected else cat
            st.session_state.results = {}
            st.rerun()

st.markdown("<div style='margin:1rem 0 0.25rem'></div>", unsafe_allow_html=True)

# ── Activity chips ─────────────────────────────────────────────────────────────
st.markdown("### What kind of activity?")
st.caption("Pick one — or skip if you just want food.")

act_cols = st.columns(len(ACT_CATS))
for i, cat in enumerate(ACT_CATS):
    with act_cols[i]:
        selected = st.session_state.act_cat == cat
        if st.button(cat, key=f"act_{cat}", use_container_width=True,
                     type="primary" if selected else "secondary"):
            st.session_state.act_cat = None if selected else cat
            st.session_state.results = {}
            st.rerun()

st.markdown("<div style='margin-bottom:0.5rem'></div>", unsafe_allow_html=True)
st.divider()

# ── Filters ────────────────────────────────────────────────────────────────────
col1, col2 = st.columns(2)
with col1:
    plan_date = st.date_input("Date", value=date.today())
    area      = st.multiselect("Area", AREA_OPTIONS, default=["Anywhere"])
with col2:
    budget = st.slider("Budget per person", 10, 300, 50, 5, format="$%d")

st.divider()

# ── Search helper ──────────────────────────────────────────────────────────────
def run_search(agents):
    """Run all agents in parallel and return (results, errors)."""
    collected_results = {}
    collected_errors  = {}
    with ThreadPoolExecutor(max_workers=len(agents)) as executor:
        futures = {
            executor.submit(run_agent, client, k, sp, up): k
            for k, (sp, up) in agents.items()
        }
        for future in as_completed(futures):
            k, data, err = future.result()
            collected_results[k] = data
            if err:
                collected_errors[k] = err
    return collected_results, collected_errors

def build_agents(food_cat, act_cat, plan_date, budget, area):
    """Build the agents dict from current selections."""
    agents = {}
    if food_cat:
        agents["food"] = (
            FOOD_AGENT_PROMPTS[food_cat],
            build_food_prompt(food_cat, plan_date, budget, area)
        )
    if act_cat:
        agents["activities"] = (
            ACTIVITY_AGENT_PROMPTS[act_cat],
            build_activity_prompt(act_cat, plan_date, budget, area)
        )
    agents["events"] = (
        EVENTS_AGENT_PROMPT,
        build_events_prompt(plan_date)
    )
    return agents

# ── Search button ──────────────────────────────────────────────────────────────
if st.button("Find places", type="primary", use_container_width=True):
    if not st.session_state.food_cat and not st.session_state.act_cat:
        st.warning("Pick at least a food type or activity first.")
    else:
        agents = build_agents(st.session_state.food_cat, st.session_state.act_cat,
                              plan_date, budget, area)
        with st.spinner("Searching..."):
            results, errors = run_search(agents)

        if errors:
            for k, e in errors.items():
                st.warning(f"{k}: {e}")

        st.session_state.results = results
        st.session_state.last_search_params = (plan_date, budget, area)

# ── Results ────────────────────────────────────────────────────────────────────
expected_keys = {"events"}
if st.session_state.food_cat:
    expected_keys.add("food")
if st.session_state.act_cat:
    expected_keys.add("activities")

results_ready = bool(st.session_state.results) and expected_keys.issubset(st.session_state.results.keys())

if results_ready:
    r = st.session_state.results

    # Check if any section came back empty and offer a retry
    empty_sections = [k for k in expected_keys if not r.get(k)]
    if empty_sections:
        st.warning(f"Couldn't find results for: {', '.join(empty_sections)}. Try searching again?")
        if st.button("🔄 Retry empty sections", type="secondary"):
            plan_date_r, budget_r, area_r = st.session_state.last_search_params
            retry_agents = {}
            if "food" in empty_sections and st.session_state.food_cat:
                retry_agents["food"] = (
                    FOOD_AGENT_PROMPTS[st.session_state.food_cat],
                    build_food_prompt(st.session_state.food_cat, plan_date_r, budget_r, area_r)
                )
            if "activities" in empty_sections and st.session_state.act_cat:
                retry_agents["activities"] = (
                    ACTIVITY_AGENT_PROMPTS[st.session_state.act_cat],
                    build_activity_prompt(st.session_state.act_cat, plan_date_r, budget_r, area_r)
                )
            if "events" in empty_sections:
                retry_agents["events"] = (
                    EVENTS_AGENT_PROMPT,
                    build_events_prompt(plan_date_r)
                )
            with st.spinner("Retrying..."):
                retry_results, retry_errors = run_search(retry_agents)
            for k, v in retry_results.items():
                if v:  # only overwrite if we got something back
                    st.session_state.results[k] = v
            st.rerun()

    st.divider()
    st.caption("Live results via web search")

    food = r.get("food", [])
    if food:
        st.markdown("### Food")
        for item in food:
            render_card(item)
        st.markdown("<div style='margin-bottom:1.5rem'></div>", unsafe_allow_html=True)

    acts = r.get("activities", [])
    if acts:
        st.markdown(f"### {st.session_state.act_cat} activities")
        for item in acts:
            render_card(item)
        st.markdown("<div style='margin-bottom:1.5rem'></div>", unsafe_allow_html=True)

    events = r.get("events", [])
    if events:
        st.markdown("### What's on")
        for item in events:
            render_card(item, show_date=True)