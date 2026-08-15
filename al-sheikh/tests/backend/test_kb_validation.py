import pytest
from pydantic import ValidationError
from app.schemas.kb import (
    CustomKnowledgeSchema, RuleSchema, SourceReferenceSchema, ExceptionSchema
)

# Base dictionary representing a valid DEMO custom
def get_valid_demo_custom():
    return {
        "reference_name": "DEMO_CUSTOM_001",
        "geographic_scope": "Sanaa Region",
        "community_scope": "DEMO_COMMUNITY_001",
        "description": "Synthetic demo custom description",
        "conditions_of_application": "Applied under testing scenario",
        "exceptions": [],
        "agreement_level": "Unanimous",
        "documentation_notes": "None",
        "source_references": [
            {
                "source": "DEMO_SOURCE_001",
                "page_section": "Page 10",
                "reference_locator": "Paragraph 2"
            }
        ],
        "evidence_level": "DEMO",
        "verification_status": "UNVERIFIED",
        "documentation_confidence": 0.9,
        "conflicting_sources": []
    }

# Base dictionary representing a valid Production custom
def get_valid_production_custom():
    return {
        "reference_name": "PROD_CUSTOM_001",
        "geographic_scope": "Yemen High Highlands",
        "community_scope": "Highlands Tribe A",
        "description": "A fully documented historical mediation guideline",
        "conditions_of_application": "Invoked when water disputes arise in valley basins",
        "exceptions": [],
        "agreement_level": "Majority",
        "source_references": [
            {
                "source": "Historical Treaty of 1922 (Sanaa Archive)",
                "page_section": "Folio 4B",
                "reference_locator": "Line 12"
            }
        ],
        "evidence_level": "SUPPORTED",
        "verification_status": "UNDER_REVIEW",
        "documentation_confidence": 0.85
    }

# Base dictionary representing a valid Rule
def get_valid_rule():
    return {
        "rule_id": "RULE_001",
        "custom_id": 101,
        "preconditions": {
            "facts": [
                {
                    "key": "water_dispute",
                    "operator": "==",
                    "value": True
                }
            ]
        },
        "conclusions": {
            "actions": [
                {
                    "type": "recommendation",
                    "parameters": {
                        "message": "Enforce sharing schedule"
                    }
                }
            ]
        },
        "explanation": "Rule to enforce sharing schedule when water dispute occurs.",
        "scope": "Geographical",
        "status": "active"
    }


# 1. Valid DEMO custom passes
def test_valid_demo_custom_passes():
    data = get_valid_demo_custom()
    custom = CustomKnowledgeSchema(**data)
    assert custom.reference_name == "DEMO_CUSTOM_001"
    assert custom.evidence_level == "DEMO"


# 2. Missing source fails
def test_missing_source_fails():
    data = get_valid_production_custom()
    data["source_references"] = [] # Empty list of sources
    with pytest.raises(ValidationError) as exc:
        CustomKnowledgeSchema(**data)
    assert "Production custom without a source must fail validation" in str(exc.value)


# 3. Invalid evidence level fails
def test_invalid_evidence_level_fails():
    data = get_valid_demo_custom()
    data["evidence_level"] = "SUPER_VERIFIED" # Not in enum list
    with pytest.raises(ValidationError) as exc:
        CustomKnowledgeSchema(**data)
    assert "Invalid evidence_level" in str(exc.value)


# 4. Invalid verification status fails
def test_invalid_verification_status_fails():
    data = get_valid_demo_custom()
    data["verification_status"] = "PENDING" # Not in enum
    with pytest.raises(ValidationError) as exc:
        CustomKnowledgeSchema(**data)
    assert "Invalid verification_status" in str(exc.value)


# 5. Confidence > 1 fails
def test_confidence_greater_than_one_fails():
    data = get_valid_demo_custom()
    data["documentation_confidence"] = 1.01
    with pytest.raises(ValidationError) as exc:
        CustomKnowledgeSchema(**data)
    assert "documentation_confidence must be between 0.0 and 1.0" in str(exc.value)


