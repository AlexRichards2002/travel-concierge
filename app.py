# =========================================================
# Travel Concierge App
# Core -> Adaptive -> API Feedback -> Adaptive -> Prompt Bar -> Accommodation -> Summary
# =========================================================

import base64
import datetime as dt
import io
import math
from difflib import SequenceMatcher
import random
import re
from urllib.parse import quote_plus
from typing import Any, Dict, List, Optional
from xml.sax.saxutils import escape

import requests
import streamlit as st
import streamlit.components.v1 as components
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Image, KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from model import (
    ADDITIONAL_QUESTIONS,
    FEEDBACK_CARDS,
    choose_next_adaptive_question,
    summarise_results,
    validate_network,
)
from feedback_api import (
    build_accommodation_options,
    build_activity_options,
    build_feedback_cards,
    build_restaurant_options,
    google_text_search,
)
from itinerary_route import generate_day_by_day_route
from travel_memory_store import (
    GoogleSheetsMemoryError,
    delete_profile,
    list_profiles,
    load_profile,
    save_profile,
)


# =========================================================
# Page config
# =========================================================
st.set_page_config(page_title="Travel Concierge", layout="wide")


# =========================================================
# Global theme — modern minimal (Linear/Vercel-style)
# Cool & airy palette · Inter typography
# =========================================================
st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800&display=swap');

    :root {
        --tc-bg: #F8FAFC;
        --tc-surface: #FFFFFF;
        --tc-surface-2: #F1F5F9;
        --tc-ink: #0B1220;
        --tc-ink-2: #1E293B;
        --tc-muted: #64748B;
        --tc-muted-2: #94A3B8;
        --tc-line: #E5EAF1;
        --tc-line-strong: #CBD5E1;
        --tc-accent: #0EA5E9;
        --tc-accent-dark: #0369A1;
        --tc-accent-soft: #E0F2FE;
        --tc-accent-glow: rgba(14, 165, 233, 0.18);
        --tc-sage: #84A98C;
        --tc-radius-sm: 10px;
        --tc-radius-md: 14px;
        --tc-radius-lg: 18px;
        --tc-radius-xl: 24px;
        --tc-shadow-sm: 0 1px 2px rgba(15, 23, 42, 0.04), 0 1px 1px rgba(15, 23, 42, 0.03);
        --tc-shadow-md: 0 4px 12px rgba(15, 23, 42, 0.05), 0 2px 4px rgba(15, 23, 42, 0.03);
        --tc-shadow-lg: 0 18px 40px rgba(15, 23, 42, 0.08), 0 4px 10px rgba(15, 23, 42, 0.04);
    }

    html, body, .stApp, [class*="css"] {
        font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', system-ui, sans-serif !important;
        -webkit-font-smoothing: antialiased;
        -moz-osx-font-smoothing: grayscale;
    }
    .stApp {
        background:
            radial-gradient(1100px 520px at 6% -4%, rgba(186, 230, 253, 0.55) 0%, rgba(186, 230, 253, 0) 60%),
            radial-gradient(900px 480px at 96% 2%, rgba(196, 224, 207, 0.45) 0%, rgba(196, 224, 207, 0) 58%),
            radial-gradient(800px 520px at 50% 105%, rgba(224, 231, 255, 0.45) 0%, rgba(224, 231, 255, 0) 60%),
            linear-gradient(180deg, #FAFCFE 0%, #F4F8FB 55%, #EEF3F8 100%);
        color: var(--tc-ink);
    }
    .block-container {
        max-width: 1180px;
        padding-top: 2.4rem;
        padding-bottom: 3.5rem;
    }

    h1, h2, h3, h4, h5, h6 { color: var(--tc-ink); letter-spacing: -0.025em; }
    h1 { font-weight: 750; letter-spacing: -0.04em; }
    h2 { font-weight: 700; letter-spacing: -0.03em; }
    h3 { font-weight: 650; letter-spacing: -0.025em; }
    p, li, span, label, .stMarkdown { color: var(--tc-ink-2); }
    a { color: var(--tc-accent-dark); text-decoration: none; transition: color 0.15s ease; }
    a:hover { color: var(--tc-accent); text-decoration: underline; text-underline-offset: 3px; }

    div[data-testid="stVerticalBlockBorderWrapper"] {
        border: 1px solid var(--tc-line);
        border-radius: var(--tc-radius-lg);
        background: var(--tc-surface);
        box-shadow: var(--tc-shadow-sm);
        transition: border-color 0.2s ease, box-shadow 0.2s ease;
    }
    div[data-testid="stVerticalBlockBorderWrapper"]:hover {
        border-color: var(--tc-line-strong);
        box-shadow: var(--tc-shadow-md);
    }

    div[data-testid="stMetric"] {
        border: 1px solid var(--tc-line);
        border-radius: var(--tc-radius-md);
        padding: 0.95rem 1.1rem;
        background: var(--tc-surface);
        box-shadow: var(--tc-shadow-sm);
    }
    div[data-testid="stMetric"] [data-testid="stMetricLabel"] {
        color: var(--tc-muted) !important;
        font-size: 0.78rem !important;
        font-weight: 500 !important;
        text-transform: uppercase;
        letter-spacing: 0.06em;
    }
    div[data-testid="stMetric"] [data-testid="stMetricValue"] {
        color: var(--tc-ink) !important;
        font-weight: 700 !important;
        letter-spacing: -0.02em;
    }

    div.stButton > button {
        border-radius: var(--tc-radius-sm);
        border: 1px solid var(--tc-line);
        background: var(--tc-surface);
        color: var(--tc-ink);
        font-family: 'Inter', sans-serif;
        font-weight: 550;
        font-size: 0.92rem;
        padding: 0.5rem 1rem;
        transition: all 0.15s cubic-bezier(0.4, 0, 0.2, 1);
        box-shadow: var(--tc-shadow-sm);
    }
    div.stButton > button:hover {
        border-color: var(--tc-line-strong);
        background: var(--tc-surface-2);
        transform: translateY(-1px);
        box-shadow: var(--tc-shadow-md);
    }
    div.stButton > button:focus-visible {
        outline: none;
        border-color: var(--tc-accent);
        box-shadow: 0 0 0 3px var(--tc-accent-glow);
    }
    div.stButton > button[kind="primary"] {
        background: linear-gradient(180deg, #E0F2FE 0%, #BAE6FD 100%);
        color: #075985;
        border: 1px solid #7DD3FC;
        font-weight: 650;
        letter-spacing: -0.005em;
        box-shadow: 0 1px 2px rgba(14, 165, 233, 0.10), inset 0 1px 0 rgba(255, 255, 255, 0.55);
    }
    div.stButton > button[kind="primary"]:hover {
        background: linear-gradient(180deg, #BAE6FD 0%, #7DD3FC 100%);
        border-color: #38BDF8;
        color: #0C4A6E;
        transform: translateY(-1px);
        box-shadow: 0 6px 14px rgba(14, 165, 233, 0.18), inset 0 1px 0 rgba(255, 255, 255, 0.55);
    }
    div.stButton > button[kind="primary"]:active {
        transform: translateY(0);
        background: linear-gradient(180deg, #BAE6FD 0%, #7DD3FC 100%);
        box-shadow: 0 1px 2px rgba(14, 165, 233, 0.15), inset 0 2px 4px rgba(7, 89, 133, 0.12);
    }

    div[data-baseweb="input"] > div,
    div[data-baseweb="select"] > div,
    div[data-baseweb="textarea"] > div {
        border-radius: var(--tc-radius-sm) !important;
        border-color: var(--tc-line) !important;
        background: var(--tc-surface) !important;
    }
    div[data-baseweb="input"] > div:focus-within,
    div[data-baseweb="select"] > div:focus-within,
    div[data-baseweb="textarea"] > div:focus-within {
        border-color: var(--tc-accent) !important;
        box-shadow: 0 0 0 3px var(--tc-accent-glow) !important;
    }

    div[data-testid="stProgress"] > div > div { background: var(--tc-surface-2); border-radius: 999px; }
    div[data-testid="stProgress"] > div > div > div {
        background: linear-gradient(90deg, var(--tc-accent) 0%, var(--tc-accent-dark) 100%);
        border-radius: 999px;
    }

    div[data-testid="stExpander"] {
        border: 1px solid var(--tc-line);
        border-radius: var(--tc-radius-md);
        background: var(--tc-surface);
        box-shadow: var(--tc-shadow-sm);
    }
    div[data-testid="stAlert"] { border-radius: var(--tc-radius-md); border: 1px solid var(--tc-line); }

    .tc-fixed-photo-frame {
        width: 100%;
        height: 245px; min-height: 245px; max-height: 245px;
        border-radius: var(--tc-radius-md);
        overflow: hidden;
        background: var(--tc-surface-2);
        border: 1px solid var(--tc-line);
        display: flex; align-items: center; justify-content: center;
    }
    .tc-fixed-photo-frame img, .tc-summary-photo-frame img {
        width: 100%; height: 100%; object-fit: cover; display: block;
        transition: transform 0.45s ease;
    }
    .tc-fixed-photo-frame:hover img, .tc-summary-photo-frame:hover img { transform: scale(1.03); }
    .tc-summary-photo-frame {
        width: 100%;
        height: 155px; min-height: 155px; max-height: 155px;
        border-radius: var(--tc-radius-sm);
        overflow: hidden;
        background: var(--tc-surface-2);
        border: 1px solid var(--tc-line);
        display: flex; align-items: center; justify-content: center;
    }
    .tc-photo-placeholder { color: var(--tc-muted-2); font-size: 0.85rem; font-weight: 500; }

    .tc-listing-title {
        font-size: 1.08rem; line-height: 1.4; margin: 0 0 0.5rem 0;
        color: var(--tc-ink); font-weight: 600; letter-spacing: -0.015em;
    }
    .tc-summary-title {
        font-size: 0.98rem; line-height: 1.4; margin: 0 0 0.4rem 0;
        color: var(--tc-ink); font-weight: 600; letter-spacing: -0.01em;
    }
    .tc-fit-reason { color: var(--tc-muted); font-size: 0.78rem; font-weight: 400; }

    .tc-landing-wrap {
        min-height: 72vh;
        display: flex; align-items: center; justify-content: center; text-align: center;
    }
    .tc-landing-card {
        width: min(820px, 100%);
        padding: 3.4rem 2.2rem 3rem 2.2rem;
        border: 1px solid var(--tc-line);
        border-radius: 28px;
        background:
            radial-gradient(circle at 50% 0%, rgba(186, 230, 253, 0.35) 0%, rgba(186, 230, 253, 0) 55%),
            #FFFFFF;
        box-shadow: var(--tc-shadow-lg);
        position: relative;
    }
    .tc-landing-title {
        font-size: clamp(2.6rem, 6.2vw, 4.6rem);
        line-height: 1.02; font-weight: 750; margin-bottom: 1rem;
        color: var(--tc-ink); letter-spacing: -0.045em;
    }
    .tc-landing-subtitle {
        font-size: 1.08rem; line-height: 1.55; color: var(--tc-muted);
        margin: 0 auto 1.6rem auto; max-width: 540px; font-weight: 400;
    }
    .tc-landing-kicker {
        display: inline-flex; align-items: center; gap: 0.4rem;
        padding: 0.32rem 0.78rem;
        border-radius: 999px;
        background: var(--tc-accent-soft);
        color: var(--tc-accent-dark);
        font-size: 0.74rem; font-weight: 600; letter-spacing: 0.05em;
        text-transform: uppercase;
        margin-bottom: 1.1rem;
        border: 1px solid rgba(14, 165, 233, 0.18);
    }

    .tc-hero-city {
        margin: 0.5rem 0 1.5rem 0;
        padding: 1.5rem 1.6rem;
        border-radius: var(--tc-radius-xl);
        border: 1px solid var(--tc-line);
        background:
            radial-gradient(circle at 100% 0%, rgba(186, 230, 253, 0.4) 0%, rgba(186, 230, 253, 0) 50%),
            #FFFFFF;
        box-shadow: var(--tc-shadow-md);
    }
    .tc-hero-city-label {
        color: var(--tc-muted);
        font-size: 0.74rem; font-weight: 600; letter-spacing: 0.08em;
        text-transform: uppercase;
        margin-bottom: 0.45rem;
        display: inline-flex; align-items: center; gap: 0.4rem;
    }
    .tc-hero-city-label::before {
        content: "";
        display: inline-block; width: 6px; height: 6px;
        border-radius: 999px;
        background: var(--tc-accent);
        box-shadow: 0 0 0 4px var(--tc-accent-glow);
    }
    .tc-hero-city-name {
        font-size: clamp(2.2rem, 5.2vw, 4rem);
        line-height: 1; font-weight: 750; letter-spacing: -0.05em;
        color: var(--tc-ink);
    }

    .tc-photo-nav-gap { height: 0.6rem; }
    .tc-destination-row {
        display: flex; align-items: center; gap: 1rem;
        justify-content: space-between;
        margin: 0.15rem 0 0.55rem 0;
    }
    .tc-destination-row strong { font-weight: 600; }

    .tc-light-download button,
    div[data-testid="stDownloadButton"] > button {
        background: var(--tc-accent-soft) !important;
        color: var(--tc-accent-dark) !important;
        border: 1px solid rgba(14, 165, 233, 0.22) !important;
        border-radius: var(--tc-radius-sm) !important;
        font-weight: 600 !important;
        box-shadow: var(--tc-shadow-sm) !important;
        transition: all 0.16s ease !important;
    }
    .tc-light-download button:hover,
    div[data-testid="stDownloadButton"] > button:hover {
        background: #CDEAFB !important;
        border-color: rgba(14, 165, 233, 0.38) !important;
        transform: translateY(-1px);
        box-shadow: 0 6px 16px rgba(14, 165, 233, 0.16) !important;
    }

    .tc-value-line {
        font-size: 0.93rem; line-height: 1.5; margin: 0.18rem 0;
        color: var(--tc-ink-2);
    }
    .tc-value-line strong { font-weight: 600; color: var(--tc-ink); }

    section[data-testid="stSidebar"] {
        background: var(--tc-surface);
        border-right: 1px solid var(--tc-line);
    }

    .tc-tag {
        display: inline-flex; align-items: center;
        padding: 0.25rem 0.65rem;
        border-radius: 999px;
        background: var(--tc-surface-2);
        border: 1px solid var(--tc-line);
        color: var(--tc-ink-2);
        font-size: 0.78rem; font-weight: 500;
        margin: 0.15rem 0.25rem 0.15rem 0;
    }

    hr {
        border: none; height: 1px;
        background: linear-gradient(90deg, transparent 0%, var(--tc-line) 25%, var(--tc-line) 75%, transparent 100%);
        margin: 1.6rem 0;
    }

    ::selection { background: var(--tc-accent-glow); color: var(--tc-ink); }
    header[data-testid="stHeader"] { background: transparent; }

    /* ----- High-contrast Continue button on warning dialog ----- */
    .tc-confirm-continue + div div.stButton > button[kind="secondary"]:last-of-type,
    .tc-confirm-continue ~ div [data-testid="column"]:nth-of-type(2) div.stButton > button {
        /* fallback if structure differs */
    }
    /* The wrapper precedes the columns; in Streamlit the columns become siblings of the wrapper. */
    /* Target the Continue (right column, second button) using its key-derived class is unreliable, */
    /* so we apply a strong style to the second column inside any tc-confirm-continue wrapper. */
    div:has(> .tc-confirm-continue) [data-testid="column"]:nth-child(2) div.stButton > button,
    .tc-confirm-continue [data-testid="column"]:nth-child(2) div.stButton > button {
        background: var(--tc-accent) !important;
        color: #FFFFFF !important;
        border: 1px solid var(--tc-accent-dark) !important;
        font-weight: 650 !important;
        box-shadow: 0 4px 12px rgba(14, 165, 233, 0.25) !important;
    }
    div:has(> .tc-confirm-continue) [data-testid="column"]:nth-child(2) div.stButton > button:hover,
    .tc-confirm-continue [data-testid="column"]:nth-child(2) div.stButton > button:hover {
        background: var(--tc-accent-dark) !important;
        border-color: var(--tc-accent-dark) !important;
        color: #FFFFFF !important;
        box-shadow: 0 8px 20px rgba(3, 105, 161, 0.30) !important;
    }
    /* Fallback: target by Streamlit's auto-generated key class (newer Streamlit exposes data-testid="stButton-{key}") */
    button[data-testid*="confirm_surprise_location_reset_continue"],
    .stButton button:has(p:contains("Continue")) {
        /* purely defensive — modern browsers may not support :has(:contains()) but harmless */
    }

    /* ===== Saved-profile cards ===== */
    .tc-pref-intro {
        margin: 0.4rem 0 1.4rem 0;
    }
    .tc-pref-intro-title {
        font-size: 1.5rem;
        font-weight: 650;
        letter-spacing: -0.025em;
        color: var(--tc-ink);
        margin: 0 0 0.35rem 0;
    }
    .tc-pref-intro-subtitle {
        font-size: 0.97rem;
        line-height: 1.55;
        color: var(--tc-muted);
        margin: 0;
        max-width: 600px;
    }
    .tc-pref-card { padding: 0.4rem 0.4rem 0.6rem 0.4rem; }
    .tc-pref-row-top {
        display: flex;
        align-items: flex-start;
        justify-content: space-between;
        gap: 1rem;
        margin-bottom: 1.05rem;
    }
    .tc-pref-row-top-left { min-width: 0; }
    .tc-pref-eyebrow {
        font-size: 0.7rem;
        font-weight: 600;
        letter-spacing: 0.14em;
        color: var(--tc-accent-dark);
        text-transform: uppercase;
        margin-bottom: 0.55rem;
        display: inline-flex;
        align-items: center;
        gap: 0.5rem;
    }
    .tc-pref-eyebrow::before {
        content: "";
        display: inline-block;
        width: 6px; height: 6px;
        border-radius: 999px;
        background: var(--tc-accent);
        box-shadow: 0 0 0 3px rgba(14, 165, 233, 0.15);
    }
    .tc-pref-title {
        font-size: 1.55rem;
        font-weight: 650;
        line-height: 1.18;
        letter-spacing: -0.028em;
        color: var(--tc-ink);
        margin: 0 0 0.55rem 0;
    }
    .tc-pref-summary {
        font-size: 0.97rem;
        line-height: 1.6;
        color: var(--tc-muted);
        margin: 0;
        max-width: 640px;
    }
    .tc-pref-saved-pill {
        flex: 0 0 auto;
        font-size: 0.72rem;
        font-weight: 500;
        color: var(--tc-muted);
        padding: 0.35rem 0.7rem;
        border-radius: 999px;
        background: var(--tc-surface-2);
        border: 1px solid var(--tc-line);
        white-space: nowrap;
        margin-top: 0.18rem;
    }
    .tc-pref-divider {
        height: 1px;
        background: var(--tc-line);
        margin: 1.1rem 0 1rem 0;
    }
    .tc-pref-details {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
        gap: 0.95rem 1.5rem;
        margin: 0;
    }
    .tc-pref-detail {
        display: flex;
        flex-direction: column;
        gap: 0.2rem;
        min-width: 0;
    }
    .tc-pref-detail-label {
        font-size: 0.68rem;
        font-weight: 600;
        letter-spacing: 0.1em;
        text-transform: uppercase;
        color: var(--tc-muted-2);
    }
    .tc-pref-detail-value {
        font-size: 0.94rem;
        font-weight: 550;
        color: var(--tc-ink);
        line-height: 1.35;
        letter-spacing: -0.005em;
    }
    .tc-pref-empty {
        padding: 2.4rem 1rem;
        text-align: center;
        border: 1px dashed var(--tc-line-strong);
        border-radius: var(--tc-radius-lg);
        background: rgba(255, 255, 255, 0.55);
        color: var(--tc-muted);
        font-size: 0.95rem;
        margin: 0.4rem 0 1.2rem 0;
    }
    .tc-pref-divider-text {
        display: flex;
        align-items: center;
        gap: 0.85rem;
        margin: 1.6rem 0 1.1rem 0;
        color: var(--tc-muted-2);
        font-size: 0.72rem;
        font-weight: 600;
        letter-spacing: 0.18em;
        text-transform: uppercase;
    }
    .tc-pref-divider-text::before,
    .tc-pref-divider-text::after {
        content: "";
        flex: 1;
        height: 1px;
        background: var(--tc-line);
    }

    </style>
    """,
    unsafe_allow_html=True,
)


# =========================================================
# Settings
# =========================================================
PRE_FEEDBACK_ADAPTIVE = 3
POST_FEEDBACK_ADAPTIVE = 3

CATEGORY_RESULT_LIMIT = 20
CATEGORY_INITIAL_VISIBLE = 4
CATEGORY_SHOW_MORE_STEP = 4


# =========================================================
# Destination pools for "Unsure"
# =========================================================
DESTINATION_POOLS = {
    "Culture": ["Barcelona", "Rome", "Paris", "Seville", "Lisbon", "Vienna", "Prague", "Florence", "Istanbul", "Kyoto"],
    "Nature": ["Vancouver", "Banff", "Interlaken", "Queenstown", "Bergen", "Reykjavik", "Innsbruck", "Lake Bled", "Cusco", "Cape Town"],
    "Adventure": ["Costa Rica", "Queenstown", "Marrakech", "Cape Town", "Patagonia", "Bali", "Chiang Mai", "Cusco", "Reykjavik", "Moab"],
    "Relaxation": ["Santorini", "Maldives", "Tulum", "Lake Como", "Amalfi Coast", "Bora Bora", "Maui", "Phuket", "Ibiza", "Dubrovnik"],
    "Sports": ["Melbourne", "Barcelona", "Miami", "Munich", "Aspen", "Chamonix", "Nice", "Sydney", "Doha", "Los Angeles"],
}

BUDGET_FILTERS = {
    "$": ["Lisbon", "Prague", "Chiang Mai", "Marrakech", "Bali", "Cusco", "Tulum"],
    "$$": ["Barcelona", "Seville", "Vienna", "Cape Town", "Reykjavik", "Phuket", "Miami"],
    "$$$": ["Paris", "Rome", "Florence", "Lake Como", "Amalfi Coast", "Munich", "Sydney"],
    "$$$$": ["Maldives", "Bora Bora", "Santorini", "Maui", "Aspen", "Doha"],
}

ACCOMMODATION_FILTERS = {
    "Luxury hotels": ["Paris", "Santorini", "Maldives", "Bora Bora", "Lake Como", "Amalfi Coast"],
    "Boutique hotels": ["Barcelona", "Paris", "Lisbon", "Florence", "Kyoto", "Seville", "Rome"],
    "Resorts": ["Maldives", "Bora Bora", "Phuket", "Maui", "Costa Rica", "Tulum", "Santorini"],
    "Rentals": ["Lisbon", "Barcelona", "Bali", "Cape Town", "Rome", "Prague", "Sydney"],
    "Hostels": ["Barcelona", "Lisbon", "Prague", "Chiang Mai", "Bali", "Marrakech", "Cusco"],
    "No preference": [],
}

NIGHTLIFE_FILTERS = {
    "Cocktail bars and lounges": ["Paris", "Barcelona", "Miami", "Rome", "Lisbon"],
    "Live music and shows": ["Barcelona", "Vienna", "Sydney", "Melbourne", "New Orleans"],
    "Clubs and nightlife": ["Ibiza", "Miami", "Barcelona", "Phuket", "Nice"],
    "Late cafés or relaxed spots": ["Paris", "Lisbon", "Vienna", "Kyoto", "Florence"],
    "None, quiet evenings": ["Lake Como", "Banff", "Bergen", "Interlaken", "Maui"],
}

FOOD_FILTERS = {
    "Fine dining": ["Paris", "Rome", "Florence", "Lake Como", "Kyoto"],
    "Local authentic restaurants": ["Barcelona", "Lisbon", "Rome", "Seville", "Istanbul", "Kyoto"],
    "Street food and casual eats": ["Marrakech", "Bali", "Chiang Mai", "Istanbul", "Cusco"],
    "Cafés and bakeries": ["Paris", "Vienna", "Prague", "Lisbon", "Florence"],
}


# =========================================================
# Core flow
# =========================================================
CORE_FLOW = [
    {
        "key": "destination_mode",
        "type": "choice",
        "text": "Do you already know where you want to travel?",
        "options": [
            {"label": "Yes, I know", "icon": "📍"},
            {"label": "Surprise me", "icon": "🌍"},
        ],
    },
    {"key": "destination_entry", "type": "destination_entry", "text": "Enter your destination"},
    {
        "key": "dates_mode",
        "type": "choice",
        "text": "Are your travel dates fixed?",
        "options": [
            {"label": "Yes, fixed", "icon": "📅"},
            {"label": "No, flexible", "icon": "🧭"},
        ],
    },
    {"key": "dates_fixed", "type": "dates_fixed", "text": "Select your travel dates"},
    {"key": "dates_flexible", "type": "dates_flexible", "text": "How long is your trip?"},
    {
        "key": "budget",
        "type": "choice",
        "text": "What is your budget?",
        "options": [
            {"label": "$", "icon": "💵"},
            {"label": "$$", "icon": "💰"},
            {"label": "$$$", "icon": "💎"},
            {"label": "$$$$", "icon": "👑"},
        ],
    },
    {
        "key": "main_goal",
        "type": "choice",
        "text": "What is the main goal of this trip?",
        "options": [
            {"label": "Relaxation", "icon": "🧘"},
            {"label": "Adventure", "icon": "🏔️"},
            {"label": "Culture", "icon": "🏛️"},
            {"label": "Nature", "icon": "🌿"},
            {"label": "Sports", "icon": "⚽"},
        ],
    },
    {
        "key": "accommodation_type",
        "type": "choice",
        "text": "What type of accommodation do you prefer?",
        "options": [
            {"label": "Luxury hotels", "icon": "🏨"},
            {"label": "Boutique hotels", "icon": "🛎️"},
            {"label": "Resorts", "icon": "🌴"},
            {"label": "Rentals", "icon": "🏠"},
            {"label": "Hostels", "icon": "🎒"},
            {"label": "No preference", "icon": "🤷"},
        ],
    },
]


# Saved preference trip-specific questions reuse the same visual structure
# as the original core survey, but stop before reusable preference questions.
TRIP_DETAIL_FLOW = CORE_FLOW[:5]


def is_surprise_destination(value: Any) -> bool:
    return value in {"Surprise me", "Surprise me", "No, show me options", "Unsure, show me options"}



# =========================================================
# Session state
# =========================================================
if "phase" not in st.session_state:
    st.session_state.phase = "landing"
if "core_index" not in st.session_state:
    st.session_state.core_index = 0
if "adaptive_index" not in st.session_state:
    st.session_state.adaptive_index = 0
if "adaptive_history" not in st.session_state:
    st.session_state.adaptive_history = []
if "core_answers" not in st.session_state:
    st.session_state.core_answers = {}
if "adaptive_answers" not in st.session_state:
    st.session_state.adaptive_answers = {}
if "feedback_events" not in st.session_state:
    st.session_state.feedback_events = []
if "feedback_pointer" not in st.session_state:
    st.session_state.feedback_pointer = 0
if "feedback_cards" not in st.session_state:
    st.session_state.feedback_cards = []
if "feedback_cards_loaded" not in st.session_state:
    st.session_state.feedback_cards_loaded = False
if "feedback_error" not in st.session_state:
    st.session_state.feedback_error = None
if "user_extra_prompt" not in st.session_state:
    st.session_state.user_extra_prompt = ""
if "accommodation_options" not in st.session_state:
    st.session_state.accommodation_options = []
if "accommodation_loaded" not in st.session_state:
    st.session_state.accommodation_loaded = False
if "accommodation_error" not in st.session_state:
    st.session_state.accommodation_error = None
if "selected_accommodation_id" not in st.session_state:
    st.session_state.selected_accommodation_id = None
if "selected_accommodation" not in st.session_state:
    st.session_state.selected_accommodation = None
if "hotel_photo_indices" not in st.session_state:
    st.session_state.hotel_photo_indices = {}
if "hotel_pointer" not in st.session_state:
    st.session_state.hotel_pointer = 0
if "restaurant_options" not in st.session_state:
    st.session_state.restaurant_options = []
if "restaurant_loaded" not in st.session_state:
    st.session_state.restaurant_loaded = False
if "restaurant_error" not in st.session_state:
    st.session_state.restaurant_error = None
if "restaurant_pointer" not in st.session_state:
    st.session_state.restaurant_pointer = 0
if "restaurant_photo_indices" not in st.session_state:
    st.session_state.restaurant_photo_indices = {}
if "activity_options" not in st.session_state:
    st.session_state.activity_options = []
if "activity_loaded" not in st.session_state:
    st.session_state.activity_loaded = False
if "activity_error" not in st.session_state:
    st.session_state.activity_error = None
if "activity_pointer" not in st.session_state:
    st.session_state.activity_pointer = 0
if "activity_photo_indices" not in st.session_state:
    st.session_state.activity_photo_indices = {}
if "visible_hotel_count" not in st.session_state:
    st.session_state.visible_hotel_count = CATEGORY_INITIAL_VISIBLE
if "visible_restaurant_count" not in st.session_state:
    st.session_state.visible_restaurant_count = CATEGORY_INITIAL_VISIBLE
if "visible_activity_count" not in st.session_state:
    st.session_state.visible_activity_count = CATEGORY_INITIAL_VISIBLE
if "itinerary" not in st.session_state:
    st.session_state.itinerary = {"accommodation": {}, "restaurants": {}, "activities": {}}
if "saved_hotel_ids" not in st.session_state:
    st.session_state.saved_hotel_ids = []
if "saved_restaurant_ids" not in st.session_state:
    st.session_state.saved_restaurant_ids = []
if "saved_activity_ids" not in st.session_state:
    st.session_state.saved_activity_ids = []
if "day_by_day_route" not in st.session_state:
    st.session_state.day_by_day_route = None
if "route_loading" not in st.session_state:
    st.session_state.route_loading = False
if "route_error" not in st.session_state:
    st.session_state.route_error = None
if "day_by_day_route_pdf_bytes" not in st.session_state:
    st.session_state.day_by_day_route_pdf_bytes = None
if "saved_choices_pdf_bytes" not in st.session_state:
    st.session_state.saved_choices_pdf_bytes = None
if "saved_choices_pdf_error" not in st.session_state:
    st.session_state.saved_choices_pdf_error = None
if "pending_pdf_download" not in st.session_state:
    st.session_state.pending_pdf_download = None
if "pdf_enrichment_cache" not in st.session_state:
    st.session_state.pdf_enrichment_cache = {}
if "trip_brief" not in st.session_state:
    today = dt.date.today()
    st.session_state.trip_brief = {
        "destination_text": "",
        "fixed_start_date": today,
        "fixed_end_date": today,
        "trip_length_days": 5,
        "suggested_destination": "",
        "destination_candidates": [],
    }

if "memory_first_name" not in st.session_state:
    st.session_state.memory_first_name = ""
if "memory_last_name" not in st.session_state:
    st.session_state.memory_last_name = ""
if "memory_profiles" not in st.session_state:
    st.session_state.memory_profiles = []
if "memory_error" not in st.session_state:
    st.session_state.memory_error = None
if "memory_profile_saved" not in st.session_state:
    st.session_state.memory_profile_saved = False
if "scroll_to_top" not in st.session_state:
    st.session_state.scroll_to_top = False
if "confirm_surprise_location_reset" not in st.session_state:
    st.session_state.confirm_surprise_location_reset = False
if "loaded_profile_id" not in st.session_state:
    st.session_state.loaded_profile_id = None
if "loaded_profile_summary" not in st.session_state:
    st.session_state.loaded_profile_summary = ""
if "trip_detail_index" not in st.session_state:
    st.session_state.trip_detail_index = 0

validate_network()

# Migrate older sessions saved with the previous UI label.
if st.session_state.core_answers.get("destination_mode") == "Surprise me!":
    st.session_state.core_answers["destination_mode"] = "Surprise me"


# =========================================================
# Helpers
# =========================================================
def current_question_evidence() -> Dict[str, Any]:
    return {**st.session_state.core_answers, **st.session_state.adaptive_answers}


def reset_travel_flow_state(clear_answers: bool = True) -> None:
    today = dt.date.today()
    st.session_state.core_index = 0
    st.session_state.trip_detail_index = 0
    st.session_state.adaptive_index = 0
    st.session_state.adaptive_history = []
    if clear_answers:
        st.session_state.core_answers = {}
        st.session_state.adaptive_answers = {}
        st.session_state.feedback_events = []
    st.session_state.feedback_pointer = 0
    st.session_state.feedback_cards = []
    st.session_state.feedback_cards_loaded = False
    st.session_state.feedback_error = None
    st.session_state.user_extra_prompt = ""
    st.session_state.accommodation_options = []
    st.session_state.accommodation_loaded = False
    st.session_state.accommodation_error = None
    st.session_state.selected_accommodation_id = None
    st.session_state.selected_accommodation = None
    st.session_state.hotel_photo_indices = {}
    st.session_state.hotel_pointer = 0
    st.session_state.restaurant_options = []
    st.session_state.restaurant_loaded = False
    st.session_state.restaurant_error = None
    st.session_state.restaurant_pointer = 0
    st.session_state.restaurant_photo_indices = {}
    st.session_state.activity_options = []
    st.session_state.activity_loaded = False
    st.session_state.activity_error = None
    st.session_state.activity_pointer = 0
    st.session_state.activity_photo_indices = {}
    st.session_state.visible_hotel_count = CATEGORY_INITIAL_VISIBLE
    st.session_state.visible_restaurant_count = CATEGORY_INITIAL_VISIBLE
    st.session_state.visible_activity_count = CATEGORY_INITIAL_VISIBLE
    st.session_state.itinerary = {"accommodation": {}, "restaurants": {}, "activities": {}}
    st.session_state.saved_hotel_ids = []
    st.session_state.saved_restaurant_ids = []
    st.session_state.saved_activity_ids = []
    st.session_state.day_by_day_route = None
    st.session_state.route_loading = False
    st.session_state.route_error = None
    st.session_state.day_by_day_route_pdf_bytes = None
    st.session_state.saved_choices_pdf_bytes = None
    st.session_state.saved_choices_pdf_error = None
    st.session_state.pending_pdf_download = None
    st.session_state.pdf_enrichment_cache = {}
    st.session_state.trip_brief = {
        "destination_text": "",
        "fixed_start_date": today,
        "fixed_end_date": today,
        "trip_length_days": 5,
        "suggested_destination": "",
        "destination_candidates": [],
    }
    st.session_state.memory_profile_saved = False
    st.session_state.loaded_profile_id = None
    st.session_state.loaded_profile_summary = ""


def start_new_preference_profile() -> None:
    reset_travel_flow_state(clear_answers=True)
    st.session_state.phase = "core"


def use_saved_preference_profile(profile: Dict[str, Any]) -> None:
    reset_travel_flow_state(clear_answers=True)
    st.session_state.core_answers = dict(profile.get("core_answers") or {})
    st.session_state.adaptive_answers = dict(profile.get("adaptive_answers") or {})
    st.session_state.feedback_events = list(profile.get("feedback_events") or [])

    # Destination and dates are trip-specific, so ask them again even when
    # reusable preferences are loaded from memory.
    for key in ["destination_mode", "destination_confirmed", "dates_mode", "dates_confirmed"]:
        st.session_state.core_answers.pop(key, None)

    st.session_state.loaded_profile_id = profile.get("profile_id")
    st.session_state.loaded_profile_summary = build_profile_summary_from_answers(
        st.session_state.core_answers,
        st.session_state.adaptive_answers,
    )
    st.session_state.memory_profile_saved = True
    st.session_state.trip_detail_index = 0
    st.session_state.phase = "trip_details"


def refresh_memory_profiles() -> None:
    try:
        st.session_state.memory_profiles = list_profiles(st.session_state.memory_first_name, st.session_state.memory_last_name)
        st.session_state.memory_error = None
    except GoogleSheetsMemoryError as e:
        st.session_state.memory_profiles = []
        st.session_state.memory_error = str(e)



def score_destinations(preferences: Dict[str, str]) -> Dict[str, int]:
    goal = preferences.get("main_goal", "Culture")
    budget = preferences.get("budget", "$$")
    accommodation = preferences.get("accommodation_type", "No preference")
    nightlife = preferences.get("nightlife", "")
    food_interest = preferences.get("food_interest", "")
    scores: Dict[str, int] = {}

    for city in DESTINATION_POOLS.get(goal, ["Barcelona"]):
        scores[city] = scores.get(city, 0) + 3
    for city in BUDGET_FILTERS.get(budget, []):
        scores[city] = scores.get(city, 0) + 2
    for city in ACCOMMODATION_FILTERS.get(accommodation, []):
        scores[city] = scores.get(city, 0) + 2
    for city in NIGHTLIFE_FILTERS.get(nightlife, []):
        scores[city] = scores.get(city, 0) + 1
    for city in FOOD_FILTERS.get(food_interest, []):
        scores[city] = scores.get(city, 0) + 1
    if not scores:
        scores["Barcelona"] = 1
    return scores


def compute_destination_candidates(preferences: Dict[str, str], top_n: int = 5) -> List[str]:
    scores = score_destinations(preferences)
    ranked = sorted(scores.items(), key=lambda x: (-x[1], x[0]))
    return [city for city, _ in ranked[:top_n]]


def destination_for_feedback() -> str:
    if st.session_state.trip_brief["destination_text"].strip():
        return st.session_state.trip_brief["destination_text"].strip()

    if st.session_state.trip_brief.get("suggested_destination", "").strip():
        return st.session_state.trip_brief["suggested_destination"].strip()

    preferences = current_question_evidence()
    top_candidates = compute_destination_candidates(preferences, top_n=5)
    st.session_state.trip_brief["destination_candidates"] = top_candidates
    seed_text = (
        f"{preferences.get('main_goal', '')}-"
        f"{preferences.get('budget', '')}-"
        f"{preferences.get('accommodation_type', '')}-"
        f"{preferences.get('nightlife', '')}-"
        f"{preferences.get('food_interest', '')}"
    )
    rng = random.Random(seed_text)
    chosen = rng.choice(top_candidates)
    st.session_state.trip_brief["suggested_destination"] = chosen
    return chosen


def reset_after_core_change() -> None:
    st.session_state.adaptive_index = 0
    st.session_state.adaptive_history = []
    st.session_state.adaptive_answers = {}
    st.session_state.feedback_events = []
    st.session_state.feedback_pointer = 0
    st.session_state.feedback_cards = []
    st.session_state.feedback_cards_loaded = False
    st.session_state.feedback_error = None
    st.session_state.user_extra_prompt = ""
    st.session_state.accommodation_options = []
    st.session_state.accommodation_loaded = False
    st.session_state.accommodation_error = None
    st.session_state.selected_accommodation_id = None
    st.session_state.selected_accommodation = None
    st.session_state.hotel_photo_indices = {}
    st.session_state.hotel_pointer = 0
    st.session_state.restaurant_options = []
    st.session_state.restaurant_loaded = False
    st.session_state.restaurant_error = None
    st.session_state.restaurant_pointer = 0
    st.session_state.restaurant_photo_indices = {}
    st.session_state.activity_options = []
    st.session_state.activity_loaded = False
    st.session_state.activity_error = None
    st.session_state.activity_pointer = 0
    st.session_state.activity_photo_indices = {}
    st.session_state.visible_hotel_count = CATEGORY_INITIAL_VISIBLE
    st.session_state.visible_restaurant_count = CATEGORY_INITIAL_VISIBLE
    st.session_state.visible_activity_count = CATEGORY_INITIAL_VISIBLE
    st.session_state.itinerary = {"accommodation": {}, "restaurants": {}, "activities": {}}
    st.session_state.saved_hotel_ids = []
    st.session_state.saved_restaurant_ids = []
    st.session_state.saved_activity_ids = []
    st.session_state.day_by_day_route = None
    st.session_state.route_error = None
    st.session_state.route_loading = False
    st.session_state.day_by_day_route_pdf_bytes = None
    st.session_state.saved_choices_pdf_bytes = None
    st.session_state.saved_choices_pdf_error = None
    st.session_state.pending_pdf_download = None
    st.session_state.trip_brief["suggested_destination"] = ""
    st.session_state.trip_brief["destination_candidates"] = []
    if st.session_state.phase in {"adaptive_1", "feedback", "adaptive_2", "pre_output", "accommodation", "restaurants", "activities", "summary", "trip_details"}:
        st.session_state.phase = "core"


def invalidate_downloads() -> None:
    st.session_state.day_by_day_route = None
    st.session_state.route_error = None
    st.session_state.route_loading = False
    st.session_state.day_by_day_route_pdf_bytes = None
    st.session_state.saved_choices_pdf_bytes = None
    st.session_state.saved_choices_pdf_error = None
    st.session_state.pending_pdf_download = None


def set_core_answer(key: str, value: str) -> None:
    old = st.session_state.core_answers.get(key)
    st.session_state.core_answers[key] = value
    if old is not None and old != value:
        reset_after_core_change()
    else:
        invalidate_downloads()


def set_adaptive_answer(key: str, value: str) -> None:
    st.session_state.adaptive_answers[key] = value
    invalidate_downloads()


def current_core_step() -> Dict[str, Any]:
    return CORE_FLOW[st.session_state.core_index]


def should_skip_step(step: Dict[str, Any]) -> bool:
    key = step["key"]
    if key == "destination_entry":
        return st.session_state.core_answers.get("destination_mode") != "Yes, I know"
    if key == "dates_fixed":
        return st.session_state.core_answers.get("dates_mode") != "Yes, fixed"
    if key == "dates_flexible":
        return st.session_state.core_answers.get("dates_mode") != "No, flexible"
    return False


def advance_to_next_valid_core_step() -> None:
    while st.session_state.core_index < len(CORE_FLOW) - 1:
        st.session_state.core_index += 1
        if not should_skip_step(CORE_FLOW[st.session_state.core_index]):
            return
    st.session_state.phase = "adaptive_1"
    st.session_state.adaptive_index = 0
    st.session_state.adaptive_history = []


def move_to_previous_valid_core_step() -> None:
    while st.session_state.core_index > 0:
        st.session_state.core_index -= 1
        if not should_skip_step(CORE_FLOW[st.session_state.core_index]):
            return


def ensure_current_adaptive_question(max_questions: int):
    if st.session_state.adaptive_index < len(st.session_state.adaptive_history):
        return st.session_state.adaptive_history[st.session_state.adaptive_index]
    if len(st.session_state.adaptive_history) >= max_questions:
        return None

    next_key, _ = choose_next_adaptive_question(
        question_evidence=current_question_evidence(),
        feedback_events=st.session_state.feedback_events,
        already_asked=set(st.session_state.adaptive_history) | set(st.session_state.adaptive_answers.keys()),
    )
    if next_key is None:
        return None
    st.session_state.adaptive_history.append(next_key)
    return next_key



def request_scroll_to_top() -> None:
    st.session_state.scroll_to_top = True


def run_scroll_to_top_if_needed() -> None:
    if not st.session_state.get("scroll_to_top"):
        return
    components.html(
        """
        <script>
            setTimeout(() => {
                window.parent.scrollTo({top: 0, left: 0, behavior: "smooth"});

                const selectors = [
                    '[data-testid="stAppViewContainer"]',
                    '[data-testid="stMain"]',
                    'section.main',
                    'main'
                ];

                selectors.forEach((selector) => {
                    const el = window.parent.document.querySelector(selector);
                    if (el && typeof el.scrollTo === "function") {
                        el.scrollTo({top: 0, left: 0, behavior: "smooth"});
                    }
                });
            }, 80);
        </script>
        """,
        height=0,
    )
    st.session_state.scroll_to_top = False


def go_next() -> None:
    if st.session_state.phase == "core":
        advance_to_next_valid_core_step()
    elif st.session_state.phase == "adaptive_1":
        if st.session_state.adaptive_index < PRE_FEEDBACK_ADAPTIVE - 1:
            st.session_state.adaptive_index += 1
        else:
            st.session_state.phase = "feedback"
            st.session_state.feedback_pointer = 0
            st.session_state.feedback_cards = []
            st.session_state.feedback_cards_loaded = False
            st.session_state.feedback_error = None
    elif st.session_state.phase == "feedback":
        if st.session_state.feedback_pointer < len(st.session_state.feedback_cards) - 1:
            st.session_state.feedback_pointer += 1
        else:
            st.session_state.phase = "adaptive_2"
            st.session_state.adaptive_index = 0
            st.session_state.adaptive_history = []
    elif st.session_state.phase == "adaptive_2":
        if st.session_state.adaptive_index < POST_FEEDBACK_ADAPTIVE - 1:
            st.session_state.adaptive_index += 1
        else:
            st.session_state.phase = "pre_output"
    elif st.session_state.phase == "pre_output":
        st.session_state.phase = "accommodation"
        st.session_state.accommodation_loaded = False
        st.session_state.accommodation_error = None
        st.session_state.accommodation_options = []
        st.session_state.selected_accommodation_id = None
        st.session_state.selected_accommodation = None
        st.session_state.hotel_photo_indices = {}
        st.session_state.hotel_pointer = 0
        st.session_state.visible_hotel_count = CATEGORY_INITIAL_VISIBLE
    elif st.session_state.phase == "accommodation":
        st.session_state.phase = "restaurants"
        st.session_state.restaurant_loaded = False
        st.session_state.restaurant_error = None
        st.session_state.restaurant_options = []
        st.session_state.restaurant_photo_indices = {}
        st.session_state.restaurant_pointer = 0
        st.session_state.visible_restaurant_count = CATEGORY_INITIAL_VISIBLE
    elif st.session_state.phase == "restaurants":
        st.session_state.phase = "activities"
        st.session_state.activity_loaded = False
        st.session_state.activity_error = None
        st.session_state.activity_options = []
        st.session_state.activity_photo_indices = {}
        st.session_state.activity_pointer = 0
        st.session_state.visible_activity_count = CATEGORY_INITIAL_VISIBLE
    elif st.session_state.phase == "activities":
        st.session_state.phase = "summary"
    request_scroll_to_top()


def go_back() -> None:
    if st.session_state.phase == "core":
        if st.session_state.core_index > 0:
            move_to_previous_valid_core_step()
    elif st.session_state.phase == "adaptive_1":
        if st.session_state.adaptive_index > 0:
            st.session_state.adaptive_index -= 1
        else:
            st.session_state.phase = "core"
            st.session_state.core_index = len(CORE_FLOW) - 1
            while should_skip_step(CORE_FLOW[st.session_state.core_index]) and st.session_state.core_index > 0:
                st.session_state.core_index -= 1
    elif st.session_state.phase == "feedback":
        if st.session_state.feedback_pointer > 0:
            st.session_state.feedback_pointer -= 1
        else:
            st.session_state.phase = "adaptive_1"
            st.session_state.adaptive_index = PRE_FEEDBACK_ADAPTIVE - 1
    elif st.session_state.phase == "adaptive_2":
        if st.session_state.adaptive_index > 0:
            st.session_state.adaptive_index -= 1
        else:
            st.session_state.phase = "feedback"
            st.session_state.feedback_pointer = max(0, len(st.session_state.feedback_cards) - 1)
    elif st.session_state.phase == "trip_details":
        if st.session_state.trip_detail_index > 0:
            move_to_previous_valid_trip_detail_step()
        else:
            st.session_state.phase = "profile_select"
    elif st.session_state.phase == "pre_output":
        if st.session_state.loaded_profile_id:
            st.session_state.phase = "trip_details"
            st.session_state.trip_detail_index = len(TRIP_DETAIL_FLOW) - 1
            while should_skip_trip_detail_step(TRIP_DETAIL_FLOW[st.session_state.trip_detail_index]) and st.session_state.trip_detail_index > 0:
                st.session_state.trip_detail_index -= 1
        else:
            st.session_state.phase = "adaptive_2"
            st.session_state.adaptive_index = POST_FEEDBACK_ADAPTIVE - 1
    elif st.session_state.phase == "accommodation":
        st.session_state.phase = "pre_output"
    elif st.session_state.phase == "restaurants":
        st.session_state.phase = "accommodation"
    elif st.session_state.phase == "activities":
        st.session_state.phase = "restaurants"
    elif st.session_state.phase == "summary":
        st.session_state.phase = "activities"
    request_scroll_to_top()


def answer_core_and_advance(question: Dict[str, Any], option: str) -> None:
    set_core_answer(question["key"], option)
    if question["key"] == "destination_mode" and is_surprise_destination(option):
        st.session_state.trip_brief["destination_text"] = ""
    go_next()
    st.rerun()


def answer_adaptive_and_advance(key: str, option: str) -> None:
    set_adaptive_answer(key, option)
    go_next()
    st.rerun()


def current_trip_detail_step() -> Dict[str, Any]:
    return TRIP_DETAIL_FLOW[st.session_state.trip_detail_index]


def should_skip_trip_detail_step(step: Dict[str, Any]) -> bool:
    key = step["key"]
    if key == "destination_entry":
        return st.session_state.core_answers.get("destination_mode") != "Yes, I know"
    if key == "dates_fixed":
        return st.session_state.core_answers.get("dates_mode") != "Yes, fixed"
    if key == "dates_flexible":
        return st.session_state.core_answers.get("dates_mode") != "No, flexible"
    return False


def advance_to_next_valid_trip_detail_step() -> None:
    while st.session_state.trip_detail_index < len(TRIP_DETAIL_FLOW) - 1:
        st.session_state.trip_detail_index += 1
        if not should_skip_trip_detail_step(TRIP_DETAIL_FLOW[st.session_state.trip_detail_index]):
            return
    st.session_state.phase = "pre_output"


def move_to_previous_valid_trip_detail_step() -> None:
    while st.session_state.trip_detail_index > 0:
        st.session_state.trip_detail_index -= 1
        if not should_skip_trip_detail_step(TRIP_DETAIL_FLOW[st.session_state.trip_detail_index]):
            return


def answer_trip_detail_and_advance(question: Dict[str, Any], option: str) -> None:
    set_core_answer(question["key"], option)
    if question["key"] == "destination_mode" and is_surprise_destination(option):
        st.session_state.trip_brief["destination_text"] = ""
        st.session_state.trip_brief["suggested_destination"] = ""
        st.session_state.trip_brief["destination_candidates"] = []
    advance_to_next_valid_trip_detail_step()
    request_scroll_to_top()
    st.rerun()


def render_option_cards(question_key: str, options: List[str], icons: List[str], selected_value: str, on_click_fn) -> None:
    cols = st.columns(len(options))
    for i, option in enumerate(options):
        with cols[i]:
            with st.container(border=True):
                st.markdown(f"<div style='text-align:center; font-size:2.1rem; margin-bottom:0.35rem;'>{icons[i]}</div>", unsafe_allow_html=True)
                st.markdown(
                    f"<div style='text-align:center; min-height:48px; font-weight:550; font-size:0.95rem; color:#0B1220; letter-spacing:-0.01em;'>{option}</div>",
                    unsafe_allow_html=True,
                )
                if selected_value == option:
                    st.success("Selected")
                if st.button("Choose", key=f"{question_key}_{i}"):
                    on_click_fn(option)


def save_feedback(card: Dict[str, Any], reaction: str) -> None:
    st.session_state.feedback_events.append({"card_id": card["id"], "reaction": reaction, "profile": card["profile"]})


def load_feedback_cards() -> None:
    if st.session_state.feedback_cards_loaded:
        return
    preferences = current_question_evidence()
    destination_text = destination_for_feedback()
    try:
        cards = build_feedback_cards(preferences, destination_text, debug=False)
        st.session_state.feedback_cards = cards if cards else FEEDBACK_CARDS
    except Exception as e:
        st.session_state.feedback_cards = FEEDBACK_CARDS
        st.session_state.feedback_error = str(e)
    st.session_state.feedback_cards_loaded = True


def load_accommodation_options() -> None:
    if st.session_state.accommodation_loaded:
        return
    preferences = current_question_evidence()
    destination_text = destination_for_feedback()
    try:
        hotels = build_accommodation_options(
            preferences=preferences,
            destination_text=destination_text,
            trip_brief=st.session_state.trip_brief,
            user_extra_prompt=st.session_state.user_extra_prompt,
            debug=False,
        )
        st.session_state.accommodation_options = hotels[:CATEGORY_RESULT_LIMIT]
        if not hotels:
            st.session_state.accommodation_error = "No hotels were found from the provider search results for this query."
        for hotel in st.session_state.accommodation_options:
            st.session_state.hotel_photo_indices.setdefault(hotel["hotel_id"], 0)
        if st.session_state.accommodation_options:
            st.session_state.hotel_pointer = max(0, min(st.session_state.hotel_pointer, len(st.session_state.accommodation_options) - 1))
        else:
            st.session_state.hotel_pointer = 0
    except Exception as e:
        st.session_state.accommodation_options = []
        st.session_state.accommodation_error = str(e)
    st.session_state.accommodation_loaded = True


def load_restaurant_options() -> None:
    if st.session_state.restaurant_loaded:
        return
    preferences = current_question_evidence()
    destination_text = destination_for_feedback()
    try:
        restaurants = build_restaurant_options(
            preferences=preferences,
            destination_text=destination_text,
            trip_brief=st.session_state.trip_brief,
            user_extra_prompt=st.session_state.user_extra_prompt,
            debug=False,
        )
        st.session_state.restaurant_options = restaurants[:CATEGORY_RESULT_LIMIT]
        if not restaurants:
            st.session_state.restaurant_error = "No restaurants were found from the provider search results for this query."
        for item in st.session_state.restaurant_options:
            st.session_state.restaurant_photo_indices.setdefault(item["restaurant_id"], 0)
        st.session_state.restaurant_pointer = max(0, min(st.session_state.restaurant_pointer, len(st.session_state.restaurant_options) - 1)) if st.session_state.restaurant_options else 0
    except Exception as e:
        st.session_state.restaurant_options = []
        st.session_state.restaurant_error = str(e)
    st.session_state.restaurant_loaded = True


def load_activity_options() -> None:
    if st.session_state.activity_loaded:
        return
    preferences = current_question_evidence()
    destination_text = destination_for_feedback()
    try:
        activities = build_activity_options(
            preferences=preferences,
            destination_text=destination_text,
            trip_brief=st.session_state.trip_brief,
            user_extra_prompt=st.session_state.user_extra_prompt,
            debug=False,
        )
        st.session_state.activity_options = activities[:CATEGORY_RESULT_LIMIT]
        if not activities:
            st.session_state.activity_error = "No activities were found from the provider search results for this query."
        for item in st.session_state.activity_options:
            st.session_state.activity_photo_indices.setdefault(item["activity_id"], 0)
        st.session_state.activity_pointer = max(0, min(st.session_state.activity_pointer, len(st.session_state.activity_options) - 1)) if st.session_state.activity_options else 0
    except Exception as e:
        st.session_state.activity_options = []
        st.session_state.activity_error = str(e)
    st.session_state.activity_loaded = True


def build_buzzwords() -> List[str]:
    core = st.session_state.core_answers
    adaptive = st.session_state.adaptive_answers
    tags: List[str] = []
    mapping = [
        core.get("main_goal"),
        core.get("budget"),
        core.get("accommodation_type"),
        adaptive.get("trip_style"),
        adaptive.get("food_interest"),
        adaptive.get("nightlife"),
        adaptive.get("atmosphere"),
    ]
    for item in mapping:
        if item and item not in tags:
            tags.append(item)
    return tags[:6]


def build_trip_description() -> str:
    """Return a concise one-sentence trip description for the prompt window."""
    preferences = {**st.session_state.core_answers, **st.session_state.adaptive_answers}
    destination = destination_for_feedback()
    days = get_trip_days()
    budget = preferences.get("budget")
    goal = preferences.get("main_goal")
    food = preferences.get("food_interest")

    budget_words = {
        "$": "value-conscious",
        "$$": "mid-range",
        "$$$": "premium",
        "$$$$": "luxury",
    }
    goal_adjectives = {
        "Relaxation": "relaxing",
        "Adventure": "adventurous",
        "Culture": "cultural",
        "Nature": "scenic",
        "Sports": "active",
    }
    goal_focus = {
        "Relaxation": "restorative experiences",
        "Adventure": "outdoor activities",
        "Culture": "cultural highlights",
        "Nature": "nature and scenic experiences",
        "Sports": "sports and active experiences",
    }
    food_focus = {
        "Fine dining": "fine dining",
        "Local authentic restaurants": "local culinary experiences",
        "Street food and casual eats": "casual food discoveries",
        "Cafés and bakeries": "cafés and bakeries",
    }

    opening_parts = []
    if budget in budget_words:
        opening_parts.append(budget_words[budget])
    opening_parts.append(goal_adjectives.get(goal, "personalized"))
    opening = ", ".join(opening_parts)

    focus_parts = []
    if goal in goal_focus:
        focus_parts.append(goal_focus[goal])
    if food in food_focus:
        focus_parts.append(food_focus[food])

    focus_text = ""
    if focus_parts:
        focus_text = ", focused on " + " and ".join(focus_parts[:2])

    return f"A {opening} {days}-day exploration of {destination}{focus_text}."




def _budget_word(budget) -> str:
    return {
        "$": "Value",
        "$$": "Mid-range",
        "$$$": "Premium",
        "$$$$": "Luxury",
    }.get(str(budget or "").strip(), "")


def build_profile_summary_from_answers(core_answers: Dict[str, Any], adaptive_answers: Dict[str, Any]) -> str:
    preferences = {**(core_answers or {}), **(adaptive_answers or {})}
    budget = preferences.get("budget")
    goal = preferences.get("main_goal")
    food = preferences.get("food_interest")
    accommodation = preferences.get("accommodation_type")

    budget_words = {
        "$": "Value-conscious budget",
        "$$": "Mid-range budget",
        "$$$": "Premium budget",
        "$$$$": "Luxury budget",
    }
    accommodation_words = {
        "Luxury hotels": "luxury hotel stays",
        "Boutique hotels": "boutique hotel stays",
        "Resorts": "resort stays",
        "Rentals": "private rental stays",
        "Hostels": "hostel stays",
        "No preference": "flexible accommodation",
    }
    goal_words = {
        "Relaxation": "relaxing",
        "Adventure": "adventurous",
        "Culture": "cultural",
        "Nature": "nature-focused",
        "Sports": "active",
    }
    goal_focus = {
        "Relaxation": "restorative experiences",
        "Adventure": "outdoor activities",
        "Culture": "cultural highlights",
        "Nature": "scenic nature",
        "Sports": "sports and active experiences",
    }
    food_focus = {
        "Fine dining": "fine dining",
        "Local authentic restaurants": "local food",
        "Street food and casual eats": "casual food",
        "Cafés and bakeries": "cafés and bakeries",
    }

    first_parts = []
    if budget in budget_words:
        first_parts.append(budget_words[budget])
    if accommodation in accommodation_words:
        first_parts.append(accommodation_words[accommodation])
    elif accommodation:
        first_parts.append(str(accommodation).lower())

    trip_type = goal_words.get(goal, "personalized")
    focus = []
    if goal in goal_focus:
        focus.append(goal_focus[goal])
    if food in food_focus:
        focus.append(food_focus[food])

    lead = ", ".join(first_parts) if first_parts else "Flexible travel preferences"
    focus_text = f" focused on {' and '.join(focus[:2])}" if focus else ""
    return f"{lead} for a {trip_type} trip{focus_text}."


def build_profile_summary() -> str:
    return build_profile_summary_from_answers(st.session_state.core_answers, st.session_state.adaptive_answers)


def attempt_auto_save_memory_profile() -> None:
    if st.session_state.memory_profile_saved or st.session_state.loaded_profile_id:
        return
    if not st.session_state.memory_first_name.strip() or not st.session_state.memory_last_name.strip():
        return
    try:
        save_profile(
            first_name=st.session_state.memory_first_name,
            last_name=st.session_state.memory_last_name,
            profile_summary=build_profile_summary(),
            core_answers=st.session_state.core_answers,
            adaptive_answers=st.session_state.adaptive_answers,
            feedback_events=st.session_state.feedback_events,
        )
        st.session_state.memory_profile_saved = True
        st.session_state.memory_error = None
    except GoogleSheetsMemoryError as e:
        st.session_state.memory_error = str(e)

def render_buzzword_tags(tags: List[str]) -> None:
    """Render only the concise trip description text, without labels or keyword chips."""
    summary = build_trip_description()
    st.markdown(
        f"<p style='font-size:1.02rem; line-height:1.55; color:#1E293B; margin:0 0 1.1rem 0; font-weight:400;'>{escape(summary)}</p>",
        unsafe_allow_html=True,
    )

def trigger_pdf_download(pdf_bytes: bytes, file_name: str) -> None:
    """Triggers an automatic browser download after a PDF is generated."""
    safe_file_name = re.sub(r"[^A-Za-z0-9_.-]+", "_", file_name)
    b64_pdf = base64.b64encode(pdf_bytes).decode("utf-8")
    components.html(
        f"""
        <html>
            <body>
                <script>
                    const link = document.createElement('a');
                    link.href = "data:application/pdf;base64,{b64_pdf}";
                    link.download = "{safe_file_name}";
                    document.body.appendChild(link);
                    link.click();
                    document.body.removeChild(link);
                </script>
            </body>
        </html>
        """,
        height=0,
    )


def saved_trip_items() -> tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]]]:
    itinerary = st.session_state.itinerary or {}
    accommodation = list(itinerary.get("accommodation", {}).values())
    restaurants = list(itinerary.get("restaurants", {}).values())
    activities = list(itinerary.get("activities", {}).values())
    return accommodation, restaurants, activities



def safe_float(value: Any) -> Optional[float]:
    if value in (None, ""):
        return None
    try:
        return float(value)
    except Exception:
        return None


def distance_km_between_items(a: Dict[str, Any], b: Dict[str, Any]) -> Optional[float]:
    lat1 = safe_float(a.get("latitude"))
    lon1 = safe_float(a.get("longitude"))
    lat2 = safe_float(b.get("latitude"))
    lon2 = safe_float(b.get("longitude"))
    if None in (lat1, lon1, lat2, lon2):
        return None

    radius_km = 6371.0
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    h = (
        math.sin(dlat / 2) ** 2
        + math.cos(math.radians(lat1))
        * math.cos(math.radians(lat2))
        * math.sin(dlon / 2) ** 2
    )
    return radius_km * 2 * math.asin(math.sqrt(h))


def compact_place_name(item: Dict[str, Any], fallback: str = "hotel") -> str:
    name = str(item.get("name") or item.get("title") or fallback).strip()
    return name if len(name) <= 34 else name[:31].rstrip() + "..."


def stable_variant_index(seed: Any, count: int) -> int:
    """Stable pseudo-random index so copy varies by place but does not change on rerun."""
    if count <= 0:
        return 0
    text = str(seed or "travel concierge")
    return sum((idx + 1) * ord(char) for idx, char in enumerate(text)) % count


def short_area_label(item: Dict[str, Any]) -> str:
    """Extract a concise area label from the best available location field."""
    for key in ["town", "location_label", "short_address", "address"]:
        value = str(item.get(key) or "").strip()
        if value:
            value = value.split(",")[0].strip()
            value = re.sub(r"\b[A-Z]{2}\s*\d{4,6}\b", "", value).strip()
            if len(value) > 34:
                value = value[:31].rstrip() + "..."
            return value
    return "a convenient area"


def clean_descriptor(value: Any, fallback: str) -> str:
    text = str(value or "").strip().lower()
    text = re.sub(r"[_-]+", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text or fallback


def hotel_style_label(item: Dict[str, Any]) -> str:
    name = str(item.get("name") or item.get("title") or "").lower()
    types = " ".join(str(t).lower() for t in item.get("types", []) or [])
    preferred = str(st.session_state.core_answers.get("accommodation_type") or "").lower()
    combined = f"{name} {types} {preferred}"

    if "rental" in combined or "apartment" in combined or "apart" in combined:
        return "rental"
    if "boutique" in combined:
        return "boutique stay"
    if "resort" in combined:
        return "resort"
    if "hostel" in combined:
        return "hostel"
    if "luxury" in combined or "5 star" in combined or "five star" in combined:
        return "polished hotel"
    return "hotel"


def fit_reason_text(kind: str, item: Dict[str, Any]) -> str:
    """Return a short, place-specific fit line without review/rating language."""
    title_seed = item.get("name") or item.get("title") or item.get("hotel_id") or item.get("restaurant_id") or item.get("activity_id")
    area = short_area_label(item)

    if kind == "hotel":
        style = hotel_style_label(item)
        options = [
            f"Trendy {style} in {area} with an easy base for exploring.",
            f"Polished {style} in {area}, good for a smooth stay.",
            f"Comfortable {style} with a convenient {area} location.",
            f"Stylish {style} that keeps the trip relaxed and well connected.",
            f"Clean, modern {style} suited to an easy city base.",
            f"Well-located {style} with a calm, practical feel.",
        ]
        return options[stable_variant_index(title_seed, len(options))]

    if kind == "restaurant":
        spot_type = clean_descriptor(item.get("spot_type"), "local dining spot")
        meal_slot = clean_descriptor(item.get("meal_slot"), "meal")
        food_pref = clean_descriptor(
            st.session_state.adaptive_answers.get("food_interest") or st.session_state.core_answers.get("food_interest"),
            "local food",
        )
        if food_pref == "food is not a major focus":
            food_pref = "easy dining"
        options = [
            f"Lively {spot_type} for a relaxed {meal_slot} stop.",
            f"Neighbourhood {spot_type} with a more local feel.",
            f"Stylish {spot_type} that adds a good food moment to the day.",
            f"Easy {meal_slot} pick for {food_pref} without overplanning.",
            f"Casual {spot_type} that fits naturally into the route.",
            f"Good {meal_slot} option with a simple, enjoyable vibe.",
        ]
        return options[stable_variant_index(title_seed, len(options))]

    activity_type = clean_descriptor(item.get("activity_type"), "experience")
    effort = clean_descriptor(item.get("effort"), "low-key")
    options = [
        f"Low-fuss {activity_type} that adds something memorable to the day.",
        f"A {activity_type} stop with a {effort} pace and easy flow.",
        f"Good choice for adding texture without making the day too packed.",
        f"A simple, well-placed {activity_type} experience for the itinerary.",
        f"Nice {activity_type} pick that gives the day a stronger sense of place.",
        f"A {effort} activity that keeps the plan interesting but manageable.",
    ]
    return options[stable_variant_index(title_seed, len(options))]


def render_item_title_with_reason(kind: str, item: Dict[str, Any], fallback: str = "Option", summary: bool = False) -> None:
    title = str(item.get("name") or item.get("title") or fallback).strip() or fallback
    reason = fit_reason_text(kind, item)
    class_name = "tc-summary-title" if summary else "tc-listing-title"
    st.markdown(
        f"<div class='{class_name}'><strong>{escape(title)}</strong> "
        f"<span class='tc-fit-reason'>– {escape(reason)}</span></div>",
        unsafe_allow_html=True,
    )


def format_saved_hotel_distance(distance_km: float) -> str:
    """Compact distance label for saved-hotel context."""
    return f"{distance_km:.1f} km"


def drive_time_from_hotel_label(distance_km: float) -> str:
    """Always show estimated driving time from the saved hotel."""
    road_km = max(distance_km * 1.35, 0.05)
    driving_minutes = max(3, round((road_km / 28.0) * 60 + 3))
    return f"{driving_minutes} min drive"


def distance_context_label(distance_km: float) -> str:
    if distance_km <= 0.8:
        return "very close"
    if distance_km <= 2.0:
        return "close"
    if distance_km <= 5.0:
        return "short ride"
    if distance_km <= 10.0:
        return "moderate ride"
    return "longer ride"


def hotel_distance_labels_for_item(
    item: Dict[str, Any],
    hotels: Optional[List[Dict[str, Any]]] = None,
) -> List[str]:
    hotels = hotels if hotels is not None else list((st.session_state.itinerary or {}).get("accommodation", {}).values())
    labels: List[str] = []

    for hotel in hotels:
        distance_km = distance_km_between_items(hotel, item)
        if distance_km is None:
            continue
        hotel_name = compact_place_name(hotel, "hotel")
        distance_label = format_saved_hotel_distance(distance_km)
        time_label = drive_time_from_hotel_label(distance_km)
        labels.append(f"{hotel_name}: {distance_label} {time_label}")

    return labels


def render_hotel_distance_labels(item: Dict[str, Any]) -> None:
    hotels = list((st.session_state.itinerary or {}).get("accommodation", {}).values())
    if not hotels:
        return

    labels = hotel_distance_labels_for_item(item, hotels)
    heading = "Distance from saved hotel" if len(hotels) == 1 else "Distance from saved hotels"

    if labels:
        st.write(f"**{heading}:**")
        for label in labels:
            st.caption(label)
    else:
        st.write(f"**{heading}:** Not available")


def hotel_distance_lines_for_pdf(item: Dict[str, Any]) -> List[str]:
    hotels = list((st.session_state.itinerary or {}).get("accommodation", {}).values())
    if not hotels:
        return []

    labels = hotel_distance_labels_for_item(item, hotels)
    heading = "Distance from hotel" if len(hotels) == 1 else "Distance from hotels"

    if labels:
        return [f"{heading}: {escape(label)}" for label in labels]
    return [f"{heading}: Not available"]



def trip_uses_flexible_dates() -> bool:
    answers = st.session_state.core_answers or {}
    return (
        answers.get("dates_confirmed") == "flexible"
        or answers.get("dates_mode") == "No, flexible"
    )


def route_generation_context() -> Dict[str, Any]:
    trip_brief = st.session_state.trip_brief or {}
    preferences = {**st.session_state.core_answers, **st.session_state.adaptive_answers}

    if trip_uses_flexible_dates():
        start_str = "Flexible dates"
        end_str = f"{get_trip_days()} days"
    else:
        start = trip_brief.get("fixed_start_date")
        end = trip_brief.get("fixed_end_date")
        start_str = start.strftime("%Y-%m-%d") if start else "Day 1"
        end_str = end.strftime("%Y-%m-%d") if end else f"Day {get_trip_days()}"

    return {
        "destination": destination_for_feedback(),
        "trip_days": get_trip_days(),
        "start_date": start_str,
        "end_date": end_str,
        "preferences": preferences,
    }


def generate_and_store_day_by_day_pdf() -> None:
    """Generates a day-by-day itinerary through itinerary_route.py and stores its PDF bytes."""
    accommodation, restaurants, activities = saved_trip_items()
    if not (accommodation or restaurants or activities):
        raise ValueError("Save at least one hotel, restaurant, or activity before generating an optimized itinerary.")

    context = route_generation_context()
    route = generate_day_by_day_route(
        destination=context["destination"],
        trip_days=context["trip_days"],
        start_date=context["start_date"],
        end_date=context["end_date"],
        accommodation=accommodation,
        restaurants=restaurants,
        activities=activities,
        preferences=context["preferences"],
    )
    st.session_state.day_by_day_route = route
    st.session_state.day_by_day_route_pdf_bytes = generate_day_by_day_route_pdf_bytes(route)
    st.session_state.route_error = None


def render_day_by_day_itinerary_download() -> None:
    """Creates a stable native download flow for the optimized day-by-day itinerary PDF."""
    accommodation, restaurants, activities = saved_trip_items()
    if not (accommodation or restaurants or activities):
        st.info("Save at least one hotel, restaurant, or activity before downloading an optimized itinerary.")
        return

    download_slot = st.empty()
    if not st.session_state.get("day_by_day_route_pdf_bytes"):
        with download_slot:
            if st.button("Download optimized day-by-day itinerary PDF", width="stretch"):
                st.session_state.route_loading = True
                st.session_state.route_error = None
                with st.spinner("Creating your optimized day-by-day itinerary PDF..."):
                    try:
                        generate_and_store_day_by_day_pdf()
                    except Exception as e:
                        st.session_state.route_error = str(e)
                    finally:
                        st.session_state.route_loading = False

    if st.session_state.get("day_by_day_route_pdf_bytes"):
        with download_slot:
            st.download_button(
                "Download optimized day-by-day itinerary PDF",
                data=st.session_state.day_by_day_route_pdf_bytes,
                file_name="optimized_day_by_day_itinerary.pdf",
                mime="application/pdf",
                width="stretch",
                key="native_download_route_pdf",
            )

    if st.session_state.route_error:
        st.error(f"Could not generate optimized itinerary: {st.session_state.route_error}")


def render_saved_choices_pdf_download() -> None:
    """Creates a stable native download flow for saved hotels, restaurants, and activities."""
    accommodation, restaurants, activities = saved_trip_items()
    if not (accommodation or restaurants or activities):
        st.info("Save at least one hotel, restaurant, or activity before downloading your choices.")
        return

    download_slot = st.empty()
    if not st.session_state.get("saved_choices_pdf_bytes"):
        with download_slot:
            if st.button("Download saved choices PDF", width="stretch"):
                with st.spinner("Creating your saved choices PDF..."):
                    try:
                        st.session_state.saved_choices_pdf_bytes = generate_itinerary_pdf_bytes()
                        st.session_state.saved_choices_pdf_error = None
                    except Exception as e:
                        st.session_state.saved_choices_pdf_bytes = None
                        st.session_state.saved_choices_pdf_error = str(e)

    if st.session_state.get("saved_choices_pdf_bytes"):
        with download_slot:
            st.download_button(
                "Download saved choices PDF",
                data=st.session_state.saved_choices_pdf_bytes,
                file_name="saved_trip_choices.pdf",
                mime="application/pdf",
                width="stretch",
                key="native_download_saved_choices_pdf",
            )

    if st.session_state.saved_choices_pdf_error:
        st.error(f"Could not create saved choices PDF: {st.session_state.saved_choices_pdf_error}")


def run_pending_pdf_download() -> None:
    pending = st.session_state.get("pending_pdf_download")
    if not pending:
        return
    trigger_pdf_download(pending["bytes"], pending["file_name"])
    st.session_state.pending_pdf_download = None


def display_image_gallery(image_urls: List[str]) -> None:
    if not image_urls:
        st.info("No images available for this option.")
        return
    shown_urls = image_urls[:5]
    cols = st.columns(len(shown_urls))
    for i, url in enumerate(shown_urls):
        with cols[i]:
            st.image(url, width="stretch")



def render_fixed_image(image_url: Optional[str], height: int = 245, summary: bool = False) -> None:
    """Render a cropped, fixed-height image so card sizes do not jump while clicking through photos."""
    frame_class = "tc-summary-photo-frame" if summary else "tc-fixed-photo-frame"
    safe_url = escape(str(image_url or ""), {'"': '&quot;'})
    if safe_url:
        st.markdown(
            f'<div class="{frame_class}" style="height:{height}px;"><img src="{safe_url}" /></div>',
            unsafe_allow_html=True,
        )
    else:
        st.markdown(
            f'<div class="{frame_class}" style="height:{height}px;"><span class="tc-photo-placeholder">No photo available</span></div>',
            unsafe_allow_html=True,
        )


def get_trip_days() -> int:
    trip_brief = st.session_state.trip_brief or {}

    if trip_uses_flexible_dates():
        return max(1, int(trip_brief.get("trip_length_days", 1)))

    start = trip_brief.get("fixed_start_date")
    end = trip_brief.get("fixed_end_date")
    if start and end:
        try:
            return max(1, (end - start).days or int(trip_brief.get("trip_length_days", 1)))
        except Exception:
            pass
    return max(1, int(trip_brief.get("trip_length_days", 1)))


def midpoint_from_price_text(price_text: Optional[str]) -> float:
    if not price_text:
        return 0.0
    nums = [int(x.replace(',', '')) for x in re.findall(r"\$([0-9,]+)", str(price_text))]
    if len(nums) >= 2:
        return (nums[0] + nums[1]) / 2
    if len(nums) == 1:
        return float(nums[0])
    return 0.0


def restaurant_estimate_from_label(price_label: Optional[str]) -> float:
    label = str(price_label or "Price not available")
    nums = [int(x.replace(',', '')) for x in re.findall(r"\$([0-9,]+)", label)]
    if len(nums) >= 2:
        return (nums[0] + nums[1]) / 2
    if len(nums) == 1:
        return float(nums[0])
    mapping = {
        "$": 20.0,
        "$$": 40.0,
        "$$$": 80.0,
        "$$$$": 150.0,
        "Price not available": 35.0,
    }
    return mapping.get(label, 35.0)


def activity_estimate_from_label(price_label: Optional[str]) -> float:
    label = str(price_label or "Price not available")
    nums = [int(x.replace(',', '')) for x in re.findall(r"\$([0-9,]+)", label)]
    if len(nums) >= 2:
        return (nums[0] + nums[1]) / 2
    if len(nums) == 1:
        return float(nums[0])
    mapping = {
        "$": 25.0,
        "$$": 60.0,
        "$$$": 120.0,
        "$$$$": 240.0,
        "Price not available": 50.0,
    }
    return mapping.get(label, 50.0)


def hotel_nightly_estimate(item: Dict[str, Any], nights: int) -> float:
    """Return a nightly hotel estimate from the saved itinerary entry."""
    nightly = midpoint_from_price_text(item.get("estimated_price_per_night_usd"))
    if nightly > 0:
        return nightly

    # Fallback for older saved entries that may only have a trip-total label.
    total = midpoint_from_price_text(item.get("estimated_total_price_usd"))
    return total / max(1, nights) if total > 0 else 0.0


def calculate_expected_total_cost() -> Dict[str, float]:
    itinerary = st.session_state.itinerary or {}
    hotels_by_id = itinerary.get("accommodation", {}) or {}

    # Preserve the order the user saved hotels in, then append any remaining entries.
    ordered_hotels = [
        hotels_by_id[hotel_id]
        for hotel_id in st.session_state.get("saved_hotel_ids", [])
        if hotel_id in hotels_by_id
    ]
    ordered_hotels += [item for hotel_id, item in hotels_by_id.items() if item not in ordered_hotels]

    restaurants = list((itinerary.get("restaurants", {}) or {}).values())
    activities = list((itinerary.get("activities", {}) or {}).values())

    nights = max(1, get_trip_days())

    # Important: multiple selected hotels are alternative / split-stay options.
    # Count exactly one hotel per night, rather than charging every hotel for every night.
    nightly_hotel_prices = [hotel_nightly_estimate(item, nights) for item in ordered_hotels]
    nightly_hotel_prices = [price for price in nightly_hotel_prices if price > 0]
    hotel_total = (
        sum(nightly_hotel_prices[i % len(nightly_hotel_prices)] for i in range(nights))
        if nightly_hotel_prices
        else 0.0
    )

    restaurant_total = sum(restaurant_estimate_from_label(item.get("price")) for item in restaurants)
    activity_total = sum(activity_estimate_from_label(item.get("price")) for item in activities)
    grand_total = hotel_total + restaurant_total + activity_total

    return {
        "hotels": hotel_total,
        "restaurants": restaurant_total,
        "activities": activity_total,
        "grand_total": grand_total,
    }


def money_label(amount: float) -> str:
    return f"USD ${amount:,.0f}"


def render_labeled_value(label: str, value: Any, fallback: str = "Not available") -> None:
    """Render label/value rows as HTML so dollar signs are not treated as markdown math."""
    text = fallback if value in (None, "", []) else str(value)
    st.markdown(
        f"<div class='tc-value-line'><strong>{escape(str(label))}:</strong> {escape(text)}</div>",
        unsafe_allow_html=True,
    )


def local_tips_for_pdf(destination: str, route: Optional[Dict[str, Any]] = None) -> List[str]:
    """Return route-generated local tips when available, otherwise practical destination-specific fallback tips."""
    tips = []
    if isinstance(route, dict):
        tips = [str(t).strip() for t in (route.get("tips") or []) if str(t).strip()]
    if not tips:
        saved_route = st.session_state.get("day_by_day_route")
        if isinstance(saved_route, dict):
            tips = [str(t).strip() for t in (saved_route.get("tips") or []) if str(t).strip()]
    if tips:
        return tips[:4]
    clean_destination = str(destination or "your destination").strip() or "your destination"
    return [
        f"Group saved restaurants and activities by neighbourhood in {clean_destination} to avoid unnecessary cross-city travel.",
        "Book popular restaurants and ticketed attractions ahead when exact times matter.",
        "Keep one flexible slot each day so the plan still feels relaxed on the ground.",
    ]


def add_local_tips_to_story(story: List[Any], tips: List[str], section_style: ParagraphStyle, body_style: ParagraphStyle) -> None:
    if not tips:
        return
    story.append(Paragraph("Local Tips", section_style))
    for tip in tips:
        story.append(Paragraph(f"• {escape(str(tip))}", body_style))
    story.append(Spacer(1, 0.06 * inch))


def fetch_image_bytes(url: Optional[str]) -> Optional[bytes]:
    if not url:
        return None
    try:
        resp = requests.get(url, timeout=10)
        resp.raise_for_status()
        return resp.content
    except Exception:
        return None


def pdf_image_from_item(
    item: Dict[str, Any],
    width: float = 1.55 * inch,
    height: float = 1.12 * inch,
    allow_placeholder: bool = False,
):
    """Returns a PDF image flowable. If no photo is available, optionally returns a clean placeholder to preserve card layout."""
    image_urls = item.get("image_urls", []) or []
    if image_urls:
        raw = fetch_image_bytes(image_urls[0])
        if raw:
            try:
                return Image(io.BytesIO(raw), width=width, height=height)
            except Exception:
                pass

    if not allow_placeholder:
        return None

    placeholder_style = ParagraphStyle(
        "PhotoPlaceholder",
        fontName="Helvetica",
        fontSize=8,
        leading=10,
        textColor=colors.HexColor("#6B7280"),
        alignment=TA_CENTER,
    )
    placeholder = Table(
        [[Paragraph("Photo unavailable", placeholder_style)]],
        colWidths=[width],
        rowHeights=[height],
    )
    placeholder.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F3F4F6")),
        ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#E5E7EB")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    return placeholder

def itinerary_keyword_summary() -> str:
    tags = build_buzzwords()
    return ", ".join(tags) if tags else "Personalized trip plan"


def append_pdf_keyword_block(story: List[Any], tags: List[str], label_style: ParagraphStyle, chip_style: ParagraphStyle) -> None:
    """Adds a prose trip summary to the PDFs instead of keyword chips."""
    summary = build_trip_description()
    if not summary:
        return

    summary_style = ParagraphStyle(
        "PdfTripSummaryText",
        parent=label_style,
        fontName="Helvetica",
        fontSize=9.5,
        leading=12.5,
        textColor=colors.HexColor("#374151"),
        spaceAfter=8,
    )
    story.append(Paragraph("Trip summary", label_style))
    summary_box = Table(
        [[Paragraph(escape(summary), summary_style)]],
        colWidths=[6.55 * inch],
        hAlign="LEFT",
    )
    summary_box.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#FBFCFF")),
        ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#E5E7EB")),
        ("LEFTPADDING", (0, 0), (-1, -1), 9),
        ("RIGHTPADDING", (0, 0), (-1, -1), 9),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    story.append(summary_box)
    story.append(Spacer(1, 0.14 * inch))

def saved_item_lookup_for_pdf() -> Dict[str, Dict[str, Any]]:
    itinerary = st.session_state.itinerary or {}
    lookup: Dict[str, Dict[str, Any]] = {}
    for item in itinerary.get("accommodation", {}).values():
        if item.get("hotel_id"):
            lookup[str(item["hotel_id"])] = item
    for item in itinerary.get("restaurants", {}).values():
        if item.get("restaurant_id"):
            lookup[str(item["restaurant_id"])] = item
    for item in itinerary.get("activities", {}).values():
        if item.get("activity_id"):
            lookup[str(item["activity_id"])] = item
    return lookup


def pdf_normalize_name(text: str) -> str:
    text = (text or "").lower()
    text = re.sub(r"[^a-z0-9 ]+", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def pdf_name_similarity(a: str, b: str) -> float:
    return SequenceMatcher(None, pdf_normalize_name(a), pdf_normalize_name(b)).ratio()

def pdf_maps_search_url(name: str, address: str = "", destination: str = "") -> str:
    query = " ".join(part for part in [name, address, destination] if part).strip()
    if not query:
        return ""
    return f"https://www.google.com/maps/search/?api=1&query={quote_plus(query)}"


def pdf_website_url_for_item(item: Dict[str, Any]) -> str:
    return str(item.get("website") or "").strip()


def pdf_maps_url_for_item(item: Dict[str, Any], destination: str = "") -> str:
    name = str(item.get("name") or item.get("title") or "").strip()
    address = str(item.get("address") or "").strip()
    return str(item.get("google_maps_uri") or "").strip() or pdf_maps_search_url(name, address, destination)


def append_pdf_links(text_parts: List[Any], item: Dict[str, Any], destination: str, link_style: ParagraphStyle) -> None:
    website_url = pdf_website_url_for_item(item)
    maps_url = pdf_maps_url_for_item(item, destination)

    if website_url:
        safe_website = escape(website_url, {'"': '&quot;'})
        text_parts.append(Paragraph(f'<link href="{safe_website}">Website</link>', link_style))
    else:
        text_parts.append(Paragraph("Website: Not available", link_style))

    if maps_url:
        safe_maps = escape(maps_url, {'"': '&quot;'})
        text_parts.append(Paragraph(f'<link href="{safe_maps}">Maps</link>', link_style))


def enrich_pdf_item(item: Dict[str, Any], destination: str, category_hint: str = "") -> Dict[str, Any]:
    """
    Adds missing photos and links for PDF cards where possible.
    For saved API items this usually just preserves existing data.
    For LLM-suggested route items this tries a Google Places lookup.
    """
    enriched = dict(item or {})
    name = str(enriched.get("name") or enriched.get("title") or "").strip()
    if not name:
        return enriched

    has_photo = bool(enriched.get("image_urls"))
    has_link = bool(enriched.get("website") or enriched.get("google_maps_uri"))
    if has_photo and has_link:
        return enriched

    cache_key = f"{category_hint}|{name}|{destination}|{str(enriched.get('address') or '')}"
    cache = st.session_state.pdf_enrichment_cache
    if cache_key in cache:
        cached = cache[cache_key]
    else:
        cached = {}
        try:
            query_bits = [name, str(enriched.get("address") or ""), destination, category_hint]
            query = " ".join(bit for bit in query_bits if bit).strip()
            results = google_text_search(query, max_results=1)
            if results:
                cached = results[0]
        except Exception:
            cached = {}
        cache[cache_key] = cached

    if cached:
        if not enriched.get("image_urls"):
            enriched["image_urls"] = cached.get("image_urls", []) or []
        if not enriched.get("website"):
            enriched["website"] = cached.get("website")
        if not enriched.get("google_maps_uri"):
            enriched["google_maps_uri"] = cached.get("google_maps_uri")
        if not enriched.get("address"):
            enriched["address"] = cached.get("address")
        if not enriched.get("review_label") and cached.get("rating"):
            rating = cached.get("rating")
            count = cached.get("review_count")
            enriched["review_label"] = f"{rating} ({count} reviews)" if count else str(rating)

    if not enriched.get("google_maps_uri"):
        enriched["google_maps_uri"] = pdf_maps_search_url(
            name,
            str(enriched.get("address") or ""),
            destination,
        )
    return enriched


def find_saved_item_for_route_slot(slot: Dict[str, Any], saved_lookup: Dict[str, Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    place_id = str(slot.get("place_id") or "")
    if place_id in saved_lookup:
        return saved_lookup[place_id]

    slot_name = pdf_normalize_name(str(slot.get("name") or ""))
    if not slot_name:
        return None

    best_item = None
    best_score = 0.0
    for item in saved_lookup.values():
        item_name = pdf_normalize_name(str(item.get("name") or item.get("title") or ""))
        if not item_name:
            continue
        score = 1.0 if item_name == slot_name else pdf_name_similarity(item_name, slot_name)
        if score > best_score:
            best_item = item
            best_score = score

    return best_item if best_score >= 0.72 else None


def route_slot_to_pdf_item(slot: Dict[str, Any], saved_lookup: Dict[str, Dict[str, Any]], destination: str) -> Dict[str, Any]:
    saved_item = find_saved_item_for_route_slot(slot, saved_lookup)
    if saved_item:
        return enrich_pdf_item(saved_item, destination, str(slot.get("type") or ""))

    item = {
        "name": slot.get("name"),
        "address": slot.get("address"),
        "latitude": slot.get("latitude"),
        "longitude": slot.get("longitude"),
        "website": slot.get("website"),
        "google_maps_uri": slot.get("google_maps_uri"),
        "image_urls": slot.get("image_urls", []) or [],
        "price": slot.get("price"),
        "review_label": slot.get("review_label"),
    }
    return enrich_pdf_item(item, destination, str(slot.get("type") or ""))



def generate_itinerary_pdf_bytes() -> bytes:
    itinerary = st.session_state.itinerary or {}
    costs = calculate_expected_total_cost()
    destination = destination_for_feedback()
    extra_prompt = st.session_state.user_extra_prompt.strip()

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        leftMargin=0.65 * inch,
        rightMargin=0.65 * inch,
        topMargin=0.7 * inch,
        bottomMargin=0.65 * inch,
        title="Travel Itinerary Summary",
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "TripTitle",
        parent=styles["Title"],
        fontName="Helvetica-Bold",
        fontSize=20,
        leading=24,
        textColor=colors.HexColor("#1F3A5F"),
        spaceAfter=10,
        alignment=TA_LEFT,
    )
    sub_style = ParagraphStyle(
        "TripSub",
        parent=styles["BodyText"],
        fontName="Helvetica",
        fontSize=10.5,
        leading=14,
        textColor=colors.HexColor("#44546A"),
        spaceAfter=8,
    )
    section_style = ParagraphStyle(
        "SectionHead",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=13.5,
        leading=16,
        textColor=colors.HexColor("#1F3A5F"),
        spaceBefore=10,
        spaceAfter=8,
    )
    item_title_style = ParagraphStyle(
        "ItemTitle",
        parent=styles["Heading3"],
        fontName="Helvetica-Bold",
        fontSize=11,
        leading=13,
        textColor=colors.HexColor("#111827"),
        spaceAfter=4,
    )
    body_style = ParagraphStyle(
        "ItemBody",
        parent=styles["BodyText"],
        fontName="Helvetica",
        fontSize=9.5,
        leading=12.5,
        textColor=colors.HexColor("#374151"),
        spaceAfter=2,
    )
    link_style = ParagraphStyle(
        "Link",
        parent=body_style,
        textColor=colors.HexColor("#0B5FFF"),
    )
    keyword_label_style = ParagraphStyle(
        "KeywordLabel",
        parent=body_style,
        fontName="Helvetica-Bold",
        fontSize=9,
        leading=11,
        textColor=colors.HexColor("#667085"),
        spaceBefore=2,
        spaceAfter=5,
    )
    chip_style = ParagraphStyle(
        "KeywordChip",
        parent=body_style,
        fontName="Helvetica-Bold",
        fontSize=8.5,
        leading=10.5,
        textColor=colors.HexColor("#1F3A5F"),
        alignment=TA_CENTER,
    )

    story = []
    story.append(Paragraph("Travel Itinerary Summary", title_style))
    story.append(Paragraph(f"Destination: {escape(destination)}", sub_style))
    summary_table = Table(
        [
            [
                Paragraph(f"<b>Expected total cost</b><br/>{money_label(costs['grand_total'])}", body_style),
                Paragraph(f"<b>Saved items</b><br/>{len(itinerary.get('accommodation', {}))} stays, {len(itinerary.get('restaurants', {}))} restaurants, {len(itinerary.get('activities', {}))} activities", body_style),
                Paragraph(f"<b>Trip length</b><br/>{get_trip_days()} days", body_style),
            ]
        ],
        colWidths=[2.1 * inch, 2.2 * inch, 2.2 * inch],
    )
    summary_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F7FAFC")),
        ("BOX", (0, 0), (-1, -1), 0.6, colors.HexColor("#D9E2F2")),
        ("INNERGRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#E5E7EB")),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    story.append(summary_table)
    story.append(Spacer(1, 0.15 * inch))
    add_local_tips_to_story(story, local_tips_for_pdf(destination), section_style, body_style)

    if extra_prompt:
        story.append(Paragraph("Extra trip-wide preferences", section_style))
        story.append(Paragraph(escape(extra_prompt), body_style))

    def add_item_block(item: Dict[str, Any], lines: List[str], category_hint: str = ""):
        item = enrich_pdf_item(item, destination, category_hint)
        image = pdf_image_from_item(item, allow_placeholder=True)
        text_parts = [Paragraph(escape(item.get("name", "Untitled")), item_title_style)]
        for line in lines:
            text_parts.append(Paragraph(line, body_style))

        append_pdf_links(text_parts, item, destination, link_style)

        table = Table([[image, text_parts]], colWidths=[1.75 * inch, 4.9 * inch])
        table.setStyle(TableStyle([
            ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#E5E7EB")),
            ("BACKGROUND", (0, 0), (-1, -1), colors.white),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ("TOPPADDING", (0, 0), (-1, -1), 8),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ]))
        story.append(KeepTogether([table, Spacer(1, 0.12 * inch)]))

    sections = [
        ("Hotels", list(itinerary.get("accommodation", {}).values())),
        ("Restaurants", list(itinerary.get("restaurants", {}).values())),
        ("Activities", list(itinerary.get("activities", {}).values())),
    ]

    for section_name, items in sections:
        story.append(Paragraph(section_name, section_style))
        if not items:
            story.append(Paragraph("No items saved yet.", body_style))
            continue
        for item in items:
            if section_name == "Hotels":
                lines = [
                    f"Expected price: {escape(str(item.get('estimated_price_per_night_usd', 'Not available')))} | {escape(str(item.get('estimated_total_price_usd', 'Not available')))}",
                    f"Reviews: {escape(str(item.get('review_label', 'Not available')))}",
                    f"Distance: {escape(str(item.get('distance_from_city_centre', 'Not available')))}",
                ]
            elif section_name == "Restaurants":
                lines = [
                    f"Spot type: {escape(str(item.get('spot_type', 'Not available')))}",
                    f"Avg. per person: {escape(str(item.get('price', 'Not available')))}",
                    f"Reviews: {escape(str(item.get('review_label', 'Not available')))}",
                ] + hotel_distance_lines_for_pdf(item)
            else:
                activity_type = str(item.get("type") or "activity").lower()
                description = item.get("reason") or f"This {activity_type} option gives the trip a clear activity anchor while still leaving room around it."
                lines = [
                    escape(str(description)),
                    f"Expected activity cost: {escape(str(item.get('price', 'Not available')))}",
                    f"Reviews: {escape(str(item.get('review_label', 'Not available')))}",
                ] + hotel_distance_lines_for_pdf(item)
            add_item_block(item, lines, section_name)

    doc.build(story)
    return buffer.getvalue()



def day_range_label(start_day: int, end_day: int) -> str:
    return f"Day {start_day}" if start_day == end_day else f"Days {start_day}–{end_day}"


def find_saved_hotel_for_route_hotel(hotel: Dict[str, Any], saved_lookup: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    hotel_id = str(hotel.get("id") or "").strip()
    hotel_name = str(hotel.get("name") or "").strip()

    if hotel_id and hotel_id in saved_lookup:
        return saved_lookup[hotel_id]

    best_item = None
    best_score = 0.0
    for item in saved_lookup.values():
        if not item.get("hotel_id"):
            continue
        item_name = str(item.get("name") or "").strip()
        if not item_name:
            continue
        score = 1.0 if pdf_normalize_name(item_name) == pdf_normalize_name(hotel_name) else pdf_name_similarity(item_name, hotel_name)
        if score > best_score:
            best_item = item
            best_score = score

    if best_item and best_score >= 0.72:
        return best_item

    return {"name": hotel_name, "hotel_id": hotel_id}


def route_hotel_ranges(route: Dict[str, Any], saved_lookup: Dict[str, Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Compress daily hotel assignments into non-repeating stay ranges."""
    ranges: List[Dict[str, Any]] = []
    active_key = None
    active_start = None
    active_hotel: Optional[Dict[str, Any]] = None

    for idx, day in enumerate(route.get("days", []) or [], start=1):
        hotel = day.get("hotel") or {}
        key = str(hotel.get("id") or hotel.get("name") or "").strip()
        if not key:
            continue

        if active_key is None:
            active_key = key
            active_start = idx
            active_hotel = hotel
            continue

        if key != active_key:
            ranges.append({
                "start_day": active_start,
                "end_day": idx - 1,
                "hotel": find_saved_hotel_for_route_hotel(active_hotel or {}, saved_lookup),
                "key": active_key,
            })
            active_key = key
            active_start = idx
            active_hotel = hotel

    if active_key is not None:
        total_days = len(route.get("days", []) or [])
        ranges.append({
            "start_day": active_start or 1,
            "end_day": total_days,
            "hotel": find_saved_hotel_for_route_hotel(active_hotel or {}, saved_lookup),
            "key": active_key,
        })

    return ranges


def route_slot_sentence(slot: Dict[str, Any], item: Dict[str, Any]) -> str:
    """Use a short natural description instead of category/buzzword labels."""
    description = str(slot.get("description") or "").strip()
    if description:
        return description

    name = str(slot.get("name") or item.get("name") or "This stop").strip()
    slot_type = str(slot.get("type") or "").lower()

    if slot_type == "restaurant":
        return f"{name} is included as a meal stop that fits the flow of the day and keeps the route practical."
    if slot_type == "activity":
        return f"{name} is included as a main activity stop, giving the day structure without repeating saved options."
    return f"{name} is included because it fits the overall route and traveller preferences."


def generate_day_by_day_route_pdf_bytes(route: Dict[str, Any]) -> bytes:
    """Builds a polished optimized PDF without repeating the hotel every day."""
    destination_raw = str(route.get("destination") or destination_for_feedback())
    destination = escape(destination_raw)
    summary = escape(str(route.get("summary", "")))
    costs = calculate_expected_total_cost()
    itinerary = st.session_state.itinerary or {}
    saved_lookup = saved_item_lookup_for_pdf()
    hotel_ranges = route_hotel_ranges(route, saved_lookup)

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        leftMargin=0.65 * inch,
        rightMargin=0.65 * inch,
        topMargin=0.7 * inch,
        bottomMargin=0.65 * inch,
        title="Optimized Itinerary",
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "RouteTripTitle",
        parent=styles["Title"],
        fontName="Helvetica-Bold",
        fontSize=20,
        leading=24,
        textColor=colors.HexColor("#1F3A5F"),
        spaceAfter=10,
        alignment=TA_LEFT,
    )
    sub_style = ParagraphStyle(
        "RouteTripSub",
        parent=styles["BodyText"],
        fontName="Helvetica",
        fontSize=10.5,
        leading=14,
        textColor=colors.HexColor("#44546A"),
        spaceAfter=8,
    )
    section_style = ParagraphStyle(
        "RouteSectionHead",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=13.5,
        leading=16,
        textColor=colors.HexColor("#1F3A5F"),
        spaceBefore=10,
        spaceAfter=8,
    )
    item_title_style = ParagraphStyle(
        "RouteItemTitle",
        parent=styles["Heading3"],
        fontName="Helvetica-Bold",
        fontSize=11,
        leading=13,
        textColor=colors.HexColor("#111827"),
        spaceAfter=4,
    )
    body_style = ParagraphStyle(
        "RouteItemBody",
        parent=styles["BodyText"],
        fontName="Helvetica",
        fontSize=9.5,
        leading=12.5,
        textColor=colors.HexColor("#374151"),
        spaceAfter=2,
    )
    link_style = ParagraphStyle(
        "RouteLink",
        parent=body_style,
        textColor=colors.HexColor("#0B5FFF"),
    )
    keyword_label_style = ParagraphStyle(
        "RouteKeywordLabel",
        parent=body_style,
        fontName="Helvetica-Bold",
        fontSize=9,
        leading=11,
        textColor=colors.HexColor("#667085"),
        spaceBefore=2,
        spaceAfter=5,
    )
    chip_style = ParagraphStyle(
        "RouteKeywordChip",
        parent=body_style,
        fontName="Helvetica-Bold",
        fontSize=8.5,
        leading=10.5,
        textColor=colors.HexColor("#1F3A5F"),
        alignment=TA_CENTER,
    )
    suggested_tag_style = ParagraphStyle(
        "RouteSuggestedTag",
        parent=body_style,
        fontName="Helvetica-Bold",
        fontSize=8.5,
        leading=10.5,
        textColor=colors.HexColor("#92400E"),
        alignment=TA_CENTER,
    )

    story = []
    story.append(Paragraph("Optimized Itinerary", title_style))
    story.append(Paragraph(f"Destination: {destination}", sub_style))
    summary_table = Table(
        [
            [
                Paragraph(f"<b>Expected total cost</b><br/>{money_label(costs['grand_total'])}", body_style),
                Paragraph(f"<b>Saved items</b><br/>{len(itinerary.get('accommodation', {}))} stays, {len(itinerary.get('restaurants', {}))} restaurants, {len(itinerary.get('activities', {}))} activities", body_style),
                Paragraph(f"<b>Trip length</b><br/>{get_trip_days()} days", body_style),
            ]
        ],
        colWidths=[2.1 * inch, 2.2 * inch, 2.2 * inch],
    )
    summary_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F7FAFC")),
        ("BOX", (0, 0), (-1, -1), 0.6, colors.HexColor("#D9E2F2")),
        ("INNERGRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#E5E7EB")),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    story.append(summary_table)
    story.append(Spacer(1, 0.15 * inch))
    add_local_tips_to_story(story, local_tips_for_pdf(destination_raw, route), section_style, body_style)

    def add_route_card(item: Dict[str, Any], lines: List[str], category_hint: str = "", is_suggested: bool = False) -> None:
        item = enrich_pdf_item(item, destination_raw, category_hint)
        image = pdf_image_from_item(item, allow_placeholder=True)
        text_parts = []
        if is_suggested:
            suggested_tag = Table(
                [[Paragraph("★ Suggested", suggested_tag_style)]],
                colWidths=[1.05 * inch],
            )
            suggested_tag.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#FEF3C7")),
                ("BOX", (0, 0), (-1, -1), 0.4, colors.HexColor("#F59E0B")),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ]))
            text_parts.extend([suggested_tag, Spacer(1, 0.04 * inch)])
        text_parts.append(Paragraph(escape(str(item.get("name") or item.get("title") or "Untitled")), item_title_style))
        for line in lines:
            if line:
                text_parts.append(Paragraph(line, body_style))

        append_pdf_links(text_parts, item, destination_raw, link_style)

        table = Table([[image, text_parts]], colWidths=[1.75 * inch, 4.9 * inch])
        table.setStyle(TableStyle([
            ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#E5E7EB")),
            ("BACKGROUND", (0, 0), (-1, -1), colors.white),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ("TOPPADDING", (0, 0), (-1, -1), 8),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ]))
        story.append(KeepTogether([table, Spacer(1, 0.12 * inch)]))

    if hotel_ranges:
        story.append(Paragraph("Hotels", section_style))
        for stay in hotel_ranges:
            hotel_item = stay["hotel"]
            stay_label = day_range_label(int(stay["start_day"]), int(stay["end_day"]))
            hotel_lines = [f"Recommended stay: {escape(stay_label)}"]
            if hotel_item.get("estimated_price_per_night_usd") or hotel_item.get("estimated_total_price_usd"):
                hotel_lines.append(
                    f"Expected price: {escape(str(hotel_item.get('estimated_price_per_night_usd', 'Not available')))} | "
                    f"{escape(str(hotel_item.get('estimated_total_price_usd', 'Not available')))}"
                )
            if hotel_item.get("review_label"):
                hotel_lines.append(f"Reviews: {escape(str(hotel_item.get('review_label')))}")
            if hotel_item.get("distance_from_city_centre"):
                hotel_lines.append(f"Distance: {escape(str(hotel_item.get('distance_from_city_centre')))}")
            add_route_card(hotel_item, hotel_lines, "hotel")
        story.append(Spacer(1, 0.03 * inch))

    previous_hotel_key = None
    for day in route.get("days", []) or []:
        day_label = escape(str(day.get("label") or f"Day {day.get('day_number', '')}"))
        date = "" if trip_uses_flexible_dates() else escape(str(day.get("date", "")))
        heading = f"{day_label}" + (f" — {date}" if date else "")
        story.append(Paragraph(heading, section_style))

        hotel = day.get("hotel") or {}
        hotel_key = str(hotel.get("id") or hotel.get("name") or "").strip()
        hotel_name = str(hotel.get("name") or "").strip()
        if previous_hotel_key and hotel_key and hotel_key != previous_hotel_key and hotel_name:
            story.append(Paragraph(f"<b>Hotel change:</b> move to {escape(hotel_name)} for this part of the trip.", body_style))
            story.append(Spacer(1, 0.05 * inch))
        if hotel_key:
            previous_hotel_key = hotel_key

        for slot in day.get("slots", []) or []:
            name = str(slot.get("name") or "").strip()
            if not name or "tbd" in name.lower() or "explore locally" in name.lower():
                continue

            item = route_slot_to_pdf_item(slot, saved_lookup, destination_raw)
            lines: List[str] = []

            time_str = escape(str(slot.get("time", "")))
            if time_str:
                lines.append(f"Time: {time_str}")

            desc = escape(route_slot_sentence(slot, item))
            if desc:
                lines.append(desc)

            address = escape(str(item.get("address") or slot.get("address") or ""))
            if address:
                lines.append(f"Address: {address}")

            if slot.get("type") == "restaurant":
                if item.get("price"):
                    lines.append(f"Avg. per person: {escape(str(item.get('price')))}")
                if item.get("review_label"):
                    lines.append(f"Reviews: {escape(str(item.get('review_label')))}")
            elif slot.get("type") == "activity":
                if item.get("price"):
                    lines.append(f"Expected activity cost: {escape(str(item.get('price')))}")
                if item.get("review_label"):
                    lines.append(f"Reviews: {escape(str(item.get('review_label')))}")
            else:
                if item.get("price"):
                    lines.append(f"Price: {escape(str(item.get('price')))}")
                if item.get("review_label"):
                    lines.append(f"Reviews: {escape(str(item.get('review_label')))}")

            transport = escape(str(slot.get("transport_to_next", "")))
            if transport:
                lines.append(f"Next leg: {transport}")

            is_added_suggestion = bool(slot.get("suggested")) or find_saved_item_for_route_slot(slot, saved_lookup) is None
            add_route_card(item, lines, str(slot.get("type") or ""), is_added_suggestion)

    doc.build(story)
    return buffer.getvalue()


