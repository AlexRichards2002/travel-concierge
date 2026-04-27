# =========================================================
# Travel Concierge Latent-Profile Survey Model
# Prior + Gamma Likelihood + Posterior + Entropy Selection
# Compatible with split-screen app.py flow
# =========================================================


# =========================================================
# Step 0: Imports
# =========================================================
import math


# =========================================================
# Step 1: Define Questions
# =========================================================

CORE_QUESTIONS = [
    {
        "key": "destination_mode",
        "text": "Where are you travelling to?",
        "type": "destination",
        "options": [
            {"label": "Enter Location", "icon": "📍"},
            {"label": "Unsure, show me options", "icon": "✨"},
        ],
    },
    {
        "key": "date_mode",
        "text": "What are your dates?",
        "type": "dates",
        "options": [
            {"label": "Fixed", "icon": "🗓️"},
            {"label": "Dates are flexible", "icon": "🔄"},
        ],
    },
    {
        "key": "budget",
        "text": "What is your budget?",
        "type": "single_choice",
        "options": [
            {"label": "$", "icon": "💵"},
            {"label": "$$", "icon": "💰"},
            {"label": "$$$", "icon": "🏨"},
            {"label": "$$$$", "icon": "✨"},
        ],
    },
    {
        "key": "main_goal",
        "text": "What is the main goal of this trip?",
        "type": "single_choice",
        "options": [
            {"label": "Relaxation", "icon": "🌿"},
            {"label": "Adventure", "icon": "🥾"},
            {"label": "Culture", "icon": "🏛️"},
            {"label": "Nature", "icon": "🏞️"},
            {"label": "Sports", "icon": "⚽"},
        ],
    },
    {
        "key": "accommodation_type",
        "text": "What type of accommodation do you prefer?",
        "type": "single_choice",
        "options": [
            {"label": "Luxury hotels", "icon": "✨"},
            {"label": "Boutique hotels", "icon": "🛎️"},
            {"label": "Resorts", "icon": "🌴"},
            {"label": "Rentals", "icon": "🏠"},
            {"label": "Hostels", "icon": "🎒"},
            {"label": "No preference", "icon": "⚖️"},
        ],
    },
]

