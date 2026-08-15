from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

class ConflictDetail(BaseModel):
    rule_id: str
    value: Any
    explanation: str
    source_reference: Optional[str] = None
    confidence: float = 1.0


class Conflict(BaseModel):
    fact_key: str = Field(..., description="The fact key where incompatible conclusions occurred")
    conflicts: List[ConflictDetail] = Field(
        default_factory=list,
        description="List of all conflicting assertions made for this key"
    )


def detect_conflicts(derived_assertions: Dict[str, List[Dict[str, Any]]]) -> List[Conflict]:
    """
    Given a dictionary mapping fact keys to lists of generated assertions (each assertion
    having rule_id, value, explanation, source_reference, confidence), identifies if there
    are incompatible/different values asserted for the same key.

    Returns a list of Conflict objects.
    """
    detected = []

    for key, assertions in derived_assertions.items():
        if not assertions:
            continue

        # Check if we have different values asserted
        first_val = assertions[0]["value"]
        has_different_values = False
        for ass in assertions[1:]:
            if ass["value"] != first_val:
                has_different_values = True
                break

        if has_different_values:
            details = [
                ConflictDetail(
                    rule_id=ass["rule_id"],
                    value=ass["value"],
                    explanation=ass.get("explanation") or "",
                    source_reference=ass.get("source_reference"),
                    confidence=ass.get("confidence", 1.0)
                )
                for ass in assertions
            ]
            detected.append(Conflict(fact_key=key, conflicts=details))

    return detected


class ConflictRecord(BaseModel):
    fact_key: str
    conflict_type: str  # geographic conflict, historical conflict, evidence conflict, logical conflict, scope conflict
    rule_id_a: str
    rule_id_b: str
    conclusion_a: Any
    conclusion_b: Any
    source_a: Optional[str] = None
    source_b: Optional[str] = None
    scope_a: Optional[str] = None
    scope_b: Optional[str] = None
    confidence_a: float = 1.0
    confidence_b: float = 1.0
    metadata: Dict[str, Any] = Field(default_factory=dict)


class ConflictResolutionEngine:
    @staticmethod
    def classify_conflict(
        fact_key: str,
        assertion_a: Dict[str, Any],
        assertion_b: Dict[str, Any],
        rule_a: Optional[Any] = None,
        rule_b: Optional[Any] = None
    ) -> str:
        # Determine scopes
        scope_a = rule_a.scope if rule_a else assertion_a.get("scope")
        scope_b = rule_b.scope if rule_b else assertion_b.get("scope")

        # Check geographic scope mismatch
        if scope_a != scope_b and scope_a != "GLOBAL" and scope_b != "GLOBAL":
            return "geographic conflict"

        meta_a = rule_a.applicability_metadata if (rule_a and hasattr(rule_a, "applicability_metadata")) else assertion_a.get("applicability_metadata", {})
        meta_b = rule_b.applicability_metadata if (rule_b and hasattr(rule_b, "applicability_metadata")) else assertion_b.get("applicability_metadata", {})
        if not isinstance(meta_a, dict):
            meta_a = {}
        if not isinstance(meta_b, dict):
            meta_b = {}

        geo_a = meta_a.get("geographic_scope")
        geo_b = meta_b.get("geographic_scope")
        if geo_a != geo_b and geo_a is not None and geo_b is not None:
            return "geographic conflict"

        # Check historical period mismatch
        hist_a = meta_a.get("historical_period")
        hist_b = meta_b.get("historical_period")
        if hist_a != hist_b and hist_a is not None and hist_b is not None:
            return "historical conflict"

        # Check scope/community/case_type mismatch
        comm_a = meta_a.get("community")
        comm_b = meta_b.get("community")
        case_a = meta_a.get("case_type")
        case_b = meta_b.get("case_type")
        if (comm_a != comm_b and comm_a is not None and comm_b is not None) or \
           (case_a != case_b and case_a is not None and case_b is not None):
            return "scope conflict"

        # Check evidence conflict
        conf_a = assertion_a.get("confidence", 1.0)
        conf_b = assertion_b.get("confidence", 1.0)
        source_a = rule_a.source_reference if (rule_a and hasattr(rule_a, "source_reference")) else assertion_a.get("source_reference")
        source_b = rule_b.source_reference if (rule_b and hasattr(rule_b, "source_reference")) else assertion_b.get("source_reference")

        if source_a != source_b and source_a is not None and source_b is not None:
            if abs(conf_a - conf_b) > 0.01:
                return "evidence conflict"

        return "logical conflict"

    @staticmethod
    def resolve_conflicts(
        derived_assertions: Dict[str, List[Dict[str, Any]]],
        rules_map: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Analyzes assertions, detects conflicts, classifies them, and preserves rule/source metadata.
        Returns a HUMAN_REVIEW_REQUIRED status when conflicts are found.
        """
        rules_map = rules_map or {}
        conflicts_list = []
        unresolved_keys = []

        detected = detect_conflicts(derived_assertions)

        for d in detected:
            fact_key = d.fact_key
            unresolved_keys.append(fact_key)

            assertions = derived_assertions[fact_key]
            for i in range(len(assertions)):
                for j in range(i + 1, len(assertions)):
                    ass_a = assertions[i]
                    ass_b = assertions[j]

                    if ass_a["value"] != ass_b["value"]:
                        rule_a = rules_map.get(ass_a["rule_id"])
                        rule_b = rules_map.get(ass_b["rule_id"])

                        ctype = ConflictResolutionEngine.classify_conflict(
                            fact_key, ass_a, ass_b, rule_a, rule_b
                        )

                        record = ConflictRecord(
                            fact_key=fact_key,
                            conflict_type=ctype,
                            rule_id_a=ass_a["rule_id"],
                            rule_id_b=ass_b["rule_id"],
                            conclusion_a=ass_a["value"],
                            conclusion_b=ass_b["value"],
                            source_a=rule_a.source_reference if (rule_a and hasattr(rule_a, "source_reference")) else ass_a.get("source_reference"),
                            source_b=rule_b.source_reference if (rule_b and hasattr(rule_b, "source_reference")) else ass_b.get("source_reference"),
                            scope_a=rule_a.scope if (rule_a and hasattr(rule_a, "scope")) else ass_a.get("scope"),
                            scope_b=rule_b.scope if (rule_b and hasattr(rule_b, "scope")) else ass_b.get("scope"),
                            confidence_a=ass_a.get("confidence", 1.0),
                            confidence_b=ass_b.get("confidence", 1.0),
                            metadata={
                                "explanation_a": ass_a.get("explanation", ""),
                                "explanation_b": ass_b.get("explanation", ""),
                                "meta_a": rule_a.applicability_metadata if (rule_a and hasattr(rule_a, "applicability_metadata")) else {},
                                "meta_b": rule_b.applicability_metadata if (rule_b and hasattr(rule_b, "applicability_metadata")) else {}
                            }
                        )
                        conflicts_list.append(record)

        return {
            "status": "HUMAN_REVIEW_REQUIRED" if conflicts_list else "NO_CONFLICT",
            "conflicts_detected": conflicts_list,
            "unresolved_keys": unresolved_keys
        }
