import folium
from html import escape
try:
    from streamlit_folium import st_folium
except ImportError:
    st_folium = None

from accessibility import calculate_profile_scores, priority_level
from config import MAP_CENTER_LAT, MAP_CENTER_LON, MAP_ZOOM, PROFILES

PRIORITY_COLORS = {"Low": "#16A67A", "Medium": "#E7B83E", "High": "#FF805F", "Very High": "#D94B70"}


def _render_map_or_fallback(map_object, height, key, rows, warning):
    if st_folium is None:
        raise RuntimeError("streamlit-folium is not installed")
    st_folium(map_object, height=height, use_container_width=True, returned_objects=[], key=key)


def render_accessibility_map(reports, profile_label="Overall priority", selected_categories=None, height=610):
    selected_categories = selected_categories or []
    visible = [r for r in reports if not selected_categories or r["category"] in selected_categories]
    profile_key = PROFILES.get(profile_label) if profile_label != "Overall priority" else None

    if visible:
        center_lat = sum(float(r["latitude"]) for r in visible) / len(visible)
        center_lon = sum(float(r["longitude"]) for r in visible) / len(visible)
    else:
        center_lat, center_lon = MAP_CENTER_LAT, MAP_CENTER_LON

    map_object = folium.Map(location=[center_lat, center_lon], zoom_start=MAP_ZOOM, control_scale=True)
    for report in visible:
        assessment = calculate_profile_scores(report, reports)
        score = assessment["overall_score"] if profile_key is None else assessment["profile_scores"][profile_label]
        level = priority_level(score)
        color = PRIORITY_COLORS[level]
        duplicate_text = "Possible duplicate — review suggested" if report.get("duplicate_candidate_id") else "No duplicate flag"
        category_text = escape(str(report["category"]))
        description_text = escape(str(report["description"]))
        location_text = escape(str(report["location_label"]))
        status_text = escape(str(report["status"]))
        popup_html = f"""
        <div style='font-family:Arial,sans-serif;width:245px'>
          <b>Report SR-{report['id']:04d} · {category_text}</b><br>
          <span style='color:#0f766e;font-weight:700'>{level} priority · {score}/100</span><br>
          <p>{description_text}</p>
          <small><b>Location:</b> {location_text}<br>
          <b>Severity:</b> {report['severity']}/5<br>
          <b>Status:</b> {status_text}<br>
          <b>Record:</b> {'DEMO DATA' if report.get('is_demo') else 'User submitted'}<br>
          {duplicate_text}</small>
        </div>
        """
        folium.CircleMarker(
            location=[report["latitude"], report["longitude"]], radius=9,
            color="#FFFFFF", weight=2.5, fill=True, fill_color=color,
            fill_opacity=0.96, tooltip=f"SR-{report['id']:04d} · {report['category']} · {level}",
            popup=folium.Popup(popup_html, max_width=300),
        ).add_to(map_object)

    _add_priority_legend(map_object)
    try:
        _render_map_or_fallback(map_object, height, "saferoute_map", visible, "map")
    except Exception:
        import streamlit as st
        st.warning("The interactive map could not be rendered. Check that map dependencies are installed; report data remains available below.")
        st.dataframe([{"Report": f"SR-{r['id']:04d}", "Category": r["category"], "Location": r["location_label"], "Latitude": r["latitude"], "Longitude": r["longitude"]} for r in visible], use_container_width=True, hide_index=True)
    return len(visible)


def _add_priority_legend(map_object):
    legend_html = """
    <div style="position:fixed;z-index:9999;bottom:22px;left:22px;background:rgba(255,255,255,.97);padding:12px 15px;border:1px solid #e4e9f1;border-radius:13px;box-shadow:0 6px 22px rgba(20,36,59,.15);font:12px/1.8 Inter,Arial,sans-serif;color:#14243b;min-width:138px">
      <b style="font-size:12px;letter-spacing:.2px">PRIORITY LEVEL</b><br>
      <span style="display:inline-block;width:9px;height:9px;border-radius:50%;background:#16A67A;margin-right:7px"></span>Low<br>
      <span style="display:inline-block;width:9px;height:9px;border-radius:50%;background:#E7B83E;margin-right:7px"></span>Medium<br>
      <span style="display:inline-block;width:9px;height:9px;border-radius:50%;background:#FF805F;margin-right:7px"></span>High<br>
      <span style="display:inline-block;width:9px;height:9px;border-radius:50%;background:#D94B70;margin-right:7px"></span>Very High
    </div>
    """
    map_object.get_root().html.add_child(folium.Element(legend_html))


def render_route_map(route, start_place, end_place, obstacles, height=590):
    """Render the calculated walking route and profile-relevant reported barriers."""
    coordinates = route["coordinates"]
    latlon = [[point[1], point[0]] for point in coordinates]
    midpoint = latlon[len(latlon) // 2]
    map_object = folium.Map(location=midpoint, zoom_start=15, control_scale=True)

    folium.PolyLine(
        latlon, color="#5965E8", weight=7, opacity=0.9,
        tooltip="Calculated pedestrian route",
    ).add_to(map_object)

    folium.Marker(
        [start_place["latitude"], start_place["longitude"]],
        tooltip="Starting point", popup=folium.Popup(f"<b>Start</b><br>{escape(start_place['label'])}"),
        icon=folium.Icon(color="green", icon="play", prefix="fa"),
    ).add_to(map_object)
    folium.Marker(
        [end_place["latitude"], end_place["longitude"]],
        tooltip="Destination", popup=folium.Popup(f"<b>Destination</b><br>{escape(end_place['label'])}"),
        icon=folium.Icon(color="blue", icon="flag-checkered", prefix="fa"),
    ).add_to(map_object)

    for report in obstacles:
        color = PRIORITY_COLORS.get(report["priority"], "#5965E8")
        popup_html = f"""
        <div style='font-family:Arial,sans-serif;width:245px'>
          <b>SR-{report['id']:04d} · {escape(str(report['category']))}</b><br>
          <span style='color:{color};font-weight:700'>{report['priority']} · {report['profile_score']}/100</span>
          <p>{escape(str(report['description']))}</p>
          <small>About {report['route_distance_m']:.0f} m from the route<br>
          Location: {escape(str(report['location_label']))}<br>
          Status: {escape(str(report['status']))}</small>
        </div>
        """
        folium.CircleMarker(
            [report["latitude"], report["longitude"]], radius=9,
            color="#FFFFFF", weight=2, fill=True, fill_color=color,
            fill_opacity=0.98,
            tooltip=f"SR-{report['id']:04d} · {report['category']} · {report['priority']}",
            popup=folium.Popup(popup_html, max_width=300),
        ).add_to(map_object)

    bounds = [[min(p[0] for p in latlon), min(p[1] for p in latlon)], [max(p[0] for p in latlon), max(p[1] for p in latlon)]]
    map_object.fit_bounds(bounds, padding=(28, 28))
    _add_priority_legend(map_object)
    try:
        _render_map_or_fallback(map_object, height, "saferoute_journey_map", obstacles, "route")
    except Exception:
        import streamlit as st
        st.warning("The interactive route map could not be rendered. Route and obstruction details are still available below.")
        st.dataframe([{"Report": f"SR-{r['id']:04d}", "Category": r["category"], "Distance from route (m)": r["route_distance_m"], "Priority": r["priority"]} for r in obstacles], use_container_width=True, hide_index=True)
