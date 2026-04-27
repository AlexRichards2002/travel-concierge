# =========================================================
# STEP 1 — Add this import at the top of app.py
# (alongside your other imports from feedback_api / model)
# =========================================================

from itinerary_route import generate_day_by_day_route


# =========================================================
# STEP 2 — Add this to the session state init block
# (around line 218, near the other "if not in session_state" checks)
# =========================================================

if "day_by_day_route" not in st.session_state:
    st.session_state.day_by_day_route = None
if "route_loading" not in st.session_state:
    st.session_state.route_loading = False
if "route_error" not in st.session_state:
    st.session_state.route_error = None


# =========================================================
# STEP 3 — Add this helper function alongside your other helpers
# (e.g. after build_buzzwords(), around line 624)
# =========================================================

def render_day_by_day_route() -> None:
    """Renders the AI-generated day-by-day route in the summary page."""
    itinerary = st.session_state.itinerary or {}
    accommodation = list(itinerary.get("accommodation", {}).values())
    restaurants = list(itinerary.get("restaurants", {}).values())
    activities = list(itinerary.get("activities", {}).values())

    if not (accommodation or restaurants or activities):
        st.info("Add some hotels, restaurants, or activities to generate your route.")
        return

    # --- Generate button ---
    if st.session_state.day_by_day_route is None and not st.session_state.route_loading:
        if st.button("✨ Generate optimized day-by-day route", type="primary"):
            st.session_state.route_loading = True
            st.session_state.route_error = None
            st.rerun()

    # --- Loading state: actually call the API ---
    if st.session_state.route_loading and st.session_state.day_by_day_route is None:
        destination = destination_for_feedback()
        trip_brief = st.session_state.trip_brief or {}
        start = trip_brief.get("fixed_start_date")
        end = trip_brief.get("fixed_end_date")
        start_str = start.strftime("%Y-%m-%d") if start else "Day 1"
        end_str = end.strftime("%Y-%m-%d") if end else f"Day {get_trip_days()}"
        preferences = {**st.session_state.core_answers, **st.session_state.adaptive_answers}

        with st.spinner("Planning your optimized route..."):
            try:
                route = generate_day_by_day_route(
                    destination=destination,
                    trip_days=get_trip_days(),
                    start_date=start_str,
                    end_date=end_str,
                    accommodation=accommodation,
                    restaurants=restaurants,
                    activities=activities,
                    preferences=preferences,
                )
                st.session_state.day_by_day_route = route
                st.session_state.route_error = None
            except Exception as e:
                st.session_state.route_error = str(e)
            finally:
                st.session_state.route_loading = False
        st.rerun()

    # --- Error state ---
    if st.session_state.route_error:
        st.error(f"Could not generate route: {st.session_state.route_error}")
        if st.button("Try again"):
            st.session_state.route_error = None
            st.session_state.day_by_day_route = None
            st.rerun()
        return

    # --- Render the route ---
    route = st.session_state.day_by_day_route
    if not route:
        return

    st.markdown(f"*{route.get('summary', '')}*")

    # Slot type → emoji
    TYPE_ICONS = {
        "activity": "🏛️",
        "restaurant": "🍽️",
        "breakfast": "☕",
        "lunch": "🥗",
        "dinner": "🍷",
        "transport": "🚌",
        "hotel": "🏨",
        "accommodation": "🏨",
        "free": "🌟",
        "tip": "💡",
    }

    for day in route.get("days", []):
        day_label = day.get("label", f"Day {day.get('day_number', '?')}")
        with st.expander(f"📅 {day_label}", expanded=True):
            slots = day.get("slots", [])
            for i, slot in enumerate(slots):
                slot_type = slot.get("type", "activity").lower()
                icon = TYPE_ICONS.get(slot_type, "📍")
                time_str = slot.get("time", "")
                name = slot.get("name", "")
                desc = slot.get("description", "")
                transport = slot.get("transport_to_next", "")

                # Main slot row
                col1, col2 = st.columns([1, 4])
                with col1:
                    st.markdown(
                        f"<div style='text-align:center; padding-top:4px;'>"
                        f"<span style='font-size:1.4rem;'>{icon}</span><br/>"
                        f"<span style='font-size:0.75rem; color:#6B7280;'>{time_str}</span>"
                        f"</div>",
                        unsafe_allow_html=True,
                    )
                with col2:
                    st.markdown(f"**{name}**")
                    if desc:
                        st.caption(desc)

                # Transport connector to next slot
                if transport and i < len(slots) - 1:
                    st.markdown(
                        f"<div style='margin-left:60px; margin-top:2px; margin-bottom:6px; "
                        f"color:#6B7280; font-size:0.85rem;'>→ {transport}</div>",
                        unsafe_allow_html=True,
                    )
                st.markdown("---")

    # Tips section
    tips = route.get("tips", [])
    if tips:
        st.markdown("### 💡 Local Tips")
        for tip in tips:
            st.markdown(f"- {tip}")

    # Regenerate button
    if st.button("🔄 Regenerate route"):
        st.session_state.day_by_day_route = None
        st.session_state.route_error = None
        st.rerun()


# =========================================================
# STEP 4 — In the summary section (around line 1582),
# add the route section RIGHT AFTER render_buzzword_tags(keywords)
# and BEFORE the st.markdown("### Accommodation") block.
#
# Replace this block:
#
#   render_buzzword_tags(keywords)
#
#   c1, c2, c3 = st.columns(3)
#   ...
#
# With:
#
#   render_buzzword_tags(keywords)
#
#   st.markdown("### 🗺️ Day-by-Day Itinerary")
#   render_day_by_day_route()
#   st.markdown("---")
#
#   c1, c2, c3 = st.columns(3)
#   ...
#
# =========================================================


# =========================================================
# STEP 5 — Also add route to the PDF (optional but nice).
# Inside generate_itinerary_pdf_bytes(), after the summary_table
# and before the Accommodation section, insert:
# =========================================================

def pdf_route_section(story, route, body_style, section_style, item_title_style):
    """Call this inside generate_itinerary_pdf_bytes() to add route to PDF."""
    from reportlab.platypus import Paragraph, Spacer
    from reportlab.lib.units import inch
    from xml.sax.saxutils import escape

    if not route:
        return

    story.append(Paragraph("Day-by-Day Itinerary", section_style))
    summary = route.get("summary", "")
    if summary:
        story.append(Paragraph(escape(summary), body_style))
        story.append(Spacer(1, 6))

    for day in route.get("days", []):
        day_label = day.get("label", f"Day {day.get('day_number', '?')}")
        story.append(Paragraph(escape(day_label), item_title_style))

        for slot in day.get("slots", []):
            time_str = slot.get("time", "")
            name = slot.get("name", "")
            desc = slot.get("description", "")
            transport = slot.get("transport_to_next", "")

            line = f"<b>{escape(time_str)}</b>  {escape(name)}"
            story.append(Paragraph(line, body_style))
            if desc:
                story.append(Paragraph(escape(desc), body_style))
            if transport:
                story.append(Paragraph(f"→ {escape(transport)}", body_style))

        story.append(Spacer(1, 8))

    tips = route.get("tips", [])
    if tips:
        story.append(Paragraph("Local Tips", item_title_style))
        for tip in tips:
            story.append(Paragraph(f"• {escape(tip)}", body_style))
        story.append(Spacer(1, 8))