ADDITIONAL_QUESTIONS = [
    {
        "key": "party_size",
        "text": "How many people are travelling?",
        "options": ["Solo", "2 people", "3 to 4 people", "5 to 6 people", "7+ people"],
        "icons": ["🧍", "🧑‍🤝‍🧑", "👨‍👩‍👧", "👨‍👩‍👧‍👦", "👥"],
    },
    {
        "key": "children",
        "text": "Are you travelling with children?",
        "options": ["Yes", "No"],
        "icons": ["🧒", "👤"],
    },
    {
        "key": "trip_style",
        "text": "How would you describe your ideal trip style?",
        "options": [
            "Relaxed and slow-paced",
            "Cultural and exploratory",
            "Adventure and outdoors",
            "Efficient and packed",
            "Food-focused",
            "A mix",
        ],
        "icons": ["😌", "🏛️", "⛰️", "🚀", "🍽️", "⚖️"],
    },
    {
        "key": "cultural_interest",
        "text": "What kind of cultural experiences interest you most?",
        "options": [
            "Museums and galleries",
            "Historical landmarks",
            "Local neighborhoods",
            "Cultural events and festivals",
            "Not a priority",
        ],
        "icons": ["🖼️", "🏰", "🏘️", "🎭", "➖"],
    },
    {
        "key": "food_interest",
        "text": "What type of food experiences are you most interested in?",
        "options": [
            "Fine dining",
            "Local authentic restaurants",
            "Street food and casual eats",
            "Cafés and bakeries",
            "Food is not a major focus",
        ],
        "icons": ["🍷", "🍲", "🌮", "☕", "➖"],
    },
    {
        "key": "adventure_level",
        "text": "What level of adventure are you looking for?",
        "options": [
            "None",
            "Light outdoor activities",
            "Moderate adventure",
            "High adventure",
            "Nature only, no intense activity",
        ],
        "icons": ["🛋️", "🚶", "🥾", "🧗", "🌲"],
    },
    {
        "key": "landmarks",
        "text": "How important are famous landmarks to you?",
        "options": [
            "Very important, must-see",
            "Important, but not everything",
            "A mix of landmarks and hidden gems",
            "Prefer less touristy places",
            "Not important",
        ],
        "icons": ["⭐", "📍", "⚖️", "🧭", "➖"],
    },
    {
        "key": "atmosphere",
        "text": "What kind of atmosphere are you most drawn to?",
        "options": [
            "Scenic and beautiful",
            "Stylish and boutique",
            "Trendy and lively",
            "Quiet and refined",
            "Local and authentic",
        ],
        "icons": ["🌅", "🛎️", "🎉", "🕯️", "🏘️"],
    },
    {
        "key": "nightlife",
        "text": "What kind of nightlife or evening activities do you enjoy?",
        "options": [
            "None, quiet evenings",
            "Cocktail bars and lounges",
            "Live music and shows",
            "Clubs and nightlife",
            "Late cafés or relaxed spots",
        ],
        "icons": ["🌙", "🍸", "🎵", "💃", "☕"],
    },
    {
        "key": "activities_per_day",
        "text": "How many main activities per day feels ideal?",
        "options": ["1 to 2", "3 to 4", "5 to 6", "No preference", "Depends on the day"],
        "icons": ["1️⃣", "3️⃣", "5️⃣", "⚖️", "🔄"],
    },
    {
        "key": "walking_comfort",
        "text": "How comfortable are you with walking and physical activity?",
        "options": [
            "Very comfortable",
            "Moderately comfortable",
            "Prefer minimal walking",
            "Need highly accessible options",
            "Depends on the activity",
        ],
        "icons": ["🥾", "🚶", "🚕", "♿", "🔄"],
    },
    {
        "key": "planning_style",
        "text": "How planned would you like your itinerary to be?",
        "options": [
            "Fully planned",
            "Mostly planned with some flexibility",
            "Balanced",
            "Mostly spontaneous",
            "Completely spontaneous",
        ],
        "icons": ["📋", "📝", "⚖️", "✨", "🪂"],
    },
    {
        "key": "attraction_duration",
        "text": "How long do you usually like to spend at one attraction?",
        "options": [
            "Quick visit",
            "Moderate visit",
            "In-depth visit",
            "Depends on the attraction",
            "I prefer to decide on the day",
        ],
        "icons": ["⏱️", "🕒", "🔎", "🔄", "✨"],
    },
    {
        "key": "daily_density",
        "text": "What daily itinerary density do you prefer?",
        "options": ["Low", "Medium", "High", "Flexible day to day", "No preference"],
        "icons": ["🌿", "⚖️", "🚀", "🔄", "➖"],
    },
    {
        "key": "change_plans",
        "text": "How comfortable are you with changing plans during the trip?",
        "options": [
            "Not comfortable",
            "Somewhat comfortable",
            "Very flexible",
            "Depends on the reason",
            "I prefer fixed plans",
        ],
        "icons": ["🧱", "🙂", "🪂", "🔄", "📌"],
    },
    {
        "key": "accommodation_priority",
        "text": "What matters most in accommodation?",
        "options": ["Price", "Location", "Comfort", "Style or uniqueness", "A balance of all four"],
        "icons": ["💵", "📍", "🛏️", "🎨", "⚖️"],
    },
    {
        "key": "hotel_switches",
        "text": "How often are you comfortable changing hotels during the trip?",
        "options": ["Stay in one place", "Change once", "Change a few times", "Open to moving often", "No preference"],
        "icons": ["🏨", "1️⃣", "🔁", "🧳", "⚖️"],
    },
    {
        "key": "must_do",
        "text": "Are there any must-do experiences you want included?",
        "options": [
            "Food and restaurants",
            "Sightseeing and landmarks",
            "Nature and outdoor activities",
            "Shopping and entertainment",
            "Wellness and relaxation",
            "No specific must-do",
        ],
        "icons": ["🍽️", "📸", "🌲", "🛍️", "🧖", "➖"],
    },
    {
        "key": "avoid",
        "text": "Are there any things you definitely want to avoid?",
        "options": [
            "Crowds",
            "Tight schedules",
            "Physical activity",
            "Nightlife",
            "Tourist-heavy areas",
            "No strong dislikes",
        ],
        "icons": ["🚫👥", "🚫⏱️", "🚫🥾", "🚫🌃", "🚫📸", "⚖️"],
    },
]

ALL_QUESTIONS = CORE_QUESTIONS + ADDITIONAL_QUESTIONS
QUESTION_MAP = {q["key"]: q for q in ALL_QUESTIONS}
CORE_KEYS = [q["key"] for q in CORE_QUESTIONS]
ADDITIONAL_KEYS = [q["key"] for q in ADDITIONAL_QUESTIONS]


def get_option_labels(question_key):
    q = QUESTION_MAP[question_key]
    opts = q["options"]
    if isinstance(opts[0], dict):
        return [x["label"] for x in opts]
    return opts[:]


