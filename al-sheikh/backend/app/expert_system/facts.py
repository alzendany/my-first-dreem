from typing import Any, Dict, Optional
from pydantic import BaseModel, Field, field_validator

class Fact(BaseModel):
    model_config = {"frozen": True}  # Immutable!

    key: str = Field(..., min_length=1, description="The unique identifier of the fact")
    value: Any = Field(..., description="The factual value (can be string, boolean, numeric, etc.)")
    source: str = Field(..., min_length=1, description="Source reference or provenance tracker")
    confidence: float = Field(1.0, description="Confidence of the fact, bounded from 0.0 to 1.0")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Arbitrary additional context or properties")

    @field_validator("confidence")
    @classmethod
    def validate_confidence(cls, v: float) -> float:
        if v < 0.0 or v > 1.0:
            raise ValueError("confidence must be between 0.0 and 1.0")
        return v
