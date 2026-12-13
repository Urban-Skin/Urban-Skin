"""Transparent formulas for converting visual evidence into a health score."""

from __future__ import annotations

MIN_VISIBLE_DAMAGE_PERCENT = 0.1
LOW_CONFIDENCE_THRESHOLD = 0.55
MAX_HEALTH_SCORE = 97.0
UNCERTAIN_EXPLANATION = "The model could not assess this photo reliably."


def condition_score(damage_fraction: float, confidence: float) -> float:
    """Return a conservative 0-97 visible-condition score."""
    bounded_fraction = min(max(damage_fraction, 0.0), 1.0)
    bounded_confidence = min(max(confidence, 0.0), 1.0)
    if bounded_fraction * 100 < MIN_VISIBLE_DAMAGE_PERCENT:
        bounded_fraction = 0.0
    penalty = 100.0 * bounded_fraction * bounded_confidence
    return round(min(MAX_HEALTH_SCORE, max(0.0, 100.0 - penalty)), 2)


def visible_damage_percentages(
    class_percentages: dict[str, float],
) -> dict[str, float]:
    return {
        name: percentage
        for name, percentage in class_percentages.items()
        if percentage >= MIN_VISIBLE_DAMAGE_PERCENT
    }


def has_required_damage_evidence(dataset: str, damage_percent: float) -> bool:
    # The current DACL10K model has returned only background on labeled damage photos.
    return dataset != "dacl10k" or damage_percent >= MIN_VISIBLE_DAMAGE_PERCENT


def priority(score: float, criticality: float = 1.0) -> str:
    """Classify intervention urgency using a transparent severity rule."""
    weighted_damage = (100.0 - min(max(score, 0.0), 100.0)) * max(criticality, 0.0)
    if weighted_damage >= 60:
        return "urgent"
    if weighted_damage >= 30:
        return "planned"
    return "monitor"


def severity_for_priority(priority_label: str) -> str:
    return {
        "urgent": "Serious",
        "planned": "Moderate",
        "monitor": "Minor",
    }.get(priority_label, "Uncertain")


def explain_prediction(
    damage_percent: float,
    confidence: float,
    priority_label: str | None,
    has_damage_classes: bool,
    *,
    has_required_evidence: bool = True,
) -> tuple[str, str, bool]:
    if not has_required_evidence:
        return "Uncertain", UNCERTAIN_EXPLANATION, True
    if not has_damage_classes:
        return (
            "Uncertain",
            "This model does not estimate damage severity for this photo. "
            "Have a qualified inspector review it.",
            False,
        )
    if confidence < LOW_CONFIDENCE_THRESHOLD:
        return "Uncertain", UNCERTAIN_EXPLANATION, True
    if damage_percent < MIN_VISIBLE_DAMAGE_PERCENT:
        return (
            "Minor",
            "No visible damage detected. This assessment is based on visible damage "
            "only, not a structural guarantee.",
            False,
        )
    severity = severity_for_priority(priority_label or "")
    explanation = (
        f"Visible damage covers {damage_percent:.2f}% of the image. "
        f"Severity is {severity.lower()}; review this finding with a qualified inspector. "
        "The score is based on visible damage only, not a structural guarantee."
    )
    return (
        severity,
        explanation,
        False,
    )