def hotel_to_itinerary_entry(hotel: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "hotel_id": hotel.get("hotel_id"),
        "name": hotel.get("title"),
        "estimated_price_per_night_usd": hotel.get("estimated_nightly_price_label"),
        "estimated_total_price_usd": hotel.get("estimated_total_price_label"),
        "review_rating": hotel.get("rating"),
        "review_label": hotel.get("review_label"),
        "town": hotel.get("location_label"),
        "distance_from_city_centre": hotel.get("distance_from_center_label"),
        "website": hotel.get("website"),
        "google_maps_uri": hotel.get("google_maps_uri"),
        "address": hotel.get("address"),
        "latitude": hotel.get("latitude"),
        "longitude": hotel.get("longitude"),
        "image_urls": hotel.get("image_urls", []),
        "sources": hotel.get("sources", []),
        "reason": hotel.get("llm_reason") or hotel.get("rule_reason"),
    }


def add_hotel_to_itinerary(hotel: Dict[str, Any]) -> None:
    entry = hotel_to_itinerary_entry(hotel)
    hotel_id = entry["hotel_id"]
    st.session_state.itinerary.setdefault("accommodation", {})[hotel_id] = entry
    if hotel_id not in st.session_state.saved_hotel_ids:
        st.session_state.saved_hotel_ids.append(hotel_id)
    invalidate_downloads()


