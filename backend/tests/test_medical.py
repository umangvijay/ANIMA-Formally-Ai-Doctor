"""Deterministic extraction + structured composer quality."""
from app.services.medical.local_composer import compose_structured
from app.services.medical.paramextract import detect_kind, extract_parameters

REPORT = """CITY LABORATORIES — COMPLETE BLOOD COUNT
Hemoglobin           10.5        g/dL       12.0 - 15.0    LOW
Glucose Fasting      118         mg/dL      70 - 99        HIGH
HbA1c                6.3         %          4.0 - 5.6      HIGH
TSH                  2.1         uIU/mL     0.4 - 4.0
"""


def test_extraction_values_and_status():
    r = extract_parameters(REPORT)
    by_name = {p.name: p for p in r.params}
    assert by_name["Hemoglobin"].status == "low"
    assert by_name["Hemoglobin"].ref.startswith("12.0")
    assert by_name["Glucose (fasting)"].status == "high"
    assert by_name["TSH"].status == "normal"


def test_extraction_does_not_bleed_neighbouring_ranges():
    r = extract_parameters(REPORT)
    by_name = {p.name: p for p in r.params}
    assert "0.4" not in by_name["Glucose (fasting)"].ref


def test_kind_detection():
    assert detect_kind(REPORT) in ("blood_panel", "metabolic_panel")


def test_composer_full_schema():
    blocks = [
        {"text": "## Sore throat\n- Self-care: fluids, salt-water gargle, lozenges.\n"
                 "- Routine visit: no improvement in a week.\n- Urgent: drooling, muffled voice.",
         "kind": "knowledge", "title": "triage"},
    ]
    shape = compose_structured("my throat is sore and it hurts to swallow", blocks, "sore throat")
    assert shape["likely_causes"] and shape["likely_causes"][0]["medical_name"]
    assert len(shape["home_remedies"]) >= 2
    assert any(t["urgency"] == "urgent" for t in shape["when_to_see_doctor"])
    assert shape["medications_discussed"]  # drug-class info present
    assert all("mg" not in m or "prescri" in m.lower() or "label" in m.lower() for m in shape["medications_discussed"])
