"""Safety rules. The AI can never override these."""
DIET_ALLOWS = {
    "veg": {"veg"},
    "jain": {"veg"},
    "eggetarian": {"veg", "egg"},
    "nonveg": {"veg", "egg", "nonveg"},
}

def problem(dish, restaurant, profile):
    """Why a dish is blocked, or None if it is allowed."""
    if not restaurant["is_open"]:
        return "Restaurant is closed"
    clash = set(dish["allergens"]) & set(profile["allergens"])
    if clash:
        return "Contains " + ", ".join(sorted(clash))
    if dish["veg_type"] not in DIET_ALLOWS[profile["diet"]]:
        return "Not allowed for your diet"
    if profile["diet"] == "jain" and not dish["jain_friendly"]:
        return "Not Jain friendly"
    return None
