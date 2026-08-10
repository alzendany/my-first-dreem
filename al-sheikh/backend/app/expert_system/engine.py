from typing import Any, Dict, List, Optional, Set, Tuple, Union
from pydantic import BaseModel, Field

from app.expert_system.facts import Fact
from app.expert_system.rule_parser import (
    Rule, Condition, ConditionGroup, evaluate_group, evaluate_condition
)
from app.expert_system.explanation import ExplanationTrace
from app.expert_system.conflict import Conflict, detect_conflicts
from app.expert_system.safety import inspect_safety_threats

ENGINE_VERSION = "EDSS-CORE-2.0.0"

class BackwardGoalResult(BaseModel):
    target_goal: str
    rules_found: List[str] = Field(default_factory=list)
    known_preconditions: List[str] = Field(default_factory=list)
    missing_preconditions: List[str] = Field(default_factory=list)
    rules_to_fire_for_missing: Dict[str, List[str]] = Field(default_factory=dict)


class InferenceResult(BaseModel):
    status: str  # "SUCCESS", "SAFETY_HALT", "CONFLICT_DETECTED", "MAX_ITERATIONS_REACHED"
    derived_facts: Dict[str, Any] = Field(default_factory=dict)
    fired_rules: List[str] = Field(default_factory=list)
    unresolved_goals: List[str] = Field(default_factory=list)
    missing_facts: List[str] = Field(default_factory=list)
    conflicts: List[Conflict] = Field(default_factory=list)
    explanation_trace: List[ExplanationTrace] = Field(default_factory=list)
    confidence: float = 1.0
    engine_version: str = ENGINE_VERSION


def get_precondition_fields(node: Union[ConditionGroup, Condition]) -> Set[str]:
    """
    Recursively extract all fact keys referenced in preconditions.
    """
    fields = set()
    if isinstance(node, Condition):
        fields.add(node.field)
        return fields

    # If it is a ConditionGroup
    if node.all is not None:
        for item in node.all:
            fields.update(get_precondition_fields(item))
    if node.any is not None:
        for item in node.any:
            fields.update(get_precondition_fields(item))
    if node.not_ is not None:
        fields.update(get_precondition_fields(node.not_))

    return fields


def get_matched_conditions_trace(node: Union[ConditionGroup, Condition], facts: Dict[str, Any]) -> List[Dict[str, Any]]:
    """
    Recursively traverse preconditions and collect trace of matched conditions.
    """
    trace_list = []
    if isinstance(node, Condition):
        matched = evaluate_condition(node, facts)
        trace_list.append({
            "field": node.field,
            "operator": node.operator,
            "expected_value": node.value,
            "actual_value": facts.get(node.field),
            "matched": matched
        })
        return trace_list

    if node.all is not None:
        for item in node.all:
            trace_list.extend(get_matched_conditions_trace(item, facts))
    if node.any is not None:
        for item in node.any:
            trace_list.extend(get_matched_conditions_trace(item, facts))
    if node.not_ is not None:
        trace_list.extend(get_matched_conditions_trace(node.not_, facts))

    return trace_list


def calculate_precondition_confidence(node: Union[ConditionGroup, Condition], fact_confidences: Dict[str, float]) -> float:
    """
    Recursively calculates the confidence of preconditions based on fact confidences.
    """
    if isinstance(node, Condition):
        # If the fact exists, return its confidence, otherwise 1.0 (though it shouldn't match if it doesn't exist)
        return fact_confidences.get(node.field, 1.0)

    if node.all is not None:
        if not node.all:
            return 1.0
        return min(calculate_precondition_confidence(item, fact_confidences) for item in node.all)

    if node.any is not None:
        if not node.any:
            return 1.0
        # Only take confidence of items that actually match/evaluate to True
        # If none match, max of empty is 0.0 or 1.0, let's return max of those matched or 1.0
        return max((calculate_precondition_confidence(item, fact_confidences) for item in node.any), default=1.0)

    if node.not_ is not None:
        # For negation, standard behavior is to keep confidence as 1.0 since it represents absence
        return 1.0

    return 1.0