# =========================================================
# Step 1.5: Normalize app/UI keys into model keys
# =========================================================
UI_ONLY_KEYS = {
    "destination_confirmed",
    "dates_confirmed",
}

KEY_ALIASES = {
    "dates_mode": "date_mode",
}

VALUE_ALIASES = {
    "destination_mode": {
        "Yes, I know": "Enter Location",
        "No, show me options": "Unsure, show me options",
        "Surprise me": "Unsure, show me options",
        "Surprise me!": "Unsure, show me options",
        "Enter Location": "Enter Location",
        "Unsure, show me options": "Unsure, show me options",
    },
    "date_mode": {
        "Yes, fixed": "Fixed",
        "No, flexible": "Dates are flexible",
        "Fixed": "Fixed",
        "Dates are flexible": "Dates are flexible",
    },
}


def normalize_question_evidence(question_evidence):
    normalized = {}

    for key, value in (question_evidence or {}).items():
        if key in UI_ONLY_KEYS:
            continue

        mapped_key = KEY_ALIASES.get(key, key)
        mapped_value = VALUE_ALIASES.get(mapped_key, {}).get(value, value)
        normalized[mapped_key] = mapped_value

    return normalized


def normalize_key_set(keys):
    out = set()
    for key in (keys or set()):
        if key in UI_ONLY_KEYS:
            continue
        out.add(KEY_ALIASES.get(key, key))
    return out


# =========================================================
# Step 2: Encoding for latent profile x
# =========================================================
OPT_TO_IDX = {}
IDX_TO_OPT = {}

for q in CORE_QUESTIONS:
    key = q["key"]
    OPT_TO_IDX[key] = {}
    IDX_TO_OPT[key] = {}
    for i, opt in enumerate(get_option_labels(key)):
        OPT_TO_IDX[key][opt] = i
        IDX_TO_OPT[key][i] = opt


def encode_x(core_answers):
    core_answers = normalize_question_evidence(core_answers)

    x = []
    for q in CORE_QUESTIONS:
        key = q["key"]
        if key not in core_answers:
            raise Exception(f"Missing core answer for: {key}")
        val = core_answers[key]
        if val not in OPT_TO_IDX[key]:
            raise Exception(f"Invalid option '{val}' for {key}")
        x.append(OPT_TO_IDX[key][val])
    return tuple(x)


def decode_x(x):
    if len(x) != len(CORE_QUESTIONS):
        raise Exception("x has wrong length")

    out = {}
    for i, q in enumerate(CORE_QUESTIONS):
        key = q["key"]
        out[key] = IDX_TO_OPT[key][x[i]]
    return out


def class_space_size():
    size = 1
    for q in CORE_QUESTIONS:
        size *= len(get_option_labels(q["key"]))
    return size


# =========================================================
# Step 3: Naive Bayes Prior P(x)
# =========================================================
PRIORS = {
    "destination_mode": [0.75, 0.25],
    "date_mode": [0.65, 0.35],
    "budget": [0.15, 0.42, 0.28, 0.15],
    "main_goal": [0.24, 0.16, 0.22, 0.20, 0.18],
    "accommodation_type": [0.18, 0.18, 0.18, 0.22, 0.08, 0.16],
}


def validate_priors():
    for q in CORE_QUESTIONS:
        key = q["key"]
        if key not in PRIORS:
            raise Exception(f"Missing prior for question: {key}")
        probs = PRIORS[key]
        if len(probs) != len(get_option_labels(key)):
            raise Exception(
                f"Prior length mismatch for {key}: got {len(probs)}, expected {len(get_option_labels(key))}"
            )
        if any(p < 0 for p in probs):
            raise Exception(f"Negative probability in prior for: {key}")
        s = sum(probs)
        if abs(s - 1.0) > 1e-9:
            raise Exception(f"Prior for {key} sums to {s}, expected 1.0")


def prior_prob_x(x):
    prob = 1.0
    for i, q in enumerate(CORE_QUESTIONS):
        key = q["key"]
        idx = x[i]
        prob *= PRIORS[key][idx]
    return prob