def remove_hotel_from_itinerary(hotel_id: str) -> None:
    st.session_state.itinerary.setdefault("accommodation", {}).pop(hotel_id, None)
    st.session_state.saved_hotel_ids = [hid for hid in st.session_state.saved_hotel_ids if hid != hotel_id]
    invalidate_downloads()


def restaurant_to_itinerary_entry(item: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "restaurant_id": item.get("restaurant_id"),
        "name": item.get("title"),
        "review_rating": item.get("rating"),
        "review_label": item.get("review_label"),
        "spot_type": item.get("spot_type"),
        "price": item.get("price_label"),
        "town": item.get("town"),
        "website": item.get("website"),
        "google_maps_uri": item.get("google_maps_uri"),
        "address": item.get("address"),
        "latitude": item.get("latitude"),
        "longitude": item.get("longitude"),
        "image_urls": item.get("image_urls", []),
        "sources": item.get("sources", []),
        "reason": item.get("reason"),
    }


def add_restaurant_to_itinerary(item: Dict[str, Any]) -> None:
    entry = restaurant_to_itinerary_entry(item)
    item_id = entry["restaurant_id"]
    st.session_state.itinerary.setdefault("restaurants", {})[item_id] = entry
    if item_id not in st.session_state.saved_restaurant_ids:
        st.session_state.saved_restaurant_ids.append(item_id)
    invalidate_downloads()


