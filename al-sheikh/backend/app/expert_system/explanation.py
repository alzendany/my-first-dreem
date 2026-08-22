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


class HierarchicalExplanationTrace(BaseModel):
    input_facts: List[Dict[str, Any]] = Field(default_factory=list)
    matched_rules: List[Dict[str, Any]] = Field(default_factory=list)
    derived_facts: List[Dict[str, Any]] = Field(default_factory=list)
    conflict_check: Dict[str, Any] = Field(default_factory=dict)
    safety_check: Dict[str, Any] = Field(default_factory=dict)
    final_recommendation: Optional[Dict[str, Any]] = None
    unresolved_assumptions: List[str] = Field(default_factory=list)
    geographic_scope: Optional[str] = None
    historical_period: Optional[str] = None
    rejected_rules: List[str] = Field(default_factory=list)


class ExplanationEngine:
    @staticmethod
    def generate_explanation(
        initial_facts: List[Any],
        derived_facts: Dict[str, Any],
        explanation_traces: List[ExplanationTrace],
        blocked_rules: List[str],
        rules_by_id: Dict[str, Any],
        conflict_result: Dict[str, Any],
        safety_result: Any,  # SafetyResult
        final_recommendation: Optional[Any] = None,
        unresolved_goals: Optional[List[str]] = None,
        missing_facts: Optional[List[Any]] = None,
        geographic_scope: Optional[str] = None,
        historical_period: Optional[str] = None
    ) -> HierarchicalExplanationTrace:
        # Build list of input facts
        input_facts_list = []
        for f in initial_facts:
            # support both Fact model or plain dict
            if hasattr(f, "key"):
                input_facts_list.append({
                    "key": f.key,
                    "value": f.value,
                    "confidence": f.confidence,
                    "source": f.source
                })
            elif isinstance(f, dict):
                input_facts_list.append({
                    "key": f.get("key"),
                    "value": f.get("value"),
                    "confidence": f.get("confidence", 1.0),
                    "source": f.get("source", "INPUT")
                })

        # Build matched/fired rules
        matched_rules_list = []
        derived_facts_list = []

        for trace in explanation_traces:
            rule_id = trace.rule_id
            rule_obj = rules_by_id.get(rule_id)
            source = trace.source_reference or (rule_obj.source_reference if (rule_obj and hasattr(rule_obj, "source_reference")) else None)

            matched_rules_list.append({
                "rule_id": rule_id,
                "explanation": trace.explanation,
                "source_reference": source,
                "confidence": trace.confidence,
                "matched_conditions": trace.matched_conditions,
                "conclusions": trace.generated_conclusions
            })

            for conc in trace.generated_conclusions:
                derived_facts_list.append({
                    "field": conc.get("field"),
                    "value": conc.get("value"),
                    "confidence": conc.get("confidence", 1.0),
                    "rule_id": rule_id,
                    "source_reference": source
                })

        # Find unresolved assumptions (missing facts and unfulfilled goals)
        unresolved_assumptions = []
        if missing_facts:
            for mf in missing_facts:
                if hasattr(mf, "fact_key"):
                    unresolved_assumptions.append(f"Missing fact '{mf.fact_key}' (expected: {mf.expected_values}) required by rules: {mf.required_by_rules}")
                elif isinstance(mf, dict):
                    unresolved_assumptions.append(f"Missing fact '{mf.get('fact_key')}' required by: {mf.get('required_by_rules')}")
        if unresolved_goals:
            for g in unresolved_goals:
                unresolved_assumptions.append(f"Unresolved goal: '{g}'")

        # Compile conflict check representation
        conflict_summary = {
            "has_conflict": conflict_result.get("status") == "HUMAN_REVIEW_REQUIRED",
            "conflicts_count": len(conflict_result.get("conflicts_detected", [])),
            "conflicts": [
                {
                    "fact_key": c.fact_key,
                    "conflict_type": c.conflict_type,
                    "rule_a": c.rule_id_a,
                    "rule_b": c.rule_id_b,
                    "conclusion_a": c.conclusion_a,
                    "conclusion_b": c.conclusion_b,
                    "source_a": c.source_a,
                    "source_b": c.source_b,
                    "confidence_a": c.confidence_a,
                    "confidence_b": c.confidence_b
                }
                for c in conflict_result.get("conflicts_detected", [])
            ]
        }

        # Compile safety check representation
        safety_summary = {
            "level": safety_result.level if safety_result else "SAFE",
            "blocked": safety_result.blocked if safety_result else False,
            "detected_risks": safety_result.detected_risks if safety_result else [],
            "explanation": safety_result.explanation if safety_result else "Safe path."
        }

        # Final recommendation representation
        rec_summary = None
        if final_recommendation:
            if hasattr(final_recommendation, "model_dump"):
                rec_summary = final_recommendation.model_dump()
            else:
                rec_summary = dict(final_recommendation)

        return HierarchicalExplanationTrace(
            input_facts=input_facts_list,
            matched_rules=matched_rules_list,
            derived_facts=derived_facts_list,
            conflict_check=conflict_summary,
            safety_check=safety_summary,
            final_recommendation=rec_summary,
            unresolved_assumptions=unresolved_assumptions,
            geographic_scope=geographic_scope,
            historical_period=historical_period,
            rejected_rules=blocked_rules
        )