# =========================================================
# Step 4: Conditional distributions for adaptive questions
# =========================================================
CHILD_BASE_PRIORS = {
    "party_size": [0.20, 0.34, 0.24, 0.14, 0.08],
    "children": [0.28, 0.72],
    "trip_style": [0.18, 0.16, 0.15, 0.12, 0.14, 0.25],
    "cultural_interest": [0.22, 0.23, 0.22, 0.15, 0.18],
    "food_interest": [0.14, 0.34, 0.20, 0.18, 0.14],
    "adventure_level": [0.18, 0.25, 0.24, 0.14, 0.19],
    "landmarks": [0.16, 0.22, 0.28, 0.22, 0.12],
    "atmosphere": [0.24, 0.15, 0.14, 0.18, 0.29],
    "nightlife": [0.24, 0.18, 0.20, 0.10, 0.28],
    "activities_per_day": [0.22, 0.34, 0.12, 0.10, 0.22],
    "walking_comfort": [0.30, 0.34, 0.24, 0.05, 0.07],
    "planning_style": [0.14, 0.24, 0.28, 0.18, 0.16],
    "attraction_duration": [0.10, 0.29, 0.18, 0.28, 0.15],
    "daily_density": [0.22, 0.32, 0.14, 0.22, 0.10],
    "change_plans": [0.14, 0.27, 0.18, 0.23, 0.18],
    "accommodation_priority": [0.20, 0.26, 0.22, 0.12, 0.20],
    "hotel_switches": [0.40, 0.28, 0.15, 0.07, 0.10],
    "must_do": [0.18, 0.24, 0.18, 0.12, 0.12, 0.16],
    "avoid": [0.18, 0.20, 0.12, 0.08, 0.18, 0.24],
}

