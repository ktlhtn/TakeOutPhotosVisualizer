#!/usr/bin/env python3

import sqlite3
import pandas as pd
import streamlit as st
import plotly.express as px


DB_PATH = "photos.db"

st.set_page_config(
    page_title="Photo Timeline",
    layout="wide",
)

st.title("📸 Photo Timeline Viewer")


@st.cache_resource
def get_connection():
    return sqlite3.connect(
        DB_PATH,
        check_same_thread=False,
    )


conn = get_connection()

# =====================================================
# SIDEBAR
# =====================================================

st.sidebar.header("Filters")

years = pd.read_sql(
    """
    SELECT DISTINCT year
    FROM photos
    ORDER BY year DESC
    """,
    conn,
)["year"].tolist()

selected_year = st.sidebar.selectbox(
    "Year",
    ["All"] + years,
)

# =====================================================
# TOTAL STATS
# =====================================================

stats = pd.read_sql(
    """
    SELECT
        COUNT(*) AS photos,
        MIN(timestamp) AS first_photo,
        MAX(timestamp) AS last_photo
    FROM photos
    """,
    conn,
)

col1, col2, col3 = st.columns(3)

col1.metric(
    "Total Photos",
    f"{stats.iloc[0]['photos']:,}",
)

col2.metric(
    "First Photo",
    stats.iloc[0]["first_photo"][:10],
)

col3.metric(
    "Last Photo",
    stats.iloc[0]["last_photo"][:10],
)

st.divider()

# =====================================================
# TIMELINE CHART
# =====================================================

if selected_year == "All":

    timeline_query = """
    SELECT
        substr(timestamp, 1, 7) AS month,
        COUNT(*) AS count
    FROM photos
    GROUP BY month
    ORDER BY month
    """

else:

    timeline_query = f"""
    SELECT
        substr(timestamp, 1, 7) AS month,
        COUNT(*) AS count
    FROM photos
    WHERE year = {selected_year}
    GROUP BY month
    ORDER BY month
    """

timeline_df = pd.read_sql(
    timeline_query,
    conn,
)

fig = px.bar(
    timeline_df,
    x="month",
    y="count",
    title="Photos per Month",
)

st.plotly_chart(
    fig,
    use_container_width=True,
)

# =====================================================
# MONTH SELECTOR
# =====================================================

months = timeline_df["month"].tolist()

if len(months) == 0:
    st.stop()

selected_month = st.selectbox(
    "Browse Month",
    months[::-1],
)

# =====================================================
# LOAD PHOTOS
# =====================================================

photos_df = pd.read_sql(
    """
    SELECT
        path,
        timestamp
    FROM photos
    WHERE substr(timestamp,1,7)=?
    ORDER BY timestamp
    """,
    conn,
    params=[selected_month],
)

st.subheader(
    f"{len(photos_df):,} photos in {selected_month}"
)

st.write("---")

columns = st.columns(5)

for idx, row in photos_df.iterrows():

    col = columns[idx % 5]

    with col:

        try:

            st.image(
                row["path"],
                use_container_width=True,
            )

            st.caption(
                row["timestamp"][:19]
            )

        except Exception:
            pass