from typing import Optional, List, Union, Any
from datetime import datetime
from pydantic import BaseModel, Field, field_validator, model_validator

class SourceReferenceSchema(BaseModel):
    source: str
    page_section: Optional[str] = None
    reference_locator: Optional[str] = None
    geographic_scope: Optional[str] = None
    historical_period: Optional[str] = None

    @field_validator("source")
    @classmethod
    def validate_source(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("Source name cannot be empty")
        # Check for vague strings
        source_lower = v.strip().lower()
        banned = ["known custom", "traditional practice", "according to elders"]
        for b in banned:
            if b in source_lower:
                raise ValueError(f"Vague source reference is not allowed: '{v}'")
        return v

class ExceptionSchema(BaseModel):
    exception_desc: str
    logic_override: str

class CustomKnowledgeSchema(BaseModel):
    reference_name: str
    geographic_scope: Optional[str] = None
    community_scope: Optional[str] = None
    description: str
    conditions_of_application: str
    exceptions: Optional[List[ExceptionSchema]] = Field(default_factory=list)
    agreement_level: str
    documentation_notes: Optional[str] = None
    source_references: Optional[List[SourceReferenceSchema]] = Field(default_factory=list)
    page_section: Optional[str] = None
    reference_locator: Optional[str] = None
    publication_year: Optional[int] = None
    source_type: Optional[str] = None
    evidence_level: str
    verification_status: str
    historical_period: Optional[str] = None
    documentation_confidence: float
    reviewer: Optional[str] = None
    review_date: Optional[str] = None
    conflicting_sources: Optional[List[str]] = Field(default_factory=list)
    legal_classification: Optional[str] = None
    religious_classification: Optional[str] = None
    notes: Optional[str] = None

    @field_validator("evidence_level")
    @classmethod
    def validate_evidence_level(cls, v: str) -> str:
        allowed = {
            "VERIFIED", "SUPPORTED", "LOCAL_PRACTICE", "UNDER_REVIEW",
            "DISPUTED", "UNVERIFIED", "DEMO", "ARCHIVED"
        }
        if v not in allowed:
            raise ValueError(f"Invalid evidence_level: {v}. Must be one of {allowed}")
        return v

    @field_validator("verification_status")
    @classmethod
    def validate_verification_status(cls, v: str) -> str:
        allowed = {"VERIFIED", "UNDER_REVIEW", "UNVERIFIED"}
        if v not in allowed:
            raise ValueError(f"Invalid verification_status: {v}. Must be one of {allowed}")
        return v

    @field_validator("documentation_confidence")
    @classmethod
    def validate_confidence(cls, v: float) -> float:
        if v < 0.0 or v > 1.0:
            raise ValueError(f"documentation_confidence must be between 0.0 and 1.0. Got: {v}")
        return v

    @model_validator(mode="after")
    def validate_custom_rules(self) -> "CustomKnowledgeSchema":
        # Rule 8: If reference name contains "DEMO", its evidence level must be DEMO
        if "demo" in self.reference_name.lower():
            if self.evidence_level != "DEMO":
                raise ValueError("DEMO records missing DEMO status")

        # Rule 5: LOCAL_PRACTICE requires geographic scope
        if self.evidence_level == "LOCAL_PRACTICE":
            if not self.geographic_scope or not self.geographic_scope.strip():
                raise ValueError("LOCAL_PRACTICE requires geographic scope")

        # Rule 6: VERIFIED requires explicit verification status of VERIFIED
        if self.evidence_level == "VERIFIED":
            if self.verification_status != "VERIFIED":
                raise ValueError("VERIFIED evidence level requires VERIFIED verification status")

        # Rule 10: DISPUTED records preserve conflicting source references
        if self.evidence_level == "DISPUTED":
            if not self.conflicting_sources or len(self.conflicting_sources) == 0:
                raise ValueError("DISPUTED records must preserve conflicting source references")

        # Rule 7: If evidence level is NOT DEMO, it's a production record
        if self.evidence_level != "DEMO":
            # Production custom MUST have traceable source information
            if not self.source_references or len(self.source_references) == 0:
                raise ValueError("Production custom without a source must fail validation")

        return self


class RuleFactSchema(BaseModel):
    key: str
    operator: str
    value: Any

    @field_validator("operator")
    @classmethod
    def validate_operator(cls, v: str) -> str:
        allowed = {"==", "!=", ">", "<", ">=", "<=", "in", "contains"}
        if v not in allowed:
            raise ValueError(f"Invalid rule operator: {v}. Must be one of {allowed}")
        return v

class RulePreconditionsSchema(BaseModel):
    facts: List[RuleFactSchema]

class RuleActionSchema(BaseModel):
    type: str
    parameters: Optional[dict] = None

class RuleConclusionsSchema(BaseModel):
    actions: List[RuleActionSchema]

class RuleSchema(BaseModel):
    rule_id: str
    custom_id: Union[int, str]
    preconditions: RulePreconditionsSchema
    conclusions: RuleConclusionsSchema
    explanation: str
    scope: str
    status: str

    @field_validator("status")
    @classmethod
    def validate_status(cls, v: str) -> str:
        allowed = {"active", "draft", "inactive"}
        if v not in allowed:
            raise ValueError(f"Invalid rule status: {v}. Must be one of {allowed}")
        return v