CONDITIONAL_WEIGHTS = {
    "party_size": {
        ("accommodation_type", "Hostels"): {"Solo": 1.25, "2 people": 1.10},
        ("accommodation_type", "Rentals"): {"3 to 4 people": 1.15, "5 to 6 people": 1.10},
        ("accommodation_type", "Resorts"): {"2 people": 1.15, "3 to 4 people": 1.10},
    },
    "children": {
        ("accommodation_type", "Resorts"): {"Yes": 1.20},
        ("accommodation_type", "Hostels"): {"No": 1.20},
        ("main_goal", "Relaxation"): {"Yes": 1.05},
        ("main_goal", "Adventure"): {"No": 1.10},
    },
    "trip_style": {
        ("main_goal", "Relaxation"): {"Relaxed and slow-paced": 1.45, "Efficient and packed": 0.60},
        ("main_goal", "Culture"): {"Cultural and exploratory": 1.45, "Adventure and outdoors": 0.80},
        ("main_goal", "Adventure"): {"Adventure and outdoors": 1.50, "Relaxed and slow-paced": 0.75},
        ("main_goal", "Nature"): {"Adventure and outdoors": 1.15, "A mix": 1.10},
        ("main_goal", "Sports"): {"Efficient and packed": 1.15, "Adventure and outdoors": 1.10},
    },
    "cultural_interest": {
        ("main_goal", "Culture"): {
            "Museums and galleries": 1.35,
            "Historical landmarks": 1.35,
            "Local neighborhoods": 1.10,
            "Not a priority": 0.55,
        },
        ("main_goal", "Nature"): {"Not a priority": 1.15},
    },
    "food_interest": {
        ("budget", "$"): {
            "Street food and casual eats": 1.25,
            "Local authentic restaurants": 1.10,
            "Fine dining": 0.60,
        },
        ("budget", "$$$$"): {
            "Fine dining": 1.55,
            "Street food and casual eats": 0.75,
        },
        ("main_goal", "Culture"): {
            "Local authentic restaurants": 1.15,
            "Food is not a major focus": 0.80,
        },
        ("accommodation_type", "Luxury hotels"): {"Fine dining": 1.25},
        ("accommodation_type", "Hostels"): {"Street food and casual eats": 1.15, "Fine dining": 0.75},
    },
    "adventure_level": {
        ("main_goal", "Adventure"): {
            "Moderate adventure": 1.25,
            "High adventure": 1.45,
            "None": 0.45,
        },
        ("main_goal", "Nature"): {
            "Nature only, no intense activity": 1.35,
            "Light outdoor activities": 1.20,
        },
        ("main_goal", "Relaxation"): {"None": 1.30, "High adventure": 0.50},
        ("main_goal", "Sports"): {"Moderate adventure": 1.20, "High adventure": 1.20},
    },
    "landmarks": {
        ("main_goal", "Culture"): {
            "Very important, must-see": 1.25,
            "Important, but not everything": 1.15,
            "Not important": 0.60,
        },
        ("main_goal", "Nature"): {"Prefer less touristy places": 1.20},
    },
    "atmosphere": {
        ("main_goal", "Relaxation"): {"Scenic and beautiful": 1.20, "Quiet and refined": 1.20},
        ("main_goal", "Culture"): {"Local and authentic": 1.20, "Stylish and boutique": 1.10},
        ("accommodation_type", "Boutique hotels"): {"Stylish and boutique": 1.45},
        ("accommodation_type", "Luxury hotels"): {"Quiet and refined": 1.20},
        ("accommodation_type", "Rentals"): {"Local and authentic": 1.15},
        ("accommodation_type", "Resorts"): {"Scenic and beautiful": 1.20},
    },
    "nightlife": {
        ("main_goal", "Relaxation"): {
            "None, quiet evenings": 1.25,
            "Late cafés or relaxed spots": 1.15,
            "Clubs and nightlife": 0.60,
        },
        ("accommodation_type", "Hostels"): {
            "Clubs and nightlife": 1.25,
            "Cocktail bars and lounges": 1.10,
        },
        ("main_goal", "Culture"): {"Live music and shows": 1.10, "Late cafés or relaxed spots": 1.05},
    },
    "activities_per_day": {
        ("main_goal", "Relaxation"): {"1 to 2": 1.35, "5 to 6": 0.60},
        ("main_goal", "Adventure"): {"3 to 4": 1.20, "5 to 6": 1.20},
        ("main_goal", "Culture"): {"3 to 4": 1.15},
        ("main_goal", "Sports"): {"3 to 4": 1.15, "5 to 6": 1.10},
    },
    "walking_comfort": {
        ("main_goal", "Adventure"): {
            "Very comfortable": 1.25,
            "Moderately comfortable": 1.10,
            "Need highly accessible options": 0.60,
        },
        ("main_goal", "Relaxation"): {"Prefer minimal walking": 1.20},
        ("main_goal", "Nature"): {"Moderately comfortable": 1.15, "Very comfortable": 1.10},
    },
    "planning_style": {
        ("main_goal", "Culture"): {"Fully planned": 1.10, "Mostly planned with some flexibility": 1.10},
        ("date_mode", "Fixed"): {
            "Fully planned": 1.15,
            "Mostly planned with some flexibility": 1.10,
            "Completely spontaneous": 0.70,
        },
        ("date_mode", "Dates are flexible"): {
            "Balanced": 1.10,
            "Mostly spontaneous": 1.10,
            "Completely spontaneous": 1.05,
        },
    },
    "attraction_duration": {
        ("main_goal", "Culture"): {"In-depth visit": 1.20},
        ("main_goal", "Adventure"): {"Quick visit": 1.10},
        ("main_goal", "Relaxation"): {"Depends on the attraction": 1.10},
    },
    "daily_density": {
        ("main_goal", "Relaxation"): {"Low": 1.35, "High": 0.55},
        ("main_goal", "Adventure"): {"Medium": 1.15, "High": 1.20},
        ("main_goal", "Sports"): {"Medium": 1.15, "High": 1.15},
    },
    "change_plans": {
        ("date_mode", "Fixed"): {
            "Not comfortable": 1.15,
            "I prefer fixed plans": 1.10,
            "Very flexible": 0.75,
        },
        ("date_mode", "Dates are flexible"): {"Very flexible": 1.10, "Depends on the reason": 1.10},
    },
    "accommodation_priority": {
        ("budget", "$"): {"Price": 1.50, "Comfort": 0.80, "Style or uniqueness": 0.75},
        ("budget", "$$$$"): {"Comfort": 1.30, "Style or uniqueness": 1.20, "Price": 0.55},
        ("accommodation_type", "Boutique hotels"): {"Style or uniqueness": 1.45},
        ("accommodation_type", "Luxury hotels"): {"Comfort": 1.35},
        ("accommodation_type", "Rentals"): {"Location": 1.10, "Price": 1.10},
    },
    "hotel_switches": {
        ("accommodation_type", "Resorts"): {"Stay in one place": 1.25, "Open to moving often": 0.70},
        ("accommodation_type", "Hostels"): {"Change a few times": 1.15, "Open to moving often": 1.15},
        ("date_mode", "Fixed"): {"Stay in one place": 1.10},
    },
    "must_do": {
        ("main_goal", "Relaxation"): {"Wellness and relaxation": 1.50},
        ("main_goal", "Culture"): {"Sightseeing and landmarks": 1.30, "Food and restaurants": 1.10},
        ("main_goal", "Adventure"): {"Nature and outdoor activities": 1.45},
        ("main_goal", "Nature"): {"Nature and outdoor activities": 1.55},
        ("main_goal", "Sports"): {"Shopping and entertainment": 1.05},
    },
    "avoid": {
        ("main_goal", "Relaxation"): {"Tight schedules": 1.25, "Crowds": 1.10},
        ("main_goal", "Adventure"): {"Physical activity": 0.65, "Tourist-heavy areas": 1.10},
        ("main_goal", "Nature"): {"Crowds": 1.20, "Tourist-heavy areas": 1.20},
        ("main_goal", "Culture"): {"Tourist-heavy areas": 1.05},
    },
}


