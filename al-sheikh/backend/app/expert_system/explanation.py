from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

class ExplanationTrace(BaseModel):
    rule_id: str = Field(..., description="The ID of the rule that fired")
    matched_conditions: List[Dict[str, Any]] = Field(
        default_factory=list,
        description="List of conditions that matched and facts that fulfilled them"
    )
    generated_conclusions: List[Dict[str, Any]] = Field(
        default_factory=list,
        description="The generated derived conclusions"
    )
    source_reference: Optional[str] = Field(
        None,
        description="The source reference associated with the rule"
    )
    confidence: float = Field(
        1.0,
        description="Calculated confidence contributing to the derived facts"
    )
    available_facts_snapshot: Dict[str, Any] = Field(
        default_factory=dict,
        description="Snapshot of available facts when this rule fired"
    )
    explanation: str = Field(
        ...,
        description="Natural language explanation of why this rule fired"
    )
