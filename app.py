from pathlib import Path

import pandas as pd
import streamlit as st

from accessibility import calculate_profile_scores, priority_level
from ai_engine import get_ai_engine
from config import (
    APP_NAME, APP_SUBTITLE, ASSETS_DIR, DB_PATH, LOCALITY_NAME, MAP_CENTER_LAT,
    MAP_CENTER_LON, OBSTACLE_CATEGORIES, PROFILES, STATUS_OPTIONS, UPLOAD_DIR,
)
from dashboard import render_dashboard
from database import (
    count_reports, get_report, get_reports, initialize_database,
    insert_report, update_report_status,
)
from map_view import render_accessibility_map, render_route_map
from sample_data import seed_demo_data
from utils import safe_text, save_uploaded_image, validate_coordinates
from route_planner import (
    RouteServiceError,
    find_profile_route_obstacles,
    format_duration,
    geocode_place,
    get_walking_route,
)
from config import ROUTE_OBSTACLE_CORRIDOR_M, ROUTE_PROFILE_IMPACT_MIN

st.set_page_config(page_title="SafeRoute | Accessibility Intelligence", page_icon="🌿", layout="wide", initial_sidebar_state="expanded")


def load_css():
    css_path = ASSETS_DIR / "style.css"
    if css_path.exists():
        st.markdown(f"<style>{css_path.read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)


def page_header(kicker, title, description):
    st.markdown(f"<div class='page-kicker'>{kicker}</div><h1>{title}</h1><div class='page-intro'>{description}</div>", unsafe_allow_html=True)


@st.cache_resource(show_spinner=False)
def get_engine():
    return get_ai_engine()


def profile_assessments(reports):
    return [(report, calculate_profile_scores(report, reports)) for report in reports]


def render_report_page():
    page_header("CONTRIBUTE TO A MORE ACCESSIBLE NEIGHBOURHOOD", "Report an obstacle", "Share a pedestrian barrier so the community can better understand accessibility conditions.")
    st.markdown("<div class='small-note'>Fields marked with * are required. Photographs are stored locally as supporting evidence; the current version does not automatically analyse images.</div>", unsafe_allow_html=True)

    with st.form("new_obstacle_report", clear_on_submit=True):
        description = st.text_area("Describe the obstacle *", placeholder="Example: Construction material is blocking the pedestrian footpath near the market entrance.", height=110, max_chars=1500)
        col1, col2 = st.columns(2)
        with col1:
            category_choice = st.selectbox("Obstacle category", ["Let AI suggest"] + OBSTACLE_CATEGORIES)
            severity = st.select_slider("Severity *", options=[1, 2, 3, 4, 5], value=3, help="1 = Minor inconvenience · 5 = Severe obstruction")
            location_label = st.text_input("Location / nearby landmark *", placeholder="Example: Near the community park entrance")
        with col2:
            latitude = st.number_input("Latitude *", value=float(MAP_CENTER_LAT), format="%.6f", help="Enter the obstacle's latitude.")
            longitude = st.number_input("Longitude *", value=float(MAP_CENTER_LON), format="%.6f", help="Enter the obstacle's longitude.")
            uploaded_file = st.file_uploader("Supporting photograph (optional)", type=["jpg", "jpeg", "png", "webp"])
        submitted = st.form_submit_button("Analyse and submit report", type="primary", use_container_width=True)

    if submitted:
        description = safe_text(description)
        location_label = safe_text(location_label, 250)
        valid, coordinate_result = validate_coordinates(latitude, longitude)
        if not description or len(description) < 8:
            st.error("Please enter a description of at least 8 characters.")
            return
        if not location_label:
            st.error("Please enter a nearby landmark or location label.")
            return
        if not valid:
            st.error(coordinate_result)
            return
        latitude, longitude = coordinate_result
        try:
            with st.spinner("Analysing the report and checking for similar reports..."):
                engine = get_engine()
                suggestion = engine.suggest_category(description)
                category = suggestion["category"] if category_choice == "Let AI suggest" else category_choice
                image_path = save_uploaded_image(uploaded_file, UPLOAD_DIR) if uploaded_file else None
                current_reports = get_reports(include_resolved=False)
                duplicate = engine.find_duplicate(description, latitude, longitude, current_reports)
                new_id = insert_report({
                    "description": description,
                    "category": category,
                    "suggested_category": suggestion["category"],
                    "similarity_score": suggestion["score"],
                    "severity": int(severity),
                    "latitude": latitude,
                    "longitude": longitude,
                    "location_label": location_label,
                    "image_path": image_path,
                    "status": "Unverified",
                    "duplicate_candidate_id": duplicate["report_id"] if duplicate else None,
                    "duplicate_similarity": duplicate["similarity"] if duplicate else None,
                    "is_demo": 0,
                })
            st.success(f"Report SR-{new_id:04d} submitted successfully.")
            st.markdown(f"**Selected category:** {category}  ·  **AI suggestion:** {suggestion['category']}  ·  **Text model:** {suggestion['backend']}")
            if suggestion["uncertain"]:
                st.warning("The category suggestion has low similarity. Please have the category reviewed by an administrator.")
            if duplicate:
                st.warning(f"Possible duplicate of report SR-{duplicate['report_id']:04d} ({duplicate['distance_m']:.0f} m away; similarity {duplicate['similarity']:.2f}). The reports were not merged.")
            assessment = calculate_profile_scores(get_report(new_id), get_reports())
            st.info(f"Initial overall priority: **{assessment['priority']} ({assessment['overall_score']}/100)**. Scores are indicative accessibility-impact estimates.")
        except Exception as exc:
            st.error(f"The report could not be saved: {exc}")


def render_journey_planner(reports):
    st.markdown("<div class='journey-intro-card'><div class='page-kicker'>WALKING ROUTE INTELLIGENCE</div><h2>Plan your journey</h2><div class='page-intro'>Enter two public places or landmarks. SafeRoute will draw a pedestrian route and highlight reported obstacles near it for your selected profile.</div><div class='journey-chip-row'><span>40 m obstacle corridor</span><span>Pedestrian routing</span><span>Profile-aware warnings</span></div></div>", unsafe_allow_html=True)
    st.markdown("<div class='small-note'>Place names are looked up through OpenStreetMap Nominatim and route coordinates are sent to the FOSSGIS walking-route service. These public services may log requests. Use public landmarks rather than sensitive private addresses. No route search is performed until you submit this form.</div>", unsafe_allow_html=True)

    with st.form("journey_planner_form"):
        start_col, end_col = st.columns(2)
        with start_col:
            start_query = st.text_input("Starting point / landmark", placeholder="e.g. Bhopal Junction")
        with end_col:
            end_query = st.text_input("Destination / landmark", placeholder="e.g. Upper Lake, Bhopal")
        route_profile = st.selectbox("Show obstacles relevant to", list(PROFILES.keys()), index=1)
        find_places = st.form_submit_button("Find locations", type="primary", use_container_width=True)

    if find_places:
        st.session_state.pop("journey_result", None)
        st.session_state.pop("journey_candidates", None)
        try:
            with st.spinner("Looking up the two locations..."):
                start_candidates = geocode_place(start_query)
                end_candidates = geocode_place(end_query)
            if not start_candidates:
                st.error("Starting point not found. Try a more specific public place or landmark.")
                st.session_state.pop("journey_candidates", None)
            elif not end_candidates:
                st.error("Destination not found. Try a more specific public place or landmark.")
                st.session_state.pop("journey_candidates", None)
            else:
                st.session_state["journey_candidates"] = {
                    "start_query": start_query,
                    "end_query": end_query,
                    "start": start_candidates,
                    "end": end_candidates,
                    "profile": route_profile,
                }
        except RouteServiceError as exc:
            st.error(str(exc))

    candidates = st.session_state.get("journey_candidates")
    if candidates:
        st.markdown("#### Confirm the matched locations")
        st.caption("Choose the correct result if a place name has multiple matches.")
        candidate_col1, candidate_col2 = st.columns(2)
        with candidate_col1:
            start_index = st.selectbox(
                "Starting point match", list(range(len(candidates["start"]))),
                format_func=lambda index: candidates["start"][index]["label"],
                key="journey_start_candidate",
            )
        with candidate_col2:
            end_index = st.selectbox(
                "Destination match", list(range(len(candidates["end"]))),
                format_func=lambda index: candidates["end"][index]["label"],
                key="journey_end_candidate",
            )
        start_place = candidates["start"][start_index]
        end_place = candidates["end"][end_index]
        st.caption(f"Pedestrian profile: **{candidates['profile']}** · Obstacle corridor: **{ROUTE_OBSTACLE_CORRIDOR_M} metres**")

        if st.button("Calculate walking route", type="primary", use_container_width=True, key="calculate_walking_route"):
            try:
                with st.spinner("Calculating pedestrian route and checking nearby reports..."):
                    route = get_walking_route(start_place, end_place)
                    obstacles = find_profile_route_obstacles(
                        route["coordinates"], reports, candidates["profile"],
                    )
                st.session_state["journey_result"] = {
                    "route": route,
                    "start": start_place,
                    "end": end_place,
                    "profile": candidates["profile"],
                    "obstacles": obstacles,
                }
            except (RouteServiceError, ValueError) as exc:
                st.error(str(exc))

    result = st.session_state.get("journey_result")
    if result:
        route = result["route"]
        obstacles = result["obstacles"]
        st.markdown("#### Journey overview")
        metric_cols = st.columns(3)
        metric_cols[0].metric("Walking distance", f"{route['distance_m'] / 1000:.2f} km")
        metric_cols[1].metric("Estimated walking time", format_duration(route["duration_s"]))
        metric_cols[2].metric("Relevant reported obstacles", len(obstacles))
        st.markdown(f"**From:** {result['start']['label']}\n\n**To:** {result['end']['label']}")
        st.caption(f"Showing unresolved reports with impact level {ROUTE_PROFILE_IMPACT_MIN} or higher for {result['profile']} that lie within {ROUTE_OBSTACLE_CORRIDOR_M} m of the calculated pedestrian route.")
        render_route_map(route, result["start"], result["end"], obstacles)
        if obstacles:
            st.markdown("#### Reported obstacles along or near this route")
            obstacle_rows = [{
                "Report": f"SR-{item['id']:04d}",
                "Obstacle": item["category"],
                "Location": item["location_label"],
                "Distance from route (m)": item["route_distance_m"],
                "Profile impact (1–5)": item["profile_impact"],
                "Priority": item["priority"],
                "Status": item["status"],
            } for item in obstacles]
            st.dataframe(pd.DataFrame(obstacle_rows), use_container_width=True, hide_index=True)
        else:
            st.success(f"No matching reported obstacles were found within {ROUTE_OBSTACLE_CORRIDOR_M} metres for this profile.")
        st.warning("This is an ordinary pedestrian route with community-reported obstacle warnings. It is not a certified accessible route. Missing reports do not mean the route is obstacle-free, and SafeRoute does not reroute around reported barriers.")
        st.caption("Geocoding: © OpenStreetMap contributors · Routing: FOSSGIS OSRM foot profile. Route requests are sent to the routing provider and may be logged.")


def render_map_page():
    page_header("GEOGRAPHICAL ACCESSIBILITY OVERVIEW", "Accessibility map", "Explore reported pedestrian barriers or plan a journey and review profile-specific obstacles along it.")
    reports = get_reports()
    render_journey_planner(reports)
    st.divider()
    st.markdown("### Neighbourhood obstacle map")
    if not reports:
        st.info("No obstacle reports are available yet. You can still calculate a walking route; submit reports to see obstruction warnings.")
        return
    col1, col2 = st.columns([1, 1])
    with col1:
        profile = st.selectbox("Assess impact for", ["Overall priority"] + list(PROFILES.keys()))
    with col2:
        categories = st.multiselect("Filter obstacle categories", OBSTACLE_CATEGORIES, default=[])
    count = render_accessibility_map(reports, profile_label=profile, selected_categories=categories)
    st.caption(f"Displaying {count} report marker(s). Markers represent reported obstacles, not verified safe or unsafe routes. Sample records are labelled DEMO DATA.")
    with st.expander("How to interpret this map"):
        st.markdown("- Green: Low priority · Yellow: Medium · Orange: High · Red: Very High.\n- Profile-specific scores are calculated from a transparent prototype impact matrix.\n- Missing reports do not mean a location is accessible.\n- Online map tiles require an internet connection.")


def render_manage_page():
    page_header("REVIEW AND MAINTAIN REPORTS", "Manage reports", "Review submitted barriers and keep their current status up to date.")
    reports = get_reports()
    if not reports:
        st.info("There are no reports to manage yet.")
        return
    profile_names = list(PROFILES.keys())
    rows = []
    for report in reports:
        result = calculate_profile_scores(report, reports)
        rows.append({
            "Report": f"SR-{report['id']:04d}",
            "ID": report["id"],
            "Category": report["category"],
            "Description": report["description"],
            "Severity": report["severity"],
            "Priority": result["priority"],
            "Score": result["overall_score"],
            "Location": report["location_label"],
            "Status": report["status"],
            "Submitted": report["created_at"].replace("T", " ")[:19],
            "Record": "Demo" if report.get("is_demo") else "Submitted",
        })
    df = pd.DataFrame(rows)
    filters = st.columns(3)
    with filters[0]:
        category_filter = st.selectbox("Category", ["All"] + OBSTACLE_CATEGORIES)
    with filters[1]:
        status_filter = st.selectbox("Status", ["All"] + STATUS_OPTIONS)
    with filters[2]:
        priority_filter = st.selectbox("Priority", ["All", "Low", "Medium", "High", "Very High"])
    filtered = df.copy()
    if category_filter != "All":
        filtered = filtered[filtered["Category"] == category_filter]
    if status_filter != "All":
        filtered = filtered[filtered["Status"] == status_filter]
    if priority_filter != "All":
        filtered = filtered[filtered["Priority"] == priority_filter]
    sort_by = st.selectbox("Sort reports", ["Newest first", "Oldest first", "Highest priority", "Lowest priority"])
    if sort_by == "Newest first":
        filtered = filtered.sort_values("Submitted", ascending=False)
    elif sort_by == "Oldest first":
        filtered = filtered.sort_values("Submitted", ascending=True)
    elif sort_by == "Highest priority":
        filtered = filtered.sort_values("Score", ascending=False)
    else:
        filtered = filtered.sort_values("Score", ascending=True)
    st.dataframe(filtered.drop(columns=["ID", "Description"]), use_container_width=True, hide_index=True)
    st.caption(f"Showing {len(filtered)} of {len(df)} reports.")

    st.markdown("### Update a report")
    report_options = {f"SR-{r['id']:04d} · {r['category']} · {r['location_label']}": r["id"] for r in reports}
    selected_label = st.selectbox("Select report", list(report_options.keys()))
    selected_id = report_options[selected_label]
    selected_report = get_report(selected_id)
    if selected_report:
        assessment = calculate_profile_scores(selected_report, reports)
        left, right = st.columns([1.5, 1])
        with left:
            st.markdown(f"**Description:** {selected_report['description']}")
            st.markdown(f"**Location:** {selected_report['location_label']}")
            st.markdown(f"**Priority:** {assessment['priority']} · {assessment['overall_score']}/100")
            if selected_report.get("duplicate_candidate_id"):
                st.warning(f"Possible duplicate of SR-{selected_report['duplicate_candidate_id']:04d}; verify before taking action.")
            if selected_report.get("is_demo"):
                st.caption("This is simulated demonstration data.")
        with right:
            if selected_report.get("image_path"):
                image_path = Path(__file__).resolve().parent / selected_report["image_path"]
                if image_path.exists():
                    st.image(str(image_path), caption="Submitted supporting photograph", use_container_width=True)
        with st.form("update_status_form"):
            new_status = st.selectbox("Report status", STATUS_OPTIONS, index=STATUS_OPTIONS.index(selected_report["status"]))
            update_clicked = st.form_submit_button("Save status", type="primary")
        if update_clicked:
            update_report_status(selected_id, new_status)
            st.success(f"Report SR-{selected_id:04d} updated to {new_status}.")
            st.rerun()


def main():
    initialize_database()
    if count_reports() == 0:
        seed_demo_data()
    load_css()

    pages = [
        ("Overview", "▦", "nav_overview"),
        ("Report an obstacle", "+", "nav_report"),
        ("Accessibility map", "⌖", "nav_map"),
        ("Manage reports", "≡", "nav_manage"),
    ]
    if "active_page" not in st.session_state:
        st.session_state.active_page = "Overview"

    with st.sidebar:
        st.markdown(
            "<div class='brand'>"
            "<div class='brand-name'>Safe<span>Route</span></div>"
            "<div class='brand-sub'>ACCESSIBILITY INTELLIGENCE</div>"
            "</div>",
            unsafe_allow_html=True,
        )
        st.markdown("<div class='sidebar-section-label'>WORKSPACE</div>", unsafe_allow_html=True)
        for label, icon, key in pages:
            is_active = st.session_state.active_page == label
            button_label = f"{icon}     {label}"
            if st.button(
                button_label,
                key=key,
                type="primary" if is_active else "secondary",
                use_container_width=True,
            ):
                st.session_state.active_page = label
                st.rerun()

        st.markdown(
            f"<div class='sidebar-locality'>"
            f"<div class='sidebar-section-label'>DEMONSTRATION AREA</div>"
            f"<div class='locality-name'>⌖ &nbsp;{LOCALITY_NAME}</div>"
            f"<div class='locality-meta'><span class='status-dot'></span> Prototype <span class='meta-separator'>·</span> Local data storage</div>"
            f"</div>",
            unsafe_allow_html=True,
        )
        st.markdown(
            "<div class='sidebar-footnote'><span class='footnote-mark'>i</span>"
            "Reports provide community-sourced accessibility information. They do not certify that a route is safe or accessible.</div>",
            unsafe_allow_html=True,
        )

    page = st.session_state.active_page

    if count_reports() and any(r.get("is_demo") for r in get_reports()):
        st.info("This workspace includes clearly labelled simulated DEMO DATA for presentation. Replace it with verified observations when available.")

    if page == "Overview":
        page_header("SAFER WALKING ENVIRONMENTS START WITH BETTER INFORMATION", "Overview", "A neighbourhood-level view of reported pedestrian accessibility barriers.")
        render_dashboard(get_reports())
    elif page == "Report an obstacle":
        render_report_page()
    elif page == "Accessibility map":
        render_map_page()
    else:
        render_manage_page()

    st.markdown("<div style='margin-top:38px;border-top:1px solid #e5eaf0;padding-top:14px;color:#94a3b8;font-size:11px;text-align:center'>SafeRoute · AI-Based Pedestrian Accessibility and Obstacle Intelligence · Local prototype</div>", unsafe_allow_html=True)


if __name__ == "__main__":
    main()