# 6. Confidence < 0 fails
def test_confidence_less_than_zero_fails():
    data = get_valid_demo_custom()
    data["documentation_confidence"] = -0.05
    with pytest.raises(ValidationError) as exc:
        CustomKnowledgeSchema(**data)
    assert "documentation_confidence must be between 0.0 and 1.0" in str(exc.value)


# 7. DEMO without DEMO evidence state fails
def test_demo_without_demo_evidence_state_fails():
    data = get_valid_demo_custom()
    data["reference_name"] = "DEMO_REPRESENTATIVE_CUSTOM"
    data["evidence_level"] = "SUPPORTED" # Not DEMO
    with pytest.raises(ValidationError) as exc:
        CustomKnowledgeSchema(**data)
    assert "DEMO records missing DEMO status" in str(exc.value)


# 8. Production custom without provenance fails (e.g. vague source names)
def test_production_custom_without_provenance_fails():
    data = get_valid_production_custom()
    # Check "known custom"
    data["source_references"] = [{"source": "known custom"}]
    with pytest.raises(ValidationError) as exc:
        CustomKnowledgeSchema(**data)
    assert "Vague source reference is not allowed" in str(exc.value)

    # Check "traditional practice"
    data["source_references"] = [{"source": "traditional practice"}]
    with pytest.raises(ValidationError) as exc:
        CustomKnowledgeSchema(**data)
    assert "Vague source reference is not allowed" in str(exc.value)

    # Check "according to elders"
    data["source_references"] = [{"source": "according to elders"}]
    with pytest.raises(ValidationError) as exc:
        CustomKnowledgeSchema(**data)
    assert "Vague source reference is not allowed" in str(exc.value)


# 9. LOCAL_PRACTICE requires geographic scope
def test_local_practice_requires_geographic_scope():
    data = get_valid_production_custom()
    data["evidence_level"] = "LOCAL_PRACTICE"
    data["geographic_scope"] = "" # Empty
    with pytest.raises(ValidationError) as exc:
        CustomKnowledgeSchema(**data)
    assert "LOCAL_PRACTICE requires geographic scope" in str(exc.value)


# 10. DISPUTED records preserve conflicting source references
def test_disputed_records_preserve_conflicting_source_references():
    data = get_valid_production_custom()
    data["evidence_level"] = "DISPUTED"
    data["conflicting_sources"] = [] # Empty
    with pytest.raises(ValidationError) as exc:
        CustomKnowledgeSchema(**data)
    assert "DISPUTED records must preserve conflicting source references" in str(exc.value)

    # Adding conflicting sources passes
    data["conflicting_sources"] = ["Alternative Treaty of 1923"]
    custom = CustomKnowledgeSchema(**data)
    assert custom.evidence_level == "DISPUTED"
    assert "Alternative Treaty of 1923" in custom.conflicting_sources


# 11. Rule schema rejects malformed rules
def test_rule_schema_rejects_malformed_rules():
    data = get_valid_rule()
    data["preconditions"]["facts"][0]["operator"] = "INVALID_OPERATOR"
    with pytest.raises(ValidationError) as exc:
        RuleSchema(**data)
    assert "Invalid rule operator" in str(exc.value)

    # Missing status fails
    data = get_valid_rule()
    data.pop("status")
    with pytest.raises(ValidationError) as exc:
        RuleSchema(**data)
    assert "Field required" in str(exc.value)


# 12. No dynamic code execution is involved
def test_no_dynamic_code_execution():
    # Assert that rule data avoids dynamic code execution and does not contain raw execution code
    # We test the parser or scripts validator rejects python injection terms
    import json
    data = get_valid_rule()
    # Inject eval() or exec() into explanation or code parts
    data["explanation"] = "This rule runs eval('import os')"

    # We verify that our validation script detects and rejects dangerous patterns.
    # We can import the validator check to verify.
    from scripts.validate_kb import validate_rule_data
    assert validate_rule_data(data, "test_file.json") is False
