# astrostack_app.py
import requests
import streamlit as st
import pandas as pd
import plotly.express as px
from datetime import date, timedelta

import os
API_KEY = os.getenv("NASA_API_KEY", "DEMO_KEY")

NEOWS_FEED = "https://api.nasa.gov/neo/rest/v1/feed"
# --------------------------------

st.set_page_config(page_title="AstroStack — Asteroid Tracker", layout="wide")
st.title("AstroStack — Asteroid Tracker (Using Stacks)")

# simple stack implementation
class Stack:
    def __init__(self):
        self._data = []
    def push(self, item):
        self._data.append(item)
    def pop(self):
        return self._data.pop() if self._data else None
    def peek(self):
        return self._data[-1] if self._data else None
    def to_list(self):
        return list(self._data)

if "tracked_stack" not in st.session_state:
    st.session_state.tracked_stack = Stack()

# date inputs
today = date.today()
start = st.sidebar.date_input("Start date", value=today - timedelta(days=3))
end = st.sidebar.date_input("End date", value=today + timedelta(days=3))

# fetch data from NeoWs
if st.sidebar.button("Fetch Asteroids"):
    params = {"start_date": start.isoformat(), "end_date": end.isoformat(), "api_key": API_KEY}
    r = requests.get(NEOWS_FEED, params=params, timeout=15)
    if r.status_code == 200:
        data = r.json()
        # flatten into a table
        rows = []
        for ddate, ast_list in data["near_earth_objects"].items():
            for a in ast_list:
                ca = a.get("close_approach_data", [])
                # pick first approach that matches date if possible
                approach = ca[0] if ca else {}
                rows.append({
                    "id": a.get("id"),
                    "name": a.get("name"),
                    "date": ddate,
                    "estimated_diameter_min_m": a["estimated_diameter"]["meters"]["estimated_diameter_min"],
                    "estimated_diameter_max_m": a["estimated_diameter"]["meters"]["estimated_diameter_max"],
                    "is_potentially_hazardous": a.get("is_potentially_hazardous_asteroid"),
                    "miss_distance_km": float(approach.get("miss_distance", {}).get("kilometers", 0)) if approach else None,
                    "relative_velocity_km_s": float(approach.get("relative_velocity", {}).get("kilometers_per_second", 0)) if approach else None,
                    "orbiting_body": approach.get("orbiting_body") if approach else None
                })
        df = pd.DataFrame(rows).sort_values("miss_distance_km")
        st.session_state.latest_df = df
    else:
        st.error(f"Failed to fetch NASA NeoWs: {r.status_code} - {r.text}")

# show table and allow tracking
if "latest_df" in st.session_state:
    df = st.session_state.latest_df
    st.subheader("Asteroids (fetched)")
    st.dataframe(df[["id","name","date","miss_distance_km","estimated_diameter_min_m","estimated_diameter_max_m","is_potentially_hazardous"]])

    st.subheader("Track an asteroid")
    sel = st.selectbox("Choose asteroid by id", options=list(df["id"]))
    if st.button("Track selected"):
        row = df[df["id"]==sel].iloc[0].to_dict()
        st.session_state.tracked_stack.push(row)
        st.success(f"Pushed {row['name']} onto tracked stack")

    # show stack
    st.subheader("Tracked stack (top is latest)")
    tracked = st.session_state.tracked_stack.to_list()
    st.write(pd.DataFrame(tracked))

    # undo (pop)
    if st.button("Undo (pop stack)"):
        popped = st.session_state.tracked_stack.pop()
        if popped:
            st.info(f"Popped {popped['name']}")
        else:
            st.warning("Stack already empty")

    # visualization: if stack non-empty, visualize top item; else let user choose one
    target = st.session_state.tracked_stack.peek() or df.iloc[0].to_dict()
    st.subheader(f"Visualization — Current target: {target['name']}")
    # plot miss distance vs date for all asteroids
    fig = px.scatter(df, x="date", y="miss_distance_km", hover_data=["name","id"], title="Miss distance (km) vs date")
    st.plotly_chart(fig, use_container_width=True)
else:
    st.info("Click 'Fetch Asteroids' in the sidebar to load asteroid data (uses NASA NeoWs).")