def remove_restaurant_from_itinerary(item_id: str) -> None:
    st.session_state.itinerary.setdefault("restaurants", {}).pop(item_id, None)
    st.session_state.saved_restaurant_ids = [rid for rid in st.session_state.saved_restaurant_ids if rid != item_id]
    invalidate_downloads()


def activity_to_itinerary_entry(item: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "activity_id": item.get("activity_id"),
        "name": item.get("title"),
        "type": item.get("activity_type"),
        "effort": item.get("effort"),
        "review_rating": item.get("rating"),
        "review_label": item.get("review_label"),
        "price": item.get("price_label"),
        "activity_price_low": item.get("activity_price_low"),
        "activity_price_high": item.get("activity_price_high"),
        "activity_price_confidence": item.get("activity_price_confidence"),
        "town": item.get("town"),
        "website": item.get("website"),
        "google_maps_uri": item.get("google_maps_uri"),
        "address": item.get("address"),
        "latitude": item.get("latitude"),
        "longitude": item.get("longitude"),
        "image_urls": item.get("image_urls", []),
        "sources": item.get("sources", []),
        "reason": item.get("reason"),
    }


def add_activity_to_itinerary(item: Dict[str, Any]) -> None:
    entry = activity_to_itinerary_entry(item)
    item_id = entry["activity_id"]
    st.session_state.itinerary.setdefault("activities", {})[item_id] = entry
    if item_id not in st.session_state.saved_activity_ids:
        st.session_state.saved_activity_ids.append(item_id)
    invalidate_downloads()


