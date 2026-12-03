import pandas as pd
import plotly.express as px
import streamlit as st

from accessibility import calculate_profile_scores
from config import PROFILES

PALETTE = ["#0F9D92", "#5965E8", "#FF765F", "#9ABD45", "#F0A83C", "#4D9ED8", "#9675E8", "#DE6B9B"]


def _assessment_rows(reports):
    rows = []
    for report in reports:
        result = calculate_profile_scores(report, reports)
        rows.append({**report, **result})
    return rows


def render_dashboard(reports):
    st.markdown("## Neighbourhood overview")
    st.caption("A live summary of reported pedestrian accessibility barriers.")
    if not reports:
        st.info("No reports yet. Submit an obstacle report to populate the dashboard.")
        return

    rows = _assessment_rows(reports)
    total = len(reports)
    unverified = sum(r["status"] == "Unverified" for r in reports)
    high = sum(r["priority"] in ("High", "Very High") for r in rows)
    resolved = sum(r["status"] == "Resolved" for r in reports)

    metrics = [
        ("Total reports", total, "All saved reports"),
        ("Awaiting review", unverified, "Unverified reports"),
        ("High priority", high, "High or very high"),
        ("Resolved", resolved, "Marked as resolved"),
    ]
    cols = st.columns(4)
    for index, (col, (label, value, note)) in enumerate(zip(cols, metrics)):
        with col:
            st.markdown(
                f"<div class='metric-card metric-card-{index}'><div class='metric-label'>{label}</div>"
                f"<div class='metric-value'>{value}</div><div class='metric-note'>{note}</div></div>",
                unsafe_allow_html=True,
            )

    st.markdown("<div class='section-spacer'></div>", unsafe_allow_html=True)
    left, right = st.columns(2)
    with left:
        st.markdown("### Reports by obstacle category")
        category_df = pd.DataFrame(reports).groupby("category", as_index=False).size().rename(columns={"size": "Reports"})
        fig = px.bar(category_df, x="Reports", y="category", orientation="h", text="Reports", color="category", color_discrete_sequence=PALETTE)
        fig.update_layout(showlegend=False, height=340, margin=dict(l=10, r=10, t=10, b=10), plot_bgcolor="white", paper_bgcolor="white", yaxis_title="", xaxis_title="Number of reports")
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
    with right:
        st.markdown("### Priority distribution")
        priority_df = pd.DataFrame(rows).groupby("priority", as_index=False).size().rename(columns={"size": "Reports"})
        order = ["Low", "Medium", "High", "Very High"]
        priority_df["priority"] = pd.Categorical(priority_df["priority"], categories=order, ordered=True)
        priority_df = priority_df.sort_values("priority")
        fig = px.pie(priority_df, names="priority", values="Reports", hole=0.58, color="priority", color_discrete_map={"Low": "#16A67A", "Medium": "#E7B83E", "High": "#FF805F", "Very High": "#D94B70"})
        fig.update_layout(height=340, margin=dict(l=10, r=10, t=10, b=10), paper_bgcolor="white", legend_title_text="Priority")
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})

    st.markdown("### Accessibility impact by pedestrian profile")
    profile_data = []
    for profile in PROFILES:
        scores = [r["profile_scores"][profile] for r in rows]
        profile_data.append({"Profile": profile, "Average impact score": round(sum(scores) / len(scores), 1)})
    profile_df = pd.DataFrame(profile_data)
    fig = px.bar(profile_df, x="Profile", y="Average impact score", text="Average impact score", color="Profile", color_discrete_sequence=PALETTE)
    fig.update_layout(showlegend=False, height=300, yaxis=dict(range=[0, 100]), margin=dict(l=10, r=10, t=10, b=10), plot_bgcolor="white", paper_bgcolor="white")
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})

    st.markdown("### High-priority reports")
    high_rows = sorted([r for r in rows if r["priority"] in ("High", "Very High")], key=lambda r: r["overall_score"], reverse=True)[:6]
    if high_rows:
        high_df = pd.DataFrame([{
            "Report": f"SR-{r['id']:04d}", "Obstacle": r["category"],
            "Location": r["location_label"], "Priority": r["priority"],
            "Score": r["overall_score"], "Status": r["status"],
        } for r in high_rows])
        st.dataframe(high_df, use_container_width=True, hide_index=True)
    else:
        st.success("No high-priority reports currently recorded.")

    recent = sorted(reports, key=lambda r: r["created_at"], reverse=True)[:5]
    st.markdown("### Recent reports")
    recent_df = pd.DataFrame([{
        "Report": f"SR-{r['id']:04d}", "Category": r["category"],
        "Location": r["location_label"], "Status": r["status"],
        "Submitted": r["created_at"].replace("T", " ")[:19],
        "Record type": "Demo" if r.get("is_demo") else "Submitted",
    } for r in recent])
    st.dataframe(recent_df, use_container_width=True, hide_index=True)