def normalize(prob_dict):
    total = sum(prob_dict.values())
    if total <= 0:
        n = len(prob_dict)
        return {k: 1.0 / n for k in prob_dict}
    return {k: v / total for k, v in prob_dict.items()}


def get_core_value_from_x(x, key):
    idx = CORE_KEYS.index(key)
    return IDX_TO_OPT[key][x[idx]]


def get_child_distribution(question_key, x):
    labels = get_option_labels(question_key)
    probs = CHILD_BASE_PRIORS[question_key]
    dist = dict(zip(labels, probs))

    influences = CONDITIONAL_WEIGHTS.get(question_key, {})
    for core_key in CORE_KEYS:
        core_val = get_core_value_from_x(x, core_key)
        influence_key = (core_key, core_val)
        if influence_key in influences:
            for opt, weight in influences[influence_key].items():
                dist[opt] *= weight

    return normalize(dist)


# =========================================================
# Step 5: Gamma likelihood P(y | x, z)
# =========================================================
GAMMA = 0.80


def count_matches(x, z):
    if len(x) != len(z):
        raise Exception("x and z must have same length")

    matches = 0
    for i in range(len(x)):
        if x[i] == z[i]:
            matches += 1
    return matches


def likelihood_y_given_xz(y, x, z):
    """
    y = 1 for like, 0 for dislike
    x = latent user type
    z = shown card/trip profile projected onto core dimensions
    """
    L = len(x)
    m = count_matches(x, z)

    p_like = (GAMMA ** m) * ((1 - GAMMA) ** (L - m))

    if y == 1:
        return p_like
    elif y == 0:
        return 1 - p_like
    else:
        raise Exception("y must be 0 or 1")


def card_profile_to_z(card_profile):
    defaults = {
        "destination_mode": "Unsure, show me options",
        "date_mode": "Dates are flexible",
        "budget": "$$",
        "main_goal": "Relaxation",
        "accommodation_type": "No preference",
    }

    merged = defaults.copy()
    for key in CORE_KEYS:
        if key in card_profile and card_profile[key] in get_option_labels(key):
            merged[key] = card_profile[key]

    return encode_x(merged)


# =========================================================
# Step 6: Enumerate all possible latent user types
# =========================================================
def all_possible_x():
    all_x = [()]
    for q in CORE_QUESTIONS:
        key = q["key"]
        new_all = []
        for prefix in all_x:
            for idx in range(len(get_option_labels(key))):
                new_all.append(prefix + (idx,))
        all_x = new_all
    return all_x


ALL_X = all_possible_x()


# =========================================================
# Step 7: Posterior P(x | evidence)
# =========================================================
def likelihood_of_answers_given_x(question_evidence, x):
    question_evidence = normalize_question_evidence(question_evidence)
    likelihood = 1.0

    for key, observed_value in question_evidence.items():
        if key in CORE_KEYS:
            valid_labels = get_option_labels(key)
            if observed_value not in valid_labels:
                raise Exception(
                    f"Invalid observed value '{observed_value}' for core key '{key}'. "
                    f"Expected one of: {valid_labels}"
                )

            true_val = get_core_value_from_x(x, key)
            likelihood *= 1.0 if true_val == observed_value else 0.0

        elif key in ADDITIONAL_KEYS:
            dist = get_child_distribution(key, x)
            likelihood *= dist.get(observed_value, 0.0)

    return likelihood


def likelihood_of_feedback_given_x(feedback_events, x):
    if not feedback_events:
        return 1.0

    likelihood = 1.0

    for event in feedback_events:
        reaction = event["reaction"]

        if reaction == "skip":
            continue

        y = 1 if reaction == "like" else 0
        z = card_profile_to_z(event["profile"])
        likelihood *= likelihood_y_given_xz(y, x, z)

    return likelihood


def posterior_distribution(question_evidence=None, feedback_events=None):
    if question_evidence is None:
        question_evidence = {}
    if feedback_events is None:
        feedback_events = []

    question_evidence = normalize_question_evidence(question_evidence)

    unnormalized = {}

    for x in ALL_X:
        prior = prior_prob_x(x)
        like_answers = likelihood_of_answers_given_x(question_evidence, x)
        like_feedback = likelihood_of_feedback_given_x(feedback_events, x)
        unnormalized[x] = prior * like_answers * like_feedback

    total = sum(unnormalized.values())
    if total <= 0:
        raise Exception(
            f"Evidence has zero probability under the current model. Normalized evidence: {question_evidence}"
        )

    posterior = {}
    for x in ALL_X:
        posterior[x] = unnormalized[x] / total

    return posterior