def remove_activity_from_itinerary(item_id: str) -> None:
    st.session_state.itinerary.setdefault("activities", {}).pop(item_id, None)
    st.session_state.saved_activity_ids = [aid for aid in st.session_state.saved_activity_ids if aid != item_id]
    invalidate_downloads()


def select_hotel(hotel: Dict[str, Any]) -> None:
    st.session_state.selected_accommodation_id = hotel["hotel_id"]
    st.session_state.selected_accommodation = hotel


def cycle_photo(hotel_id: str, direction: int, num_images: int) -> None:
    if num_images <= 0:
        return
    current = st.session_state.hotel_photo_indices.get(hotel_id, 0)
    st.session_state.hotel_photo_indices[hotel_id] = (current + direction) % num_images


def cycle_hotel(direction: int, num_hotels: int) -> None:
    if num_hotels <= 0:
        return
    current = st.session_state.hotel_pointer
    st.session_state.hotel_pointer = (current + direction) % num_hotels


def cycle_restaurant(direction: int, num_items: int) -> None:
    if num_items <= 0:
        return
    st.session_state.restaurant_pointer = (st.session_state.restaurant_pointer + direction) % num_items


def cycle_activity(direction: int, num_items: int) -> None:
    if num_items <= 0:
        return
    st.session_state.activity_pointer = (st.session_state.activity_pointer + direction) % num_items