class ExpertRuleEngine:
    def __init__(self, rules: List[Rule], max_iterations: int = 50):
        # Store rules sorted deterministically by priority (descending) then by rule_id (alphabetically)
        self.rules = sorted(rules, key=lambda r: (-r.priority, r.rule_id))
        self.max_iterations = max_iterations

    def run_inference(self, initial_facts: List[Fact]) -> InferenceResult:
        """
        Executes Forward Chaining inference starting with initial facts.
        """
        # Ensure initial facts are not mutated
        # We'll build a dictionary of fact keys to their values and confidences
        facts_dict = {f.key: f.value for f in initial_facts}
        fact_confidences = {f.key: f.confidence for f in initial_facts}

        # Check safety first on initial facts
        is_compromised, directive = inspect_safety_threats(facts_dict)
        if is_compromised and directive:
            return InferenceResult(
                status="SAFETY_HALT",
                derived_facts={},
                fired_rules=[],
                conflicts=[],
                explanation_trace=[
                    ExplanationTrace(
                        rule_id="SAFETY_INTERCEPTOR",
                        matched_conditions=[{"safety_alert": True}],
                        generated_conclusions=[{"field": "recommendation", "value": directive}],
                        source_reference="SAFETY_ENGINE",
                        confidence=1.0,
                        available_facts_snapshot=facts_dict,
                        explanation=directive
                    )
                ],
                confidence=1.0
            )

        # Registry for derived assertions to detect conflicts
        # Format: key -> List[Dict] where Dict has rule_id, value, explanation, source_reference, confidence
        derived_assertions: Dict[str, List[Dict[str, Any]]] = {}

        fired_rule_ids: List[str] = []
        explanation_traces: List[ExplanationTrace] = []

        iteration = 0
        new_fact_added = True

        while new_fact_added and iteration < self.max_iterations:
            new_fact_added = False
            iteration += 1

            for rule in self.rules:
                if not rule.enabled:
                    continue
                if rule.rule_id in fired_rule_ids:
                    continue

                # Evaluate preconditions
                if evaluate_group(rule.preconditions, facts_dict):
                    # Rule matched! Now fire conclusions
                    fired_rule_ids.append(rule.rule_id)

                    # Calculate preconditions confidence
                    pre_conf = calculate_precondition_confidence(rule.preconditions, fact_confidences)

                    # Track matched conditions for explanation
                    matched_conds = get_matched_conditions_trace(rule.preconditions, facts_dict)

                    rule_conclusions_trace = []

                    for conc in rule.conclusions:
                        # Compute conclusion confidence
                        conc_conf_mult = conc.confidence if conc.confidence is not None else 1.0
                        combined_conf = pre_conf * conc_conf_mult

                        # Append to derived assertions registry
                        assertion = {
                            "rule_id": rule.rule_id,
                            "value": conc.value,
                            "explanation": conc.explanation or rule.explanation,
                            "source_reference": rule.source_reference,
                            "confidence": combined_conf
                        }

                        if conc.field not in derived_assertions:
                            derived_assertions[conc.field] = []
                        derived_assertions[conc.field].append(assertion)

                        rule_conclusions_trace.append({
                            "field": conc.field,
                            "value": conc.value,
                            "confidence": combined_conf
                        })

                        # Check if this introduces a new fact or updates an existing one (with no conflict)
                        # If the key is already present in facts_dict:
                        # - If it has a different value, we have a potential conflict. We'll handle it via conflict detection.
                        # - If it has the same value, we can update confidence if the new confidence is higher.
                        if conc.field not in facts_dict:
                            facts_dict[conc.field] = conc.value
                            fact_confidences[conc.field] = combined_conf
                            new_fact_added = True
                        else:
                            # It exists. Let's see if the value is different
                            if facts_dict[conc.field] != conc.value:
                                # This is an active conflict! We record it, but we won't overwrite the original value
                                # in facts_dict yet, or we'll let conflict resolution handle it after iteration.
                                # To be safe and deterministic, let's mark that a new assertion has been recorded.
                                new_fact_added = True
                            else:
                                # Same value, check if confidence is higher
                                if combined_conf > fact_confidences[conc.field]:
                                    fact_confidences[conc.field] = combined_conf
                                    new_fact_added = True

                    # Generate explanation trace
                    trace = ExplanationTrace(
                        rule_id=rule.rule_id,
                        matched_conditions=matched_conds,
                        generated_conclusions=rule_conclusions_trace,
                        source_reference=rule.source_reference,
                        confidence=pre_conf,
                        available_facts_snapshot=dict(facts_dict),
                        explanation=rule.explanation
                    )
                    explanation_traces.append(trace)

                    # Inspect safety on newly derived facts
                    is_compromised, directive = inspect_safety_threats(facts_dict)
                    if is_compromised and directive:
                        return InferenceResult(
                            status="SAFETY_HALT",
                            derived_facts=facts_dict,
                            fired_rules=fired_rule_ids,
                            conflicts=[],
                            explanation_trace=explanation_traces + [
                                ExplanationTrace(
                                    rule_id="SAFETY_INTERCEPTOR",
                                    matched_conditions=[{"safety_alert": True}],
                                    generated_conclusions=[{"field": "recommendation", "value": directive}],
                                    source_reference="SAFETY_ENGINE",
                                    confidence=1.0,
                                    available_facts_snapshot=facts_dict,
                                    explanation=directive
                                )
                            ],
                            confidence=1.0
                        )

        # Detect any conflicts among derived assertions
        conflicts = detect_conflicts(derived_assertions)

        # Determine overall status
        if conflicts:
            status = "CONFLICT_DETECTED"
            # Remove conflicting keys from the final clean derived_facts dictionary to prevent corrupting inputs
            for c in conflicts:
                if c.fact_key in facts_dict:
                    del facts_dict[c.fact_key]
        elif iteration >= self.max_iterations:
            status = "MAX_ITERATIONS_REACHED"
        else:
            status = "SUCCESS"

        # Separate initial facts from derived facts
        initial_keys = {f.key for f in initial_facts}
        derived_facts_output = {
            k: v for k, v in facts_dict.items() if k not in initial_keys
        }

        # Calculate average confidence of derived facts (or 1.0 if none)
        derived_confidences = [
            fact_confidences[k] for k in derived_facts_output.keys()
        ]
        avg_confidence = (
            sum(derived_confidences) / len(derived_confidences)
            if derived_confidences
            else 1.0
        )

        return InferenceResult(
            status=status,
            derived_facts=derived_facts_output,
            fired_rules=fired_rule_ids,
            unresolved_goals=[],
            missing_facts=[],
            conflicts=conflicts,
            explanation_trace=explanation_traces,
            confidence=avg_confidence
        )

    def discover_backward_goals(self, target_goal: str, facts: Dict[str, Any]) -> BackwardGoalResult:
        """
        Backward chaining foundation:
        Finds rules that can generate target_goal, identifies known and missing preconditions.
        """
        # Find all rules that can conclude target_goal
        rules_found = []
        known_preconditions = set()
        missing_preconditions = set()
        rules_to_fire_for_missing = {}

        for rule in self.rules:
            if not rule.enabled:
                continue

            # Check if this rule concludes the target_goal
            concludes_goal = any(conc.field == target_goal for conc in rule.conclusions)
            if concludes_goal:
                rules_found.append(rule.rule_id)

                # Extract all referenced fields in preconditions
                referenced_fields = get_precondition_fields(rule.preconditions)

                for field in referenced_fields:
                    if field in facts:
                        known_preconditions.add(field)
                    else:
                        missing_preconditions.add(field)

                        # Find other rules that can generate this missing field recursively
                        other_rules = [
                            r.rule_id for r in self.rules
                            if r.enabled and any(c.field == field for c in r.conclusions)
                        ]
                        if other_rules:
                            rules_to_fire_for_missing[field] = other_rules

        return BackwardGoalResult(
            target_goal=target_goal,
            rules_found=rules_found,
            known_preconditions=sorted(list(known_preconditions)),
            missing_preconditions=sorted(list(missing_preconditions)),
            rules_to_fire_for_missing=rules_to_fire_for_missing
        )