# =========================================================
# Step 8: Marginals
# =========================================================
def compute_marginals(posterior, question_evidence=None):
    if question_evidence is None:
        question_evidence = {}

    question_evidence = normalize_question_evidence(question_evidence)

    marginals = {}

    for q in ALL_QUESTIONS:
        key = q["key"]
        labels = get_option_labels(key)

        if key in question_evidence:
            marginals[key] = {
                label: 1.0 if label == question_evidence[key] else 0.0
                for label in labels
            }
            continue

        marginals[key] = {label: 0.0 for label in labels}

        if key in CORE_KEYS:
            for x, p in posterior.items():
                val = get_core_value_from_x(x, key)
                marginals[key][val] += p
        else:
            for x, p in posterior.items():
                child_dist = get_child_distribution(key, x)
                for label in labels:
                    marginals[key][label] += p * child_dist[label]

        marginals[key] = normalize(marginals[key])

    return marginals


def all_marginals(question_evidence=None, feedback_events=None):
    question_evidence = normalize_question_evidence(question_evidence or {})
    posterior = posterior_distribution(question_evidence, feedback_events)
    return compute_marginals(posterior, question_evidence)


# =========================================================
# Step 9: Entropy-based adaptive question selection
# =========================================================
def entropy(probabilities):
    h = 0.0
    for p in probabilities:
        if p > 0:
            h -= p * math.log(p)
    return h


def normalized_entropy(prob_dict):
    vals = list(prob_dict.values())
    if len(vals) <= 1:
        return 0.0
    return entropy(vals) / math.log(len(vals))

def relevant_additional_keys(question_evidence):
    """
    Build a dynamic candidate set based on answers already given.
    We still select by highest entropy, but only among relevant questions.
    """
    question_evidence = normalize_question_evidence(question_evidence or {})

    relevant = []

    # Always useful early-stage questions
    relevant.extend([
        "party_size",
        "children",
        "trip_style",
        "activities_per_day",
    ])

    main_goal = question_evidence.get("main_goal")
    if main_goal == "Culture":
        relevant.extend([
            "cultural_interest",
            "landmarks",
            "attraction_duration",
            "food_interest",
            "nightlife",
        ])
    elif main_goal == "Nature":
        relevant.extend([
            "adventure_level",
            "walking_comfort",
            "daily_density",
            "must_do",
            "avoid",
            "atmosphere",
        ])
    elif main_goal == "Adventure":
        relevant.extend([
            "adventure_level",
            "walking_comfort",
            "daily_density",
            "change_plans",
            "must_do",
            "avoid",
        ])
    elif main_goal == "Relaxation":
        relevant.extend([
            "daily_density",
            "activities_per_day",
            "change_plans",
            "nightlife",
            "atmosphere",
            "must_do",
        ])
    elif main_goal == "Sports":
        relevant.extend([
            "activities_per_day",
            "walking_comfort",
            "daily_density",
            "change_plans",
            "must_do",
        ])

    accommodation_type = question_evidence.get("accommodation_type")
    if accommodation_type is not None:
        relevant.extend([
            "accommodation_priority",
            "hotel_switches",
            "atmosphere",
        ])

    date_mode = question_evidence.get("date_mode")
    if date_mode is not None:
        relevant.extend([
            "planning_style",
            "change_plans",
            "daily_density",
        ])

    budget = question_evidence.get("budget")
    if budget is not None:
        relevant.extend([
            "food_interest",
            "accommodation_priority",
        ])

    # If travelling with children, surface family-relevant questions
    if question_evidence.get("children") == "Yes":
        relevant.extend([
            "walking_comfort",
            "daily_density",
            "hotel_switches",
        ])

    # Deduplicate while preserving order
    seen = set()
    ordered = []
    for key in relevant:
        if key in ADDITIONAL_KEYS and key not in seen:
            ordered.append(key)
            seen.add(key)

    return ordered