def cycle_restaurant_photo(item_id: str, direction: int, num_images: int) -> None:
    if num_images <= 0:
        return
    current = st.session_state.restaurant_photo_indices.get(item_id, 0)
    st.session_state.restaurant_photo_indices[item_id] = (current + direction) % num_images


def cycle_activity_photo(item_id: str, direction: int, num_images: int) -> None:
    if num_images <= 0:
        return
    current = st.session_state.activity_photo_indices.get(item_id, 0)
    st.session_state.activity_photo_indices[item_id] = (current + direction) % num_images


def render_photo_panel(images, current_idx, prev_key, next_key, on_prev, on_next) -> None:
    if images:
        current_idx = min(current_idx, len(images) - 1)
        render_fixed_image(images[current_idx], height=245)
        if len(images) > 1:
            st.markdown("<div class='tc-photo-nav-gap'></div>", unsafe_allow_html=True)
            left, right = st.columns(2)
            with left:
                if st.button("Back", key=prev_key, width="stretch"):
                    on_prev()
                    st.rerun()
            with right:
                if st.button("Next", key=next_key, width="stretch"):
                    on_next()
                    st.rerun()
    else:
        render_fixed_image(None, height=245)


def render_listing_card(kind: str, item: Dict[str, Any]) -> None:
    if kind == "hotel":
        item_id = item["hotel_id"]
        saved = item_id in st.session_state.itinerary.get("accommodation", {})
        images = item.get("image_urls", [])[:5]
        photo_index = st.session_state.hotel_photo_indices.get(item_id, 0)
        prev_key, next_key = f"hotel_prev_photo_{item_id}", f"hotel_next_photo_{item_id}"
        on_prev = lambda: cycle_photo(item_id, -1, len(images))
        on_next = lambda: cycle_photo(item_id, 1, len(images))
        save_key, remove_key = f"save_{item_id}", f"remove_{item_id}"
        on_save = lambda: add_hotel_to_itinerary(item)
        on_remove = lambda: remove_hotel_from_itinerary(item_id)
    elif kind == "restaurant":
        item_id = item["restaurant_id"]
        saved = item_id in st.session_state.itinerary.get("restaurants", {})
        images = item.get("image_urls", [])[:5]
        photo_index = st.session_state.restaurant_photo_indices.get(item_id, 0)
        prev_key, next_key = f"rest_prev_photo_{item_id}", f"rest_next_photo_{item_id}"
        on_prev = lambda: cycle_restaurant_photo(item_id, -1, len(images))
        on_next = lambda: cycle_restaurant_photo(item_id, 1, len(images))
        save_key, remove_key = f"save_rest_{item_id}", f"remove_rest_{item_id}"
        on_save = lambda: add_restaurant_to_itinerary(item)
        on_remove = lambda: remove_restaurant_from_itinerary(item_id)
    else:
        item_id = item["activity_id"]
        saved = item_id in st.session_state.itinerary.get("activities", {})
        images = item.get("image_urls", [])[:5]
        photo_index = st.session_state.activity_photo_indices.get(item_id, 0)
        prev_key, next_key = f"act_prev_photo_{item_id}", f"act_next_photo_{item_id}"
        on_prev = lambda: cycle_activity_photo(item_id, -1, len(images))
        on_next = lambda: cycle_activity_photo(item_id, 1, len(images))
        save_key, remove_key = f"save_activity_{item_id}", f"remove_activity_{item_id}"
        on_save = lambda: add_activity_to_itinerary(item)
        on_remove = lambda: remove_activity_from_itinerary(item_id)

    with st.container(border=True):
        image_col, info_col = st.columns([1.15, 2.1], vertical_alignment="top")
        with image_col:
            render_photo_panel(images, photo_index, prev_key, next_key, on_prev, on_next)

        with info_col:
            render_item_title_with_reason(kind, item, "Option")

            if kind == "hotel":
                render_labeled_value("Estimated price per night", item.get("estimated_nightly_price_label"))
                render_labeled_value("Estimated total price", item.get("estimated_total_price_label"))
                render_labeled_value("Reviews", item.get("review_label"))
                render_labeled_value("Distance from city centre", item.get("distance_from_center_label"))
                link_label = "Open hotel website"
            elif kind == "restaurant":
                render_labeled_value("Reviews", item.get("review_label"))
                render_labeled_value("Spot type", item.get("spot_type"))
                render_labeled_value("Avg. per person", item.get("price_label"))
                render_hotel_distance_labels(item)
                link_label = "Open restaurant website"
            else:
                render_labeled_value("Reviews", item.get("review_label"))
                render_labeled_value("Type", item.get("activity_type"))
                if item.get("price_label"):
                    render_labeled_value("Expected activity cost", item.get("price_label"))
                render_hotel_distance_labels(item)
                link_label = "Open activity website"

            if item.get("website"):
                st.markdown(f"**Website:** [{link_label}]({item['website']})")
            else:
                st.write("**Website:** Not available")

            if not saved:
                if st.button("Add to itinerary", key=save_key, width="stretch"):
                    on_save()
                    st.rerun()
            else:
                if st.button("Remove from itinerary", key=remove_key, width="stretch"):
                    on_remove()
                    st.rerun()


