from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

from app.expert_system.facts import Fact
from app.expert_system.explanation import ExplanationTrace
from app.expert_system.conflict import Conflict


class KnowledgeContext(BaseModel):
    knowledge_version: Optional[str] = None
    geographic_scope: Optional[str] = None
    community: Optional[str] = None
    historical_period: Optional[str] = None
    case_type: Optional[str] = None
    active_rules: Optional[List[str]] = None
    source_metadata: Dict[str, Any] = Field(default_factory=dict)
    historical_filtering_enabled: bool = True


class MissingFact(BaseModel):
    fact_key: str
    expected_values: List[Any] = Field(default_factory=list, description="expected_value(s) if known")
    required_by_rules: List[str] = Field(default_factory=list, description="rules that require this fact")
    importance: float = Field(0.0)
    dependency_depth: int = Field(0)
    reason: str = Field("")
    blocking_goals: List[str] = Field(default_factory=list)


class InferenceSession(BaseModel):
    initial_facts: List[Fact] = Field(default_factory=list)
    derived_facts: Dict[str, Any] = Field(default_factory=dict)
    goals: List[str] = Field(default_factory=list)
    fired_rules: List[str] = Field(default_factory=list)
    blocked_rules: List[str] = Field(default_factory=list)
    missing_facts: List[MissingFact] = Field(default_factory=list)
    conflicts: List[Conflict] = Field(default_factory=list)
    provenance: Dict[str, Any] = Field(default_factory=dict)
    explanation_trace: List[ExplanationTrace] = Field(default_factory=list)
    safety_state: Dict[str, Any] = Field(default_factory=dict)
    confidence: float = 1.0
    knowledge_version: Optional[str] = None
    execution_metadata: Dict[str, Any] = Field(default_factory=dict)
    status: str = "SUCCESS"  # SUCCESS, SAFETY_HALT, CONFLICT_REQUIRES_HUMAN_REVIEW, etc.
