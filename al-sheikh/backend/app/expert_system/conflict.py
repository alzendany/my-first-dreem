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
