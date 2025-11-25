import re

def extract_soil_values(text):

    # Remove spaces & lowercase to simplify matching
    clean = text.lower().replace(" ", "")

    patterns = {
        "pH": r"ph[:=]?([0-9]+(?:\.[0-9]+)?)",
        "nitrogen": r"n[:=]?([0-9]+(?:\.[0-9]+)?)",
        "phosphorus": r"p[:=]?([0-9]+(?:\.[0-9]+)?)",
        "potassium": r"k[:=]?([0-9]+(?:\.[0-9]+)?)",
    }

    values = {}

    for key, pattern in patterns.items():
        match = re.search(pattern, clean, re.IGNORECASE)
        values[key] = float(match.group(1)) if match else None

    return values

