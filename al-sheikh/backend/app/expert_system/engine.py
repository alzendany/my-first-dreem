from typing import Any, Dict, List, Optional, Set, Tuple, Union
from pydantic import BaseModel, Field

from app.expert_system.facts import Fact
from app.expert_system.rule_parser import (
    Rule, Condition, ConditionGroup, evaluate_group, evaluate_condition
)
from app.expert_system.explanation import ExplanationTrace
from app.expert_system.conflict import Conflict, detect_conflicts
from app.expert_system.safety import inspect_safety_threats
from app.expert_system.models_2b import KnowledgeContext, MissingFact, InferenceSession

ENGINE_VERSION = "EDSS-CORE-2.1.0"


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
    missing_facts: List[Any] = Field(default_factory=list)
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
        return fact_confidences.get(node.field, 1.0)

    if node.all is not None:
        if not node.all:
            return 1.0
        return min(calculate_precondition_confidence(item, fact_confidences) for item in node.all)

    if node.any is not None:
        if not node.any:
            return 1.0
        return max((calculate_precondition_confidence(item, fact_confidences) for item in node.any), default=1.0)

    if node.not_ is not None:
        return 1.0

    return 1.0


class ExpertRuleEngine:
    def __init__(self, rules: List[Rule], max_iterations: int = 50):
        # Store rules sorted deterministically by priority (descending) then by rule_id (alphabetically)
        self.rules = sorted(rules, key=lambda r: (-r.priority, r.rule_id))
        self.max_iterations = max_iterations

    def check_rule_applicability(self, rule: Rule, context: Optional[KnowledgeContext]) -> Tuple[bool, str]:
        """
        Validates rule applicability based on execution context (e.g. scope, versions, periods).
        Returns (is_applicable, status/reason).
        """
        if not rule.enabled:
            return False, "DISABLED"

        if context is None:
            return True, "MATCHED"

        # Active rules list check
        if context.active_rules is not None:
            if rule.rule_id not in context.active_rules:
                return False, "DISABLED"

        # Geographic Scope Check
        # Rule scope has to match active geographic scope if not GLOBAL
        if rule.scope != "GLOBAL" and context.geographic_scope is not None:
            if rule.scope != context.geographic_scope:
                return False, f"NOT_APPLICABLE: Geographic scope mismatch (rule: '{rule.scope}', context: '{context.geographic_scope}')"

        # Metadata checks
        meta = rule.applicability_metadata or {}

        # Geographic scope in metadata
        meta_geo = meta.get("geographic_scope")
        if meta_geo is not None and context.geographic_scope is not None:
            if meta_geo != context.geographic_scope:
                return False, f"NOT_APPLICABLE: Geographic scope mismatch (rule meta: '{meta_geo}', context: '{context.geographic_scope}')"

        # Knowledge version
        meta_ver = meta.get("knowledge_version")
        if meta_ver is not None and context.knowledge_version is not None:
            if meta_ver != context.knowledge_version:
                return False, f"NOT_APPLICABLE: Knowledge version mismatch (rule: '{meta_ver}', context: '{context.knowledge_version}')"

        # Community
        meta_comm = meta.get("community")
        if meta_comm is not None and context.community is not None:
            if meta_comm != context.community:
                return False, f"NOT_APPLICABLE: Community mismatch (rule: '{meta_comm}', context: '{context.community}')"

        # Historical Period
        if context.historical_filtering_enabled:
            meta_hist = meta.get("historical_period")
            if meta_hist is not None and context.historical_period is not None:
                if meta_hist != context.historical_period:
                    return False, f"NOT_APPLICABLE: Historical period mismatch (rule: '{meta_hist}', context: '{context.historical_period}')"

        # Case Type
        meta_case = meta.get("case_type")
        if meta_case is not None and context.case_type is not None:
            if meta_case != context.case_type:
                return False, f"NOT_APPLICABLE: Case type mismatch (rule: '{meta_case}', context: '{context.case_type}')"

        return True, "MATCHED"

    def run_inference(self, initial_facts: List[Fact]) -> InferenceResult:
        """
        Executes Forward Chaining inference starting with initial facts. (Phase 2A Compatibility Method)
        """
        facts_dict = {f.key: f.value for f in initial_facts}
        fact_confidences = {f.key: f.confidence for f in initial_facts}

        # Safety check on initial facts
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

                if evaluate_group(rule.preconditions, facts_dict):
                    fired_rule_ids.append(rule.rule_id)
                    pre_conf = calculate_precondition_confidence(rule.preconditions, fact_confidences)
                    matched_conds = get_matched_conditions_trace(rule.preconditions, facts_dict)

                    rule_conclusions_trace = []
                    for conc in rule.conclusions:
                        conc_conf_mult = conc.confidence if conc.confidence is not None else 1.0
                        combined_conf = pre_conf * conc_conf_mult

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

                        if conc.field not in facts_dict:
                            facts_dict[conc.field] = conc.value
                            fact_confidences[conc.field] = combined_conf
                            new_fact_added = True
                        else:
                            if facts_dict[conc.field] != conc.value:
                                new_fact_added = True
                            else:
                                if combined_conf > fact_confidences[conc.field]:
                                    fact_confidences[conc.field] = combined_conf
                                    new_fact_added = True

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

        conflicts = detect_conflicts(derived_assertions)
        if conflicts:
            status = "CONFLICT_DETECTED"
            for c in conflicts:
                if c.fact_key in facts_dict:
                    del facts_dict[c.fact_key]
        elif iteration >= self.max_iterations:
            status = "MAX_ITERATIONS_REACHED"
        else:
            status = "SUCCESS"

        initial_keys = {f.key for f in initial_facts}
        derived_facts_output = {
            k: v for k, v in facts_dict.items() if k not in initial_keys
        }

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

    def run_inference_session(self, initial_facts: List[Fact], context: Optional[KnowledgeContext] = None, goals: Optional[List[str]] = None) -> InferenceSession:
        """
        Executes Forward Chaining inference within a structured Inference Session.
        Implements Phase 2B advanced capabilities (filtering, safety priority, provenance, and confidence propagation).
        """
        goals = goals or []
        facts_dict = {f.key: f.value for f in initial_facts}
        fact_confidences = {f.key: f.confidence for f in initial_facts}

        # Initialize rule status tracker
        rule_statuses: Dict[str, str] = {}
        blocked_rules_set: Set[str] = set()

        # Initialize provenance tracking
        provenance: Dict[str, Any] = {}
        for f in initial_facts:
            provenance[f.key] = {
                "fact_key": f.key,
                "rule_id": "INITIAL_FACT",
                "source_reference": f.source,
                "knowledge_version": context.knowledge_version if context else None,
                "custom_id": f.metadata.get("custom_id"),
                "combined_confidence": f.confidence,
                "dependencies": []
            }

        # Safety Check on Initial Facts
        is_compromised, directive = inspect_safety_threats(facts_dict)

        # Check for unknown critical safety facts in dangerous mediation contexts
        safety_facts = ["weapon_present", "immediate_threat", "coercion_detected", "danger_level"]
        missing_safety_facts = [sf for sf in safety_facts if sf not in facts_dict]

        has_dangerous_goal = any(
            any(k in g.lower() for k in ["reconcile", "recommendation", "mediation", "resolution", "agreement", "outcome", "dispute", "decision"])
            for g in goals
        )

        if missing_safety_facts and has_dangerous_goal and not is_compromised:
            # Mark goals as safety-blocked, prioritize safety facts
            # Do not produce a normal recommendation
            blocked_rules_list = []
            for r in self.rules:
                blocked_rules_list.append(r.rule_id)

            mfs = []
            for sf in sorted(missing_safety_facts):
                mfs.append(MissingFact(
                    fact_key=sf,
                    expected_values=[True],
                    required_by_rules=[],
                    importance=10000.0,
                    dependency_depth=0,
                    reason=f"Critical safety fact '{sf}' is unknown in a potentially dangerous mediation context.",
                    blocking_goals=goals
                ))

            return InferenceSession(
                initial_facts=initial_facts,
                derived_facts={},
                goals=goals,
                fired_rules=[],
                blocked_rules=blocked_rules_list,
                missing_facts=mfs,
                conflicts=[],
                provenance={},
                explanation_trace=[
                    ExplanationTrace(
                        rule_id="SAFETY_BLOCKED_UNCONFIRMED",
                        matched_conditions=[],
                        generated_conclusions=[],
                        source_reference="SAFETY_ENGINE",
                        confidence=1.0,
                        available_facts_snapshot=facts_dict,
                        explanation="Mediation goal requested but safety is unconfirmed. Halted until critical safety facts are verified."
                    )
                ],
                safety_state={"safety_blocked": True, "missing_safety_facts": missing_safety_facts},
                confidence=1.0,
                knowledge_version=context.knowledge_version if context else None,
                execution_metadata={"rule_statuses": rule_statuses},
                status="SAFETY_BLOCKED"
            )

        if is_compromised and directive:
            return InferenceSession(
                initial_facts=initial_facts,
                derived_facts={},
                goals=goals,
                fired_rules=[],
                blocked_rules=[r.rule_id for r in self.rules],
                missing_facts=[],
                conflicts=[],
                provenance={},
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
                safety_state={"safety_halt": True, "directive": directive},
                confidence=1.0,
                knowledge_version=context.knowledge_version if context else None,
                execution_metadata={"rule_statuses": rule_statuses},
                status="SAFETY_HALT"
            )

        # Context filter and pre-disable rules
        applicable_rules: List[Rule] = []
        for r in self.rules:
            is_app, reason = self.check_rule_applicability(r, context)
            rule_statuses[r.rule_id] = reason
            if not is_app:
                blocked_rules_set.add(r.rule_id)
            else:
                applicable_rules.append(r)

        derived_assertions: Dict[str, List[Dict[str, Any]]] = {}
        fired_rule_ids: List[str] = []
        explanation_traces: List[ExplanationTrace] = []

        iteration = 0
        new_fact_added = True

        while new_fact_added and iteration < self.max_iterations:
            new_fact_added = False
            iteration += 1

            for rule in applicable_rules:
                if rule.rule_id in fired_rule_ids:
                    continue

                if evaluate_group(rule.preconditions, facts_dict):
                    fired_rule_ids.append(rule.rule_id)
                    rule_statuses[rule.rule_id] = "FIRED"

                    # Calculate preconditions confidence
                    pre_conf = calculate_precondition_confidence(rule.preconditions, fact_confidences)

                    # Lookup source confidence from context
                    source_conf = 1.0
                    if rule.source_reference and context and context.source_metadata:
                        if rule.source_reference in context.source_metadata:
                            s_meta = context.source_metadata[rule.source_reference]
                            if isinstance(s_meta, dict):
                                source_conf = s_meta.get("confidence", 1.0)
                            elif isinstance(s_meta, (int, float)):
                                source_conf = float(s_meta)

                    matched_conds = get_matched_conditions_trace(rule.preconditions, facts_dict)
                    rule_conclusions_trace = []

                    for conc in rule.conclusions:
                        conc_conf_mult = conc.confidence if conc.confidence is not None else 1.0
                        combined_conf = pre_conf * conc_conf_mult * source_conf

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

                        # Provenance and database additions
                        precondition_keys = list(get_precondition_fields(rule.preconditions))
                        provenance[conc.field] = {
                            "fact_key": conc.field,
                            "rule_id": rule.rule_id,
                            "source_reference": rule.source_reference,
                            "knowledge_version": context.knowledge_version if context else None,
                            "custom_id": rule.applicability_metadata.get("custom_id") if rule.applicability_metadata else None,
                            "rule_priority": rule.priority,
                            "precondition_confidence": pre_conf,
                            "conclusion_confidence_multiplier": conc_conf_mult,
                            "source_confidence": source_conf,
                            "combined_confidence": combined_conf,
                            "dependencies": sorted(precondition_keys)
                        }

                        if conc.field not in facts_dict:
                            facts_dict[conc.field] = conc.value
                            fact_confidences[conc.field] = combined_conf
                            new_fact_added = True
                        else:
                            if facts_dict[conc.field] != conc.value:
                                new_fact_added = True
                            else:
                                if combined_conf > fact_confidences[conc.field]:
                                    fact_confidences[conc.field] = combined_conf
                                    new_fact_added = True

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

                    # Dynamic Safety Check
                    is_compromised, directive = inspect_safety_threats(facts_dict)
                    if is_compromised and directive:
                        return InferenceSession(
                            initial_facts=initial_facts,
                            derived_facts=facts_dict,
                            goals=goals,
                            fired_rules=fired_rule_ids,
                            blocked_rules=sorted(list(blocked_rules_set.union([r.rule_id for r in self.rules if r.rule_id not in fired_rule_ids]))),
                            missing_facts=[],
                            conflicts=[],
                            provenance=provenance,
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
                            safety_state={"safety_halt": True, "directive": directive},
                            confidence=1.0,
                            knowledge_version=context.knowledge_version if context else None,
                            execution_metadata={"rule_statuses": rule_statuses},
                            status="SAFETY_HALT"
                        )
                else:
                    # Preconditions did not evaluate to True. Track if some fact fields were missing
                    ref_fields = get_precondition_fields(rule.preconditions)
                    missing_fields = [f for f in ref_fields if f not in facts_dict]
                    if missing_fields:
                        rule_statuses[rule.rule_id] = "MISSING_FACTS"
                    else:
                        rule_statuses[rule.rule_id] = "CONDITIONS_NOT_MET"

        # Detect conflicts among assertions
        conflicts = detect_conflicts(derived_assertions)

        if conflicts:
            status = "CONFLICT_REQUIRES_HUMAN_REVIEW"
            for c in conflicts:
                # Set rule statuses as conflicted
                for cd in c.conflicts:
                    rule_statuses[cd.rule_id] = "CONFLICTED"
                if c.fact_key in facts_dict:
                    del facts_dict[c.fact_key]
        elif iteration >= self.max_iterations:
            status = "MAX_ITERATIONS_REACHED"
        else:
            status = "SUCCESS"

        initial_keys = {f.key for f in initial_facts}
        derived_facts_output = {
            k: v for k, v in facts_dict.items() if k not in initial_keys
        }

        # Calculate average confidence of derived facts
        derived_confidences = [
            fact_confidences[k] for k in derived_facts_output.keys()
        ]
        avg_confidence = (
            sum(derived_confidences) / len(derived_confidences)
            if derived_confidences
            else 1.0
        )

        # Track blocked rules (any rule that is disabled, not applicable, missing facts, etc.)
        for r_id, stat in rule_statuses.items():
            if stat in ["DISABLED", "MISSING_FACTS", "CONDITIONS_NOT_MET", "CONFLICTED"] or stat.startswith("NOT_APPLICABLE"):
                blocked_rules_set.add(r_id)

        # Backward goal missing facts and prioritization inside forward chain if goals provided
        mfs_output = []
        if goals:
            backward_analysis = self.analyze_backward_goals(goals, facts_dict, context)
            mfs_output = backward_analysis.get("missing_facts", [])

        # Ensure determinism in output order
        sorted_blocked_rules = sorted(list(blocked_rules_set))

        return InferenceSession(
            initial_facts=initial_facts,
            derived_facts=derived_facts_output,
            goals=goals,
            fired_rules=fired_rule_ids,
            blocked_rules=sorted_blocked_rules,
            missing_facts=mfs_output,
            conflicts=conflicts,
            provenance=provenance,
            explanation_trace=explanation_traces,
            safety_state={"safety_halt": False},
            confidence=avg_confidence,
            knowledge_version=context.knowledge_version if context else None,
            execution_metadata={"rule_statuses": rule_statuses, "iterations": iteration},
            status=status
        )

    def discover_backward_goals(self, target_goal: str, facts: Dict[str, Any]) -> BackwardGoalResult:
        """
        Backward chaining foundation: (Phase 2A Compatibility Method)
        Finds rules that can generate target_goal, identifies known and missing preconditions.
        """
        rules_found = []
        known_preconditions = set()
        missing_preconditions = set()
        rules_to_fire_for_missing = {}

        for rule in self.rules:
            if not rule.enabled:
                continue

            concludes_goal = any(conc.field == target_goal for conc in rule.conclusions)
            if concludes_goal:
                rules_found.append(rule.rule_id)
                referenced_fields = get_precondition_fields(rule.preconditions)

                for field in referenced_fields:
                    if field in facts:
                        known_preconditions.add(field)
                    else:
                        missing_preconditions.add(field)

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

    def analyze_backward_goals(self, target_goals: List[str], facts: Dict[str, Any], context: Optional[KnowledgeContext] = None) -> Dict[str, Any]:
        """
        Executes robust Goal-Oriented Backward Reasoning.
        Returns dependency graph, cycle detections, and detailed list of MissingFact objects.
        """
        dependency_graph = {
            "goals": target_goals,
            "fact_dependencies": {},  # fact_key -> list of rule_ids that conclude it
            "rule_dependencies": {},  # rule_id -> list of fact_keys required by it
            "cycle_detected": False,
            "cycles": []
        }

        # Dict mapping missing_fact_key -> {expected_values, required_by_rules, dependency_depth, blocking_goals}
        missing_facts_map: Dict[str, Dict[str, Any]] = {}
        known_preconditions_set: Set[str] = set()

        rules_by_id = {r.rule_id: r for r in self.rules}

        # Recursive trace of goals with cycle detection
        def trace_goal(goal_key: str, visited_facts: List[str], current_rules: List[str], depth: int, root_goal: str):
            if goal_key in facts:
                known_preconditions_set.add(goal_key)
                return

            if goal_key in visited_facts:
                # Cycle detected!
                dependency_graph["cycle_detected"] = True
                cycle_path = visited_facts[visited_facts.index(goal_key):] + [goal_key]
                if cycle_path not in dependency_graph["cycles"]:
                    dependency_graph["cycles"].append(cycle_path)
                return

            visited_facts.append(goal_key)

            # Find rules that conclude goal_key
            candidate_rules = []
            for r in self.rules:
                # Respect context filtering in backward analysis
                is_app, _ = self.check_rule_applicability(r, context)
                if not is_app:
                    continue

                if any(conc.field == goal_key for conc in r.conclusions):
                    candidate_rules.append(r)

            if goal_key not in dependency_graph["fact_dependencies"]:
                dependency_graph["fact_dependencies"][goal_key] = []

            for rule in candidate_rules:
                if rule.rule_id not in dependency_graph["fact_dependencies"][goal_key]:
                    dependency_graph["fact_dependencies"][goal_key].append(rule.rule_id)

                # Track rule dependency fields
                ref_fields = get_precondition_fields(rule.preconditions)
                dependency_graph["rule_dependencies"][rule.rule_id] = sorted(list(ref_fields))

                # Recursively inspect prerequisites
                for field in ref_fields:
                    if field not in facts:
                        # Record as missing fact
                        if field not in missing_facts_map:
                            missing_facts_map[field] = {
                                "expected_values": set(),
                                "required_by_rules": set(),
                                "dependency_depth": depth,
                                "blocking_goals": set()
                            }
                        # Extract expected values
                        expected = extract_expected_values_from_conditions(rule.preconditions, field)
                        missing_facts_map[field]["expected_values"].update(expected)
                        missing_facts_map[field]["required_by_rules"].add(rule.rule_id)
                        missing_facts_map[field]["blocking_goals"].add(root_goal)
                        # Keep track of minimum dependency depth
                        missing_facts_map[field]["dependency_depth"] = min(
                            missing_facts_map[field]["dependency_depth"], depth
                        )

                        # Recurse if there are rules that conclude this field
                        trace_goal(field, visited_facts, current_rules + [rule.rule_id], depth + 1, root_goal)
                    else:
                        known_preconditions_set.add(field)

            visited_facts.pop()

        for g in target_goals:
            trace_goal(g, [], [], 1, g)

        # Convert missing_facts_map to List[MissingFact]
        missing_facts_list = []
        for f_key, info in missing_facts_map.items():
            mf = MissingFact(
                fact_key=f_key,
                expected_values=sorted(list(info["expected_values"]), key=lambda x: str(x)),
                required_by_rules=sorted(list(info["required_by_rules"])),
                dependency_depth=info["dependency_depth"],
                reason=f"Required by rules {sorted(list(info['required_by_rules']))} to establish goals {sorted(list(info['blocking_goals']))}",
                blocking_goals=sorted(list(info["blocking_goals"]))
            )
            # Assign base importance / prioritization score
            mf.importance = self.compute_missing_fact_score(mf, rules_by_id)
            missing_facts_list.append(mf)

        # Sort missing facts deterministically by importance (descending) then by key (alphabetically)
        missing_facts_list = sorted(missing_facts_list, key=lambda mf: (-mf.importance, mf.fact_key))

        return {
            "dependency_graph": dependency_graph,
            "missing_facts": missing_facts_list,
            "known_preconditions": sorted(list(known_preconditions_set))
        }

    def compute_missing_fact_score(self, mf: MissingFact, rules_by_id: Dict[str, Rule]) -> float:
        """
        Determines the priority / importance score of a missing fact based on Phase 2B parameters.
        """
        # 1. Safety relevance boost (CRITICAL safety flags receive highest priority)
        is_safety_fact = mf.fact_key in {"weapon_present", "immediate_threat", "coercion_detected", "danger_level"}
        safety_boost = 10000.0 if is_safety_fact else 0.0

        # 2. Number of blocked goals
        blocked_goals_score = len(mf.blocking_goals) * 100.0

        # 3. Number of blocked rules
        blocked_rules_score = len(mf.required_by_rules) * 10.0

        # 4. Dependency depth (closer depth receives slightly higher priority to resolve fast)
        depth_score = max(0.0, 50.0 - mf.dependency_depth * 5.0)

        # 5. Rule Priority (highest rule priority requiring this fact)
        max_rule_priority = 0.0
        for r_id in mf.required_by_rules:
            rule = rules_by_id.get(r_id)
            if rule and rule.priority > max_rule_priority:
                max_rule_priority = float(rule.priority)

        return safety_boost + blocked_goals_score + blocked_rules_score + depth_score + max_rule_priority

    def prioritize_missing_facts(self, missing_facts: List[MissingFact]) -> List[Dict[str, Any]]:
        """
        Provides a ranked list of missing facts to identify the NEXT BEST QUESTION.
        """
        ranked = []
        for mf in missing_facts:
            ranked.append({
                "fact_key": mf.fact_key,
                "priority": int(mf.importance),
                "reason": mf.reason,
                "blocks_rules": mf.required_by_rules,
                "blocks_goals": mf.blocking_goals
            })
        # Sort by priority descending then fact_key ascending
        return sorted(ranked, key=lambda x: (-x["priority"], x["fact_key"]))


def extract_expected_values_from_conditions(node: Union[ConditionGroup, Condition], target_field: str) -> Set[Any]:
    """
    Traverses the preconditions to find the target_field and extract its expected value(s).
    """
    expected = set()
    if isinstance(node, Condition):
        if node.field == target_field and node.value is not None:
            if isinstance(node.value, list):
                for v in node.value:
                    expected.add(v)
            else:
                expected.add(node.value)
        return expected

    if node.all is not None:
        for item in node.all:
            expected.update(extract_expected_values_from_conditions(item, target_field))
    if node.any is not None:
        for item in node.any:
            expected.update(extract_expected_values_from_conditions(item, target_field))
    if node.not_ is not None:
        expected.update(extract_expected_values_from_conditions(node.not_, target_field))

    return expected