def render_show_more(count_key: str, total_items: int, button_key: str, label: str) -> None:
    visible_count = int(st.session_state.get(count_key, CATEGORY_INITIAL_VISIBLE))
    if visible_count < total_items:
        if st.button(label, key=button_key, width="stretch"):
            st.session_state[count_key] = min(visible_count + CATEGORY_SHOW_MORE_STEP, total_items)
            st.rerun()




def render_surprise_destination_label() -> None:
    if not is_surprise_destination(st.session_state.core_answers.get("destination_mode")):
        return
    destination_used = destination_for_feedback()
    st.markdown(f"**Recommended location:** {destination_used}")


def render_surprise_destination_button(context_key: str, width: str = "stretch") -> None:
    if not is_surprise_destination(st.session_state.core_answers.get("destination_mode")):
        return

    if st.button("Different location", key=f"surprise_again_{context_key}", width=width):
        confirm_surprise_location_reset()
        st.rerun()


    if st.session_state.get("confirm_surprise_location_reset"):
        render_surprise_location_warning_dialog()


def render_surprise_destination_controls(context_key: str, show_button: bool = True, show_label: bool = True) -> None:
    if not is_surprise_destination(st.session_state.core_answers.get("destination_mode")):
        return

    if show_label and show_button:
        left, right = st.columns([3.4, 1], vertical_alignment="center")
        with left:
            render_surprise_destination_label()
        with right:
            render_surprise_destination_button(context_key, width="stretch")
        return

    if show_label:
        render_surprise_destination_label()
    if show_button:
        render_surprise_destination_button(context_key)
    elif st.session_state.get("confirm_surprise_location_reset"):
        render_surprise_location_warning_dialog()


def reset_generated_options_for_new_destination() -> None:
    st.session_state.accommodation_options = []
    st.session_state.accommodation_loaded = False
    st.session_state.accommodation_error = None
    st.session_state.restaurant_options = []
    st.session_state.restaurant_loaded = False
    st.session_state.restaurant_error = None
    st.session_state.activity_options = []
    st.session_state.activity_loaded = False
    st.session_state.activity_error = None
    st.session_state.hotel_photo_indices = {}
    st.session_state.restaurant_photo_indices = {}
    st.session_state.activity_photo_indices = {}
    st.session_state.itinerary = {"accommodation": {}, "restaurants": {}, "activities": {}}
    st.session_state.saved_hotel_ids = []
    st.session_state.saved_restaurant_ids = []
    st.session_state.saved_activity_ids = []
    st.session_state.visible_hotel_count = CATEGORY_INITIAL_VISIBLE
    st.session_state.visible_restaurant_count = CATEGORY_INITIAL_VISIBLE
    st.session_state.visible_activity_count = CATEGORY_INITIAL_VISIBLE
    st.session_state.confirm_surprise_location_reset = False
    invalidate_downloads()


def surprise_with_different_location() -> None:
    preferences = current_question_evidence()
    candidates = compute_destination_candidates(preferences, top_n=8)
    current_destination = destination_for_feedback()
    alternatives = [c for c in candidates if c.lower() != current_destination.lower()]
    if not alternatives:
        alternatives = [c for c in candidates if c]
    rng = random.Random(f"surprise-alt-{current_destination}-{len(st.session_state.get('saved_hotel_ids', []))}-{dt.datetime.now().isoformat()}")
    chosen = rng.choice(alternatives) if alternatives else "Barcelona"
    st.session_state.trip_brief["destination_text"] = ""
    st.session_state.trip_brief["suggested_destination"] = chosen
    st.session_state.trip_brief["destination_candidates"] = candidates
    st.session_state.core_answers["destination_mode"] = "Surprise me"
    reset_generated_options_for_new_destination()
    st.session_state.phase = "accommodation"
    request_scroll_to_top()


def confirm_surprise_location_reset() -> None:
    st.session_state.confirm_surprise_location_reset = True


def cancel_surprise_location_reset() -> None:
    st.session_state.confirm_surprise_location_reset = False


def render_surprise_location_warning_body() -> None:
    st.info(
        "**Your survey answers will be saved.** Generating a new destination will reset your "
        "selected hotels, restaurants, activities, generated itinerary, and downloaded PDFs — "
        "everything else you've entered will be kept."
    )
    # Wrapper class targets the Continue button below for a high-contrast, readable style.
    st.markdown('<div class="tc-confirm-continue">', unsafe_allow_html=True)
    c1, c2 = st.columns(2)
    with c1:
        if st.button("Cancel", key="cancel_surprise_location_reset", width="stretch"):
            cancel_surprise_location_reset()
            st.rerun()
    with c2:
        if st.button("Continue", key="confirm_surprise_location_reset_continue", type="primary", width="stretch"):
            surprise_with_different_location()
            st.rerun()
    st.markdown('</div>', unsafe_allow_html=True)


if hasattr(st, "dialog"):
    @st.dialog("Start a new surprise destination?")
    def render_surprise_location_warning_dialog() -> None:
        render_surprise_location_warning_body()
else:
    def render_surprise_location_warning_dialog() -> None:
        render_surprise_location_warning_body()


def render_progress(progress_value: float) -> None:
    progress_value = max(0.0, min(1.0, float(progress_value)))
    st.progress(progress_value)
    st.caption(f"{round(progress_value * 100)}% complete")


# =========================================================
# Header
# =========================================================
if st.session_state.phase != "landing":
    st.title("Travel Concierge")
run_scroll_to_top_if_needed()



