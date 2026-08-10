from typing import Any, Dict, List, Optional, Union
from pydantic import BaseModel, Field, field_validator, model_validator

# Allowed Operators
SUPPORTED_OPERATORS = {
    "EQUALS", "NOT_EQUALS",
    "CONTAINS", "NOT_CONTAINS",
    "GREATER_THAN", "GREATER_OR_EQUAL",
    "LESS_THAN", "LESS_OR_EQUAL",
    "IN", "NOT_IN",
    "EXISTS", "NOT_EXISTS"
}

# Precondition and Group Representations
class Condition(BaseModel):
    model_config = {"extra": "forbid"}

    field: str = Field(..., min_length=1)
    operator: str
    value: Any = None

    @field_validator("operator")
    @classmethod
    def validate_operator(cls, v: str) -> str:
        upper_v = v.upper()
        if upper_v not in SUPPORTED_OPERATORS:
            raise ValueError(f"Unsupported operator: {v}. Must be one of {SUPPORTED_OPERATORS}")
        return upper_v


class ConditionGroup(BaseModel):
    model_config = {
        "populate_by_name": True,
        "extra": "forbid"
    }

    all: Optional[List[Union["ConditionGroup", Condition]]] = None
    any: Optional[List[Union["ConditionGroup", Condition]]] = None
    not_: Optional[Union["ConditionGroup", Condition]] = Field(default=None, alias="not")

    @model_validator(mode="before")
    @classmethod
    def validate_one_logical_op(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            return data

        # Check both the standard field names and the aliases/python keywords
        op_keys = {"all", "any", "not", "not_"}
        provided_ops = op_keys.intersection(data.keys())

        if len(provided_ops) > 1:
            raise ValueError(f"Only one of 'all', 'any', or 'not' can be defined in a single condition group. Got: {list(provided_ops)}")
        if len(provided_ops) == 0:
            # If no group operator is provided, it must be because it's meant to be a Condition.
            # But since extra fields are forbidden on ConditionGroup, a dict that doesn't have all/any/not
            # will not be matched as ConditionGroup anyway, which is correct.
            pass

        return data


class Conclusion(BaseModel):
    model_config = {"extra": "forbid"}

    field: str = Field(..., min_length=1)
    value: Any
    confidence: Optional[float] = Field(None, description="Conclusion-specific confidence multiplier")
    explanation: Optional[str] = None

    @field_validator("confidence")
    @classmethod
    def validate_confidence(cls, v: Optional[float]) -> Optional[float]:
        if v is not None and (v < 0.0 or v > 1.0):
            raise ValueError("Conclusion confidence must be between 0.0 and 1.0")
        return v


class Rule(BaseModel):
    model_config = {"extra": "forbid"}

    rule_id: str = Field(..., min_length=1)
    scope: str = Field("GLOBAL")
    preconditions: Union[ConditionGroup, Condition]
    conclusions: List[Conclusion]
    priority: int = Field(0, description="Higher priority rules fire first")
    enabled: bool = Field(True)
    explanation: str = Field(..., min_length=1)
    source_reference: Optional[str] = None
    applicability_metadata: Dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_rule_structure(self) -> "Rule":
        if not self.rule_id:
            raise ValueError("rule_id cannot be empty")
        if not self.conclusions:
            raise ValueError("A rule must have at least one conclusion")
        return self


# Parsing helper
def parse_rule(data: Dict[str, Any]) -> Rule:
    """
    Safely parses and validates a rule from dict data.
    Raises ValueError or Pydantic ValidationError if the rule is invalid.
    """
    try:
        return Rule(**data)
    except Exception as e:
        raise ValueError(f"Failed to parse rule: {str(e)}") from e


# Evaluation logic of comparisons without eval/exec
def evaluate_condition(cond: Condition, facts: Dict[str, Any]) -> bool:
    op = cond.operator
    field = cond.field
    target = cond.value

    # EXISTS / NOT_EXISTS do not require the fact to be present with any specific value
    if op == "EXISTS":
        return field in facts
    if op == "NOT_EXISTS":
        return field not in facts

    if field not in facts:
        return False

    # Retrieve the actual value of the fact
    fact_val = facts[field]

    if op == "EQUALS":
        return fact_val == target
    elif op == "NOT_EQUALS":
        return fact_val != target
    elif op == "CONTAINS":
        try:
            return target in fact_val
        except TypeError:
            return False
    elif op == "NOT_CONTAINS":
        try:
            return target not in fact_val
        except TypeError:
            return True
    elif op == "GREATER_THAN":
        try:
            return fact_val > target
        except TypeError:
            return False
    elif op == "GREATER_OR_EQUAL":
        try:
            return fact_val >= target
        except TypeError:
            return False
    elif op == "LESS_THAN":
        try:
            return fact_val < target
        except TypeError:
            return False
    elif op == "LESS_OR_EQUAL":
        try:
            return fact_val <= target
        except TypeError:
            return False
    elif op == "IN":
        try:
            return fact_val in target
        except TypeError:
            return False
    elif op == "NOT_IN":
        try:
            return fact_val not in target
        except TypeError:
            return True

    return False


def evaluate_group(group: Union[ConditionGroup, Condition], facts: Dict[str, Any]) -> bool:
    """
    Recursively evaluate condition groups and conditions.
    """
    if isinstance(group, Condition):
        return evaluate_condition(group, facts)

    # If it is a ConditionGroup dict or model, handle operators
    # Check if it has a direct 'field' and 'operator' as Condition
    if hasattr(group, "field") and group.field is not None:
        return evaluate_condition(group, facts)  # type: ignore

    if group.all is not None:
        if not group.all:
            return True
        return all(evaluate_group(item, facts) for item in group.all)

    if group.any is not None:
        if not group.any:
            return False
        return any(evaluate_group(item, facts) for item in group.any)

    if group.not_ is not None:
        return not evaluate_group(group.not_, facts)

    # If it represents a direct simple condition (neither all, any, nor not is set)
    # But has fields like a condition:
    if isinstance(group, ConditionGroup):
        # Fallback/safety check: if everything is empty, it shouldn't match
        return False

    return False