def choose_next_adaptive_question(question_evidence, feedback_events, already_asked, return_debug=False):
    """
    Choose the next adaptive question dynamically.

    Strategy:
    1. Build a relevant candidate set from previous answers
    2. Recompute marginals from current evidence
    3. Select the unanswered relevant question with highest entropy
    4. Fall back to all unanswered additional questions if needed
    """
    question_evidence = normalize_question_evidence(question_evidence or {})
    already_asked = normalize_key_set(already_asked or set())

    marginals = all_marginals(question_evidence, feedback_events)

    relevant_keys = relevant_additional_keys(question_evidence)
    relevant_candidates = [k for k in relevant_keys if k not in already_asked]

    # Fallback: if nothing relevant left, consider all unanswered
    if not relevant_candidates:
        relevant_candidates = [
            q["key"] for q in ADDITIONAL_QUESTIONS
            if q["key"] not in already_asked
        ]

    candidates = []
    for key in relevant_candidates:
        score = normalized_entropy(marginals[key])
        candidates.append((key, score))

    if not candidates:
        if return_debug:
            return None, None, []
        return None, None

    candidates.sort(key=lambda x: x[1], reverse=True)
    best_key, best_score = candidates[0]

    if return_debug:
        return best_key, best_score, candidates
    return best_key, best_score
# =========================================================
# Step 10: Fallback feedback cards
# =========================================================
FEEDBACK_CARDS = [
    {
        "id": "card_1",
        "title": "Boutique Culture Stay",
        "description": "Historic-center boutique hotel with museums, walkable streets, and local restaurants.",
        "emoji": "🏛️",
        "profile": {
            "budget": "$$$",
            "main_goal": "Culture",
            "accommodation_type": "Boutique hotels",
            "cultural_interest": "Museums and galleries",
            "food_interest": "Local authentic restaurants",
            "landmarks": "Important, but not everything",
            "atmosphere": "Local and authentic",
        },
    },
    {
        "id": "card_2",
        "title": "Scenic Nature Escape",
        "description": "Beautiful resort-style stay with nature activities, calm evenings, and low itinerary density.",
        "emoji": "🌲",
        "profile": {
            "budget": "$$$",
            "main_goal": "Nature",
            "accommodation_type": "Resorts",
            "adventure_level": "Nature only, no intense activity",
            "atmosphere": "Scenic and beautiful",
            "daily_density": "Low",
            "must_do": "Nature and outdoor activities",
        },
    },
    {
        "id": "card_3",
        "title": "Food and Nightlife City Break",
        "description": "Lively area, trendy boutique stay, strong food scene, and evening energy.",
        "emoji": "🍸",
        "profile": {
            "budget": "$$",
            "main_goal": "Culture",
            "accommodation_type": "Boutique hotels",
            "food_interest": "Street food and casual eats",
            "nightlife": "Cocktail bars and lounges",
            "atmosphere": "Trendy and lively",
            "activities_per_day": "3 to 4",
        },
    },
]


# =========================================================
# Step 11: Validation
# =========================================================
def validate_network():
    validate_priors()

    for key, probs in CHILD_BASE_PRIORS.items():
        labels = get_option_labels(key)
        if len(probs) != len(labels):
            raise Exception(
                f"Child prior length mismatch for {key}: got {len(probs)}, expected {len(labels)}"
            )
        if any(p < 0 for p in probs):
            raise Exception(f"Negative child probability found for: {key}")
        s = sum(probs)
        if abs(s - 1.0) > 1e-9:
            raise Exception(f"Child base prior for {key} sums to {s}, expected 1.0")

    if not (0.0 < GAMMA < 1.0):
        raise Exception("GAMMA must be strictly between 0 and 1.")


# =========================================================
# Step 12: Summary
# =========================================================
def summarise_results(core_answers, adaptive_answers, trip_brief, feedback_events):
    raw_question_evidence = {**core_answers, **adaptive_answers}
    question_evidence = normalize_question_evidence(raw_question_evidence)

    posterior = posterior_distribution(question_evidence, feedback_events)
    marginals = compute_marginals(posterior, question_evidence)

    rounded_marginals = {
        key: {option: round(prob, 4) for option, prob in dist.items()}
        for key, dist in marginals.items()
    }

    sorted_post = sorted(posterior.items(), key=lambda item: item[1], reverse=True)
    top_latent_profiles = [
        {
            "profile": decode_x(x),
            "probability": round(prob, 4),
        }
        for x, prob in sorted_post[:5]
    ]

    return {
        "trip_brief": trip_brief,
        "core_answers": core_answers,
        "adaptive_answers": adaptive_answers,
        "normalized_question_evidence": question_evidence,
        "feedback_events": feedback_events,
        "gamma": GAMMA,
        "class_space_size": class_space_size(),
        "top_latent_profiles": top_latent_profiles,
        "updated_probabilities": rounded_marginals,
    }