# =========================================================
# Welcome and saved preference memory
# =========================================================
if st.session_state.phase == "landing":
    st.markdown(
        """
        <div class='tc-landing-wrap'>
            <div class='tc-landing-card'>
                <div class='tc-landing-title'>Travel Concierge</div>
                <div class='tc-landing-subtitle'>Plan stays, restaurants, and routes around the way you actually travel.</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    if st.button("Click here to begin", key="landing_begin", width="stretch"):
        st.session_state.phase = "welcome"
        st.rerun()

elif st.session_state.phase == "welcome":
    st.subheader("Welcome")
    st.write("Enter your name to reuse a saved travel preference, or create a new one.")
    col1, col2 = st.columns(2)
    with col1:
        first_name = st.text_input("First name", value=st.session_state.memory_first_name, key="welcome_first_name")
    with col2:
        last_name = st.text_input("Last name", value=st.session_state.memory_last_name, key="welcome_last_name")

    if st.button("Continue", key="welcome_continue", width="stretch"):
        if not first_name.strip() or not last_name.strip():
            st.warning("Please enter both your first name and last name.")
        else:
            st.session_state.memory_first_name = first_name.strip()
            st.session_state.memory_last_name = last_name.strip()
            refresh_memory_profiles()
            st.session_state.phase = "profile_select"
            st.rerun()

    if st.session_state.memory_error:
        st.caption(f"Memory setup note: {st.session_state.memory_error}")


elif st.session_state.phase == "profile_select":
    profiles = st.session_state.memory_profiles or []

    if st.session_state.memory_error:
        st.warning(st.session_state.memory_error)

    def _saved_when_label(profile_dict):
        ts = (profile_dict.get("updated_at") or profile_dict.get("created_at") or "").strip()
        if not ts:
            return "Saved"
        try:
            from datetime import datetime, timezone
            dt_obj = datetime.fromisoformat(ts.replace("Z", "+00:00"))
            now = datetime.now(timezone.utc)
            secs = (now - dt_obj).total_seconds()
            if secs < 60: return "Saved just now"
            if secs < 3600: return f"Saved {int(secs // 60)} min ago"
            if secs < 86400: return f"Saved {int(secs // 3600)}h ago"
            if secs < 86400 * 7: return f"Saved {int(secs // 86400)}d ago"
            return f"Saved {dt_obj.strftime('%b %d, %Y')}"
        except Exception:
            return "Saved"

    def _profile_meta(profile_dict):
        core = profile_dict.get("core_answers") or {}
        adaptive = profile_dict.get("adaptive_answers") or {}
        prefs = {**core, **adaptive}
        goal = prefs.get("main_goal") or ""
        budget = prefs.get("budget") or ""
        accommodation = prefs.get("accommodation_type") or ""
        food = prefs.get("food_interest") or ""
        style = prefs.get("trip_style") or ""

        eyebrow = goal.upper() if goal else "TRAVEL PROFILE"
        title_map = {
            "Culture": "The Cultural Traveller",
            "Adventure": "The Adventurer",
            "Nature": "The Nature Seeker",
            "Relaxation": "The Restorative Trip",
            "Sports": "The Active Traveller",
        }
        title = title_map.get(goal, "Travel Profile")
        summary = build_profile_summary_from_answers(core, adaptive) or "A flexible travel profile."

        details = []
        if budget:
            bw = _budget_word(budget)
            details.append(("Budget", f"{bw} ({budget})" if bw else budget))
        if accommodation:
            details.append(("Stays", accommodation))
        if food:
            details.append(("Food", food))
        if style:
            details.append(("Style", style))
        return eyebrow, title, summary, details

    st.markdown(
        f"""
        <div class='tc-pref-intro'>
            <div class='tc-pref-intro-title'>Welcome back, {escape(st.session_state.memory_first_name)}.</div>
            <p class='tc-pref-intro-subtitle'>Continue with a saved travel profile, or start fresh &mdash; your previous answers stay safely on file.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if profiles:
        for profile in profiles:
            eyebrow, title, summary, details = _profile_meta(profile)
            saved_label = _saved_when_label(profile)
            details_html = "".join(
                f"<div class='tc-pref-detail'>"
                f"<span class='tc-pref-detail-label'>{escape(label)}</span>"
                f"<span class='tc-pref-detail-value'>{escape(str(val))}</span>"
                f"</div>"
                for label, val in details
            )
            with st.container(border=True):
                st.markdown(
                    f"""
                    <div class='tc-pref-card'>
                        <div class='tc-pref-row-top'>
                            <div class='tc-pref-row-top-left'>
                                <div class='tc-pref-eyebrow'>{escape(eyebrow)}</div>
                                <div class='tc-pref-title'>{escape(title)}</div>
                                <p class='tc-pref-summary'>{escape(summary)}</p>
                            </div>
                            <div class='tc-pref-saved-pill'>{escape(saved_label)}</div>
                        </div>
                        <div class='tc-pref-divider'></div>
                        <div class='tc-pref-details'>{details_html}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
                st.markdown("<div style='height:0.85rem;'></div>", unsafe_allow_html=True)
                c1, c2 = st.columns([3, 1])
                with c1:
                    if st.button("Continue with this profile", key=f"use_profile_{profile['profile_id']}", type="primary", width="stretch"):
                        loaded = load_profile(profile["profile_id"])
                        if loaded:
                            use_saved_preference_profile(loaded)
                            st.rerun()
                        else:
                            st.warning("I could not reload that profile. Please refresh and try again.")
                with c2:
                    if st.button("Remove", key=f"delete_profile_{profile['profile_id']}", width="stretch"):
                        try:
                            delete_profile(profile["profile_id"])
                            refresh_memory_profiles()
                            st.rerun()
                        except GoogleSheetsMemoryError as e:
                            st.warning(str(e))
    else:
        st.markdown(
            "<div class='tc-pref-empty'>No saved profiles yet for this name. "
            "Start a new one to set your travel preferences.</div>",
            unsafe_allow_html=True,
        )

    st.markdown("<div class='tc-pref-divider-text'>Or</div>", unsafe_allow_html=True)
    c1, c2 = st.columns(2)
    with c1:
        if st.button("Create a new profile", key="create_new_preference", type="primary", width="stretch"):
            start_new_preference_profile()
            st.rerun()
    with c2:
        if st.button("← Change name", key="change_memory_name", width="stretch"):
            st.session_state.phase = "welcome"
            st.rerun()



elif st.session_state.phase == "trip_details":
    step = current_trip_detail_step()
    if should_skip_trip_detail_step(step):
        advance_to_next_valid_trip_detail_step()
        st.rerun()

    progress_value = (st.session_state.trip_detail_index + 1) / len(TRIP_DETAIL_FLOW)
    render_progress(progress_value)
    st.write(step["text"])

    if step["type"] == "choice":
        options = [x["label"] for x in step["options"]]
        icons = [x["icon"] for x in step["options"]]
        selected = st.session_state.core_answers.get(step["key"])
        render_option_cards(
            f"saved_{step['key']}",
            options,
            icons,
            selected,
            on_click_fn=lambda option: answer_trip_detail_and_advance(step, option),
        )

    elif step["type"] == "destination_entry":
        destination_value = st.text_input(
            "Destination",
            value=st.session_state.trip_brief["destination_text"],
            placeholder="e.g. Tokyo, Sicily, Costa Rica",
            key="saved_destination_text_input",
        )
        if st.button("Continue", key="continue_saved_destination", width="stretch"):
            if not destination_value.strip():
                st.warning("Please enter a destination before continuing.")
            else:
                st.session_state.trip_brief["destination_text"] = destination_value.strip()
                set_core_answer("destination_confirmed", "entered")
                advance_to_next_valid_trip_detail_step()
                st.rerun()

    elif step["type"] == "dates_fixed":
        start_date = st.date_input("Start date", value=st.session_state.trip_brief["fixed_start_date"], key="saved_start_date_input")
        end_date = st.date_input("End date", value=st.session_state.trip_brief["fixed_end_date"], key="saved_end_date_input")
        if end_date < start_date:
            st.warning("End date must be on or after the start date.")
        if st.button("Continue", key="continue_saved_fixed_dates", width="stretch"):
            if end_date < start_date:
                st.warning("End date must be on or after the start date.")
            else:
                st.session_state.trip_brief["fixed_start_date"] = start_date
                st.session_state.trip_brief["fixed_end_date"] = end_date
                set_core_answer("dates_confirmed", "fixed")
                advance_to_next_valid_trip_detail_step()
                st.rerun()

    elif step["type"] == "dates_flexible":
        trip_length_days = int(
            st.number_input(
                "Trip length (days)",
                min_value=1,
                max_value=60,
                value=int(st.session_state.trip_brief["trip_length_days"]),
                step=1,
                key="saved_trip_length_days_input",
            )
        )
        if st.button("Continue", key="continue_saved_flexible_dates", width="stretch"):
            st.session_state.trip_brief["trip_length_days"] = trip_length_days
            set_core_answer("dates_confirmed", "flexible")
            advance_to_next_valid_trip_detail_step()
            st.rerun()

    if st.session_state.trip_detail_index > 0:
        if st.button("← Back", key="back_saved_trip_details"):
            move_to_previous_valid_trip_detail_step()
            st.rerun()
    else:
        if st.button("← Back", key="back_saved_trip_to_profiles"):
            st.session_state.phase = "profile_select"
            st.rerun()


# =========================================================
# Core Questions
# =========================================================
elif st.session_state.phase == "core":
    step = current_core_step()
    if should_skip_step(step):
        go_next()
        st.rerun()

    total_steps = len(CORE_FLOW) + PRE_FEEDBACK_ADAPTIVE + 3 + POST_FEEDBACK_ADAPTIVE + 2
    progress_value = (st.session_state.core_index + 1) / total_steps
    render_progress(progress_value)
    st.write(step["text"])

    if step["type"] == "choice":
        options = [x["label"] for x in step["options"]]
        icons = [x["icon"] for x in step["options"]]
        selected = st.session_state.core_answers.get(step["key"])
        render_option_cards(step["key"], options, icons, selected, on_click_fn=lambda option: answer_core_and_advance(step, option))

    elif step["type"] == "destination_entry":
        destination_value = st.text_input(
            "Destination",
            value=st.session_state.trip_brief["destination_text"],
            placeholder="e.g. Tokyo, Sicily, Costa Rica",
            key="destination_text_input",
        )
        if st.button("Continue", key="continue_destination"):
            if not destination_value.strip():
                st.warning("Please enter a destination before continuing.")
            else:
                st.session_state.trip_brief["destination_text"] = destination_value.strip()
                set_core_answer("destination_confirmed", "entered")
                go_next()
                st.rerun()

    elif step["type"] == "dates_fixed":
        start_date = st.date_input("Start date", value=st.session_state.trip_brief["fixed_start_date"], key="start_date_input")
        end_date = st.date_input("End date", value=st.session_state.trip_brief["fixed_end_date"], key="end_date_input")
        if end_date < start_date:
            st.warning("End date must be on or after the start date.")
        if st.button("Continue", key="continue_fixed_dates"):
            if end_date < start_date:
                st.warning("End date must be on or after the start date.")
            else:
                st.session_state.trip_brief["fixed_start_date"] = start_date
                st.session_state.trip_brief["fixed_end_date"] = end_date
                set_core_answer("dates_confirmed", "fixed")
                go_next()
                st.rerun()

    elif step["type"] == "dates_flexible":
        trip_length_days = int(
            st.number_input(
                "Trip length (days)",
                min_value=1,
                max_value=60,
                value=int(st.session_state.trip_brief["trip_length_days"]),
                step=1,
                key="trip_length_days_input",
            )
        )
        if st.button("Continue", key="continue_flexible_dates"):
            st.session_state.trip_brief["trip_length_days"] = trip_length_days
            set_core_answer("dates_confirmed", "flexible")
            go_next()
            st.rerun()

    if st.session_state.core_index > 0 and st.button("← Back", key="back_core"):
        go_back()
        st.rerun()


# =========================================================
# First Adaptive Round
# =========================================================
elif st.session_state.phase == "adaptive_1":
    current_key = ensure_current_adaptive_question(PRE_FEEDBACK_ADAPTIVE)
    if current_key is None:
        st.session_state.phase = "feedback"
        st.rerun()

    q = next(x for x in ADDITIONAL_QUESTIONS if x["key"] == current_key)
    total_steps = len(CORE_FLOW) + PRE_FEEDBACK_ADAPTIVE + 3 + POST_FEEDBACK_ADAPTIVE + 2
    progress_value = (len(CORE_FLOW) + st.session_state.adaptive_index + 1) / total_steps
    render_progress(progress_value)
    st.write(q["text"])

    selected = st.session_state.adaptive_answers.get(current_key)
    render_option_cards(current_key, q["options"], q["icons"], selected, on_click_fn=lambda option: answer_adaptive_and_advance(current_key, option))

    if st.button("← Back", key="back_adaptive_1"):
        go_back()
        st.rerun()


# =========================================================
# Feedback cards
# =========================================================
elif st.session_state.phase == "feedback":
    load_feedback_cards()
    destination_used = destination_for_feedback()
    if is_surprise_destination(st.session_state.core_answers.get("destination_mode")):
        st.info(f"Suggested destination used for recommendations: {destination_used}")
        candidates = st.session_state.trip_brief.get("destination_candidates", [])
        if candidates:
            st.caption("Other strong matches from your current answers:")
            st.write(", ".join(candidates))

    if not st.session_state.feedback_cards:
        st.error("No feedback cards available.")
    else:
        card = st.session_state.feedback_cards[st.session_state.feedback_pointer]
        total_steps = len(CORE_FLOW) + PRE_FEEDBACK_ADAPTIVE + 3 + POST_FEEDBACK_ADAPTIVE + 2
        progress_value = (len(CORE_FLOW) + PRE_FEEDBACK_ADAPTIVE + st.session_state.feedback_pointer + 1) / total_steps
        render_progress(progress_value)
        st.subheader(f"Feedback Option {st.session_state.feedback_pointer + 1} of {len(st.session_state.feedback_cards)}")
        with st.container(border=True):
            st.markdown(f"### {card['title']}")
            st.write(card["description"])
            if "source" in card:
                st.caption(f"Source: {card['source']}")
            display_image_gallery(card.get("image_urls", []))
        if st.session_state.feedback_error:
            st.caption(f"Fallback note: {st.session_state.feedback_error}")

        c1, c2, c3, c4 = st.columns([1, 1, 1, 2])
        with c1:
            if st.button("👍 Like", key=f"like_{card['id']}"):
                save_feedback(card, "like")
                go_next()
                st.rerun()
        with c2:
            if st.button("👎 Dislike", key=f"dislike_{card['id']}"):
                save_feedback(card, "dislike")
                go_next()
                st.rerun()
        with c3:
            if st.button("⏭️ Skip", key=f"skip_{card['id']}"):
                save_feedback(card, "skip")
                go_next()
                st.rerun()
        with c4:
            if st.button("← Back", key="back_feedback"):
                go_back()
                st.rerun()


# =========================================================
# Second Adaptive Round
# =========================================================
elif st.session_state.phase == "adaptive_2":
    current_key = ensure_current_adaptive_question(POST_FEEDBACK_ADAPTIVE)
    if current_key is None:
        st.session_state.phase = "pre_output"
        st.rerun()

    q = next(x for x in ADDITIONAL_QUESTIONS if x["key"] == current_key)
    total_steps = len(CORE_FLOW) + PRE_FEEDBACK_ADAPTIVE + 3 + POST_FEEDBACK_ADAPTIVE + 2
    progress_value = (len(CORE_FLOW) + PRE_FEEDBACK_ADAPTIVE + 3 + st.session_state.adaptive_index + 1) / total_steps
    render_progress(progress_value)
    st.write(q["text"])

    selected = st.session_state.adaptive_answers.get(current_key)
    render_option_cards(current_key, q["options"], q["icons"], selected, on_click_fn=lambda option: answer_adaptive_and_advance(current_key, option))

    if st.button("← Back", key="back_adaptive_2"):
        go_back()
        st.rerun()


# =========================================================
# Prompt bar handoff screen
# =========================================================
elif st.session_state.phase == "pre_output":
    attempt_auto_save_memory_profile()
    total_steps = len(CORE_FLOW) + PRE_FEEDBACK_ADAPTIVE + 3 + POST_FEEDBACK_ADAPTIVE + 2
    progress_value = (len(CORE_FLOW) + PRE_FEEDBACK_ADAPTIVE + 3 + POST_FEEDBACK_ADAPTIVE + 1) / total_steps
    render_progress(progress_value)
    if st.session_state.memory_error:
        st.caption(f"Memory setup note: {st.session_state.memory_error}")

    st.session_state.user_extra_prompt = st.text_area(
        "Anything else you want me to consider?",
        value=st.session_state.user_extra_prompt,
        placeholder="e.g. walkable area, quiet streets, one special hotel, close to museums, avoid tourist traps",
        height=120,
        key="extra_preferences_input",
    )

    c1, c2 = st.columns([1, 1])
    with c1:
        if st.button("← Back", key="back_pre_output"):
            go_back()
            st.rerun()
    with c2:
        if st.button("Next", key="continue_pre_output"):
            go_next()
            st.rerun()


# =========================================================
# Accommodation comparison
# =========================================================
elif st.session_state.phase == "accommodation":
    load_accommodation_options()
    total_steps = len(CORE_FLOW) + PRE_FEEDBACK_ADAPTIVE + 3 + POST_FEEDBACK_ADAPTIVE + 2
    progress_value = (total_steps - 1) / total_steps
    render_progress(progress_value)
    st.subheader("Accommodation options")
    render_surprise_destination_controls("accommodation")

    destination_used = destination_for_feedback()
    st.caption(f"Showing hotels for {destination_used}")
    if st.session_state.user_extra_prompt.strip():
        st.caption(f"Extra instructions: {st.session_state.user_extra_prompt}")
    if st.session_state.accommodation_error:
        st.warning(st.session_state.accommodation_error)

    hotels = st.session_state.accommodation_options
    if st.session_state.accommodation_error:
        st.error(f"Accommodation loading failed: {st.session_state.accommodation_error}")
    elif not hotels:
        st.error("No hotel options were returned for this destination. Try a broader destination or remove extra prompt constraints.")
    else:
        st.caption(f"Hotels saved to itinerary: {len(st.session_state.itinerary.get('accommodation', {}))}")
        visible_count = min(st.session_state.visible_hotel_count, len(hotels))
        for hotel in hotels[:visible_count]:
            render_listing_card("hotel", hotel)
            st.write("")
        render_show_more("visible_hotel_count", len(hotels), "show_more_hotels", "Show more hotels")

        c1, c2 = st.columns([1, 1])
        with c1:
            if st.button("← Back", key="back_accommodation"):
                go_back()
                st.rerun()
        with c2:
            can_continue = len(st.session_state.itinerary.get("accommodation", {})) > 0
            if st.button("Continue", key="continue_accommodation", disabled=not can_continue):
                go_next()
                st.rerun()


# =========================================================
# Restaurants
# =========================================================
elif st.session_state.phase == "restaurants":
    load_restaurant_options()
    st.subheader("Restaurant options")
    render_surprise_destination_controls("restaurants", show_button=False, show_label=False)
    destination_used = destination_for_feedback()
    st.caption(f"Showing restaurants for {destination_used}")
    if st.session_state.user_extra_prompt.strip():
        st.caption(f"Trip-wide preferences: {st.session_state.user_extra_prompt}")
    if st.session_state.restaurant_error:
        st.warning(st.session_state.restaurant_error)

    items = st.session_state.restaurant_options
    if not items:
        st.error("No restaurant options were returned for this destination.")
    else:
        st.caption(f"Restaurants saved to itinerary: {len(st.session_state.itinerary.get('restaurants', {}))}")
        visible_count = min(st.session_state.visible_restaurant_count, len(items))
        for item in items[:visible_count]:
            render_listing_card("restaurant", item)
            st.write("")
        render_show_more("visible_restaurant_count", len(items), "show_more_restaurants", "Show more restaurants")

        c1, c2 = st.columns([1, 1])
        with c1:
            if st.button("← Back", key="back_restaurants"):
                go_back()
                st.rerun()
        with c2:
            if st.button("Continue", key="continue_restaurants"):
                go_next()
                st.rerun()


# =========================================================
# Activities
# =========================================================
elif st.session_state.phase == "activities":
    load_activity_options()
    st.subheader("Activity options")
    render_surprise_destination_controls("activities", show_button=False, show_label=False)
    destination_used = destination_for_feedback()
    st.caption(f"Showing activities for {destination_used}")
    if st.session_state.user_extra_prompt.strip():
        st.caption(f"Trip-wide preferences: {st.session_state.user_extra_prompt}")
    if st.session_state.activity_error:
        st.warning(st.session_state.activity_error)

    items = st.session_state.activity_options
    if not items:
        st.error("No activity options were returned for this destination.")
    else:
        st.caption(f"Activities saved to itinerary: {len(st.session_state.itinerary.get('activities', {}))}")
        visible_count = min(st.session_state.visible_activity_count, len(items))
        for item in items[:visible_count]:
            render_listing_card("activity", item)
            st.write("")
        render_show_more("visible_activity_count", len(items), "show_more_activities", "Show more activities")

        c1, c2 = st.columns([1, 1])
        with c1:
            if st.button("← Back", key="back_activities"):
                go_back()
                st.rerun()
        with c2:
            if st.button("Continue", key="continue_activities"):
                go_next()
                st.rerun()


# =========================================================
# Summary
# =========================================================
elif st.session_state.phase == "summary":
    destination_used = destination_for_feedback()
    st.markdown(
        f"""
        <div class='tc-hero-city'>
            <div class='tc-hero-city-label'>Your trip</div>
            <div class='tc-hero-city-name'>{escape(destination_used)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    costs = calculate_expected_total_cost()
    itinerary = st.session_state.itinerary or {}
    keywords = build_buzzwords()

    render_buzzword_tags(keywords)

    c1, c2, c3 = st.columns(3)
    with c1:
        st.metric("Expected total cost", money_label(costs["grand_total"]))
    with c2:
        st.metric("Saved items", sum(len(itinerary.get(k, {})) for k in ["accommodation", "restaurants", "activities"]))
    with c3:
        st.metric("Trip length", f"{get_trip_days()} days")

    download_col1, download_col2 = st.columns(2)
    with download_col1:
        render_day_by_day_itinerary_download()
    with download_col2:
        render_saved_choices_pdf_download()

    st.caption(
        f"Estimated total includes one saved hotel per night, restaurant estimates, and activity cost estimates. "
        f"Activity costs use provider pricing where available, otherwise conservative category-based estimates."
    )
    st.markdown("---")

    accommodation_items = list((itinerary.get("accommodation", {}) or {}).values())
    restaurant_items = list((itinerary.get("restaurants", {}) or {}).values())
    activity_items = list((itinerary.get("activities", {}) or {}).values())

    def render_summary_card(kind: str, item: Dict[str, Any], fallback: str, fields: List[tuple]) -> None:
        with st.container(border=True):
            cols = st.columns([1, 3])
            with cols[0]:
                image_urls = item.get("image_urls", []) or []
                render_fixed_image(image_urls[0] if image_urls else None, height=155, summary=True)
            with cols[1]:
                render_item_title_with_reason(kind, item, fallback, summary=True)
                for label, value_key, fallback_text in fields:
                    render_labeled_value(label, item.get(value_key), fallback_text)

                website = item.get("website")
                maps = item.get("google_maps_uri")
                link_parts = []
                if website:
                    link_parts.append(f"<a href='{escape(str(website), {'\"': '&quot;'})}' target='_blank'>Website</a>")
                if maps:
                    link_parts.append(f"<a href='{escape(str(maps), {'\"': '&quot;'})}' target='_blank'>Map</a>")
                if link_parts:
                    st.markdown(" · ".join(link_parts), unsafe_allow_html=True)

    st.markdown("### Hotels")
    if accommodation_items:
        for item in accommodation_items:
            render_summary_card(
                "hotel",
                item,
                "Hotel",
                [
                    ("Expected price per night", "estimated_price_per_night_usd", "Price not available"),
                    ("Shown trip estimate", "estimated_total_price_usd", "Total not available"),
                    ("Location", "town", "Location not available"),
                    ("Reviews", "review_label", "Reviews not available"),
                ],
            )
    else:
        st.info("No hotels saved yet.")

    st.markdown("### Restaurants")
    if restaurant_items:
        for item in restaurant_items:
            render_summary_card(
                "restaurant",
                item,
                "Restaurant",
                [
                    ("Expected price", "price", "Price not available"),
                    ("Type", "spot_type", "Type not available"),
                    ("Location", "town", "Location not available"),
                    ("Reviews", "review_label", "Reviews not available"),
                ],
            )
    else:
        st.info("No restaurants saved yet.")

    st.markdown("### Activities")
    if activity_items:
        for item in activity_items:
            render_summary_card(
                "activity",
                item,
                "Activity",
                [
                    ("Expected price", "price", "Price not available"),
                    ("Type", "type", "Type not available"),
                    ("Effort", "effort", "Effort not available"),
                    ("Location", "town", "Location not available"),
                    ("Reviews", "review_label", "Reviews not available"),
                ],
            )
    else:
        st.info("No activities saved yet.")
