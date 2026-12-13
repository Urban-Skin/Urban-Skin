from __future__ import annotations

import re

FRIENDLY_LABELS = {
    "acrack": "Crack",
    "crack": "Crack",
    "cavity": "Surface cavity",
    "efflorescence": "White salt deposits",
    "exposedrebars": "Visible steel bars",
    "graffiti": "Graffiti",
    "hollowareas": "Hollow area",
    "mold": "Mold",
    "peelingpaint": "Peeling paint",
    "rockpocket": "Concrete voids",
    "rust": "Rust stains",
    "spalling": "Broken or chipped concrete",
    "spall": "Broken or chipped concrete",
    "stairstepcrack": "Stair-step crack",
    "waterseepage": "Water seepage",
    "weathering": "Surface weathering",
    "wetspot": "Damp area",
    "1goodsteelcorrosion": "Steel in good condition",
    "2fairsteelcorrosion": "Fair steel corrosion",
    "3poorsteelcorrosion": "Poor steel corrosion",
    "4severesteelcorrosion": "Severe steel corrosion",
    "buildingflooded": "Flooded building",
    "buildingnonflooded": "Building not visibly flooded",
    "roadflooded": "Flooded road",
    "roadnonflooded": "Road not visibly flooded",
}


def friendly_label(class_name: str) -> str:
    normalized = re.sub(r"[^a-z0-9]", "", class_name.lower())
    return FRIENDLY_LABELS.get(normalized, "Other visible finding")
