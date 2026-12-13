from urban_skin.decision.health import (
    UNCERTAIN_EXPLANATION,
    condition_score,
    explain_prediction,
    has_required_damage_evidence,
    visible_damage_percentages,
)
from urban_skin.decision.labels import friendly_label


def test_visible_damage_filter_ignores_subpixel_noise() -> None:
    assert visible_damage_percentages({"speck": 0.09, "visible": 0.1}) == {"visible": 0.1}


def test_health_score_never_claims_perfect_condition() -> None:
    assert condition_score(0.0, 1.0) == 97.0
    assert condition_score(0.25, 0.9) < 100.0


def test_low_confidence_result_explains_that_assessment_is_unreliable() -> None:
    severity, explanation, uncertain = explain_prediction(
        damage_percent=12.0,
        confidence=0.4,
        priority_label=None,
        has_damage_classes=True,
    )
    assert severity == "Uncertain"
    assert uncertain is True
    assert explanation == UNCERTAIN_EXPLANATION


def test_wall_findings_have_distinct_labels() -> None:
    labels = ["crack", "mold", "peeling_paint", "stairstep_crack", "water_seepage"]
    assert [friendly_label(label) for label in labels] == [
        "Crack", "Mold", "Peeling paint", "Stair-step crack", "Water seepage",
    ]


def test_dacl10k_background_confidence_cannot_indicate_good_condition() -> None:
    explanation = explain_prediction(
        damage_percent=0,
        confidence=0.99,
        priority_label=None,
        has_damage_classes=True,
        has_required_evidence=has_required_damage_evidence("dacl10k", 0),
    )
    assert explanation == ("Uncertain", UNCERTAIN_EXPLANATION, True)
    assert has_required_damage_evidence("dacl10k", 0.1)
    assert has_required_damage_evidence("walls", 0)


def test_identical_decision_inputs_produce_identical_outputs() -> None:
    first = (
        condition_score(0.12, 0.83),
        explain_prediction(12.0, 0.83, "planned", has_damage_classes=True),
    )
    second = (
        condition_score(0.12, 0.83),
        explain_prediction(12.0, 0.83, "planned", has_damage_classes=True),
    )
    assert first == second

