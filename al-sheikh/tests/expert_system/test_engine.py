import pytest
from pydantic import ValidationError

from app.expert_system.facts import Fact
from app.expert_system.rule_parser import (
    Rule, Condition, ConditionGroup, Conclusion, parse_rule, evaluate_condition, evaluate_group
)
from app.expert_system.engine import ExpertRuleEngine, InferenceResult, BackwardGoalResult
from app.expert_system.safety import inspect_safety_threats


# =====================================================================
# A. FACT CREATION & B. FACT VALIDATION
# =====================================================================

def test_fact_creation_and_immutability():
    fact = Fact(key="demo_case", value="DEMO_VALUE", source="TEST_SOURCE", confidence=0.85)
    assert fact.key == "demo_case"
    assert fact.value == "DEMO_VALUE"
    assert fact.source == "TEST_SOURCE"
    assert fact.confidence == 0.85
    assert fact.metadata == {}

    # Immutable / frozen check
    with pytest.raises(ValidationError):
        # Trying to mutate a frozen model field raises ValidationError in Pydantic v2
        fact.confidence = 1.0  # type: ignore


def test_fact_confidence_out_of_bounds():
    with pytest.raises(ValidationError):
        Fact(key="demo_case", value="DEMO", source="TEST", confidence=-0.1)

    with pytest.raises(ValidationError):
        Fact(key="demo_case", value="DEMO", source="TEST", confidence=1.1)


# =====================================================================
# C. RULE VALIDATION & R. INVALID RULE REJECTION
# =====================================================================

def test_rule_parsing_and_validation():
    valid_rule_dict = {
        "rule_id": "DEMO-RULE-001",
        "scope": "DEMO_SCOPE",
        "preconditions": {
            "field": "case_type",
            "operator": "EQUALS",
            "value": "DEMO_CASE"
        },
        "conclusions": [
            {
                "field": "derived_outcome",
                "value": "DEMO_SUCCESS",
                "confidence": 0.9,
                "explanation": "Demo outcome achieved."
            }
        ],
        "priority": 10,
        "enabled": True,
        "explanation": "If case_type is DEMO_CASE, then outcome is DEMO_SUCCESS.",
        "source_reference": "DEMO-SOURCE-REF-001",
        "applicability_metadata": {"demo_flag": True}
    }

    rule = parse_rule(valid_rule_dict)
    assert rule.rule_id == "DEMO-RULE-001"
    assert rule.priority == 10
    assert rule.enabled is True
    assert rule.source_reference == "DEMO-SOURCE-REF-001"
    assert rule.conclusions[0].confidence == 0.9


def test_invalid_rule_rejections():
    # Missing rule_id
    invalid_dict_1 = {
        "preconditions": {"field": "x", "operator": "EQUALS", "value": 1},
        "conclusions": [{"field": "y", "value": 2}],
        "explanation": "Missing ID."
    }
    with pytest.raises(ValueError):
        parse_rule(invalid_dict_1)

    # Empty conclusions list
    invalid_dict_2 = {
        "rule_id": "DEMO-RULE-002",
        "preconditions": {"field": "x", "operator": "EQUALS", "value": 1},
        "conclusions": [],
        "explanation": "No conclusions."
    }
    with pytest.raises(ValueError):
        parse_rule(invalid_dict_2)


# =====================================================================
# S. UNKNOWN OPERATOR REJECTION
# =====================================================================

def test_unknown_operator_rejection():
    invalid_operator_dict = {
        "rule_id": "DEMO-RULE-003",
        "preconditions": {
            "field": "x",
            "operator": "SOME_FAKE_OPERATOR",
            "value": 1
        },
        "conclusions": [{"field": "y", "value": 2}],
        "explanation": "Fake operator."
    }
    with pytest.raises(ValueError) as excinfo:
        parse_rule(invalid_operator_dict)
    assert "Unsupported operator" in str(excinfo.value)


# =====================================================================
# D. EACH SUPPORTED OPERATOR
# =====================================================================

@pytest.mark.parametrize(
    "operator, fact_value, condition_value, expected",
    [
        ("EQUALS", "A", "A", True),
        ("EQUALS", "A", "B", False),
        ("NOT_EQUALS", "A", "B", True),
        ("NOT_EQUALS", "A", "A", False),
        ("CONTAINS", ["A", "B"], "A", True),
        ("CONTAINS", ["A", "B"], "C", False),
        ("CONTAINS", "Hello World", "World", True),
        ("NOT_CONTAINS", ["A", "B"], "C", True),
        ("NOT_CONTAINS", ["A", "B"], "A", False),
        ("GREATER_THAN", 10, 5, True),
        ("GREATER_THAN", 5, 10, False),
        ("GREATER_OR_EQUAL", 10, 10, True),
        ("GREATER_OR_EQUAL", 5, 10, False),
        ("LESS_THAN", 5, 10, True),
        ("LESS_THAN", 10, 5, False),
        ("LESS_OR_EQUAL", 10, 10, True),
        ("LESS_OR_EQUAL", 11, 10, False),
        ("IN", "A", ["A", "B"], True),
        ("IN", "C", ["A", "B"], False),
        ("NOT_IN", "C", ["A", "B"], True),
        ("NOT_IN", "A", ["A", "B"], False),
        ("EXISTS", "any_value", None, True),  # Handled specially
        ("NOT_EXISTS", None, None, True),      # Handled specially
    ]
)
def test_operators_evaluation(operator, fact_value, condition_value, expected):
    cond = Condition(field="test_field", operator=operator, value=condition_value)

    # Setup facts dict
    facts = {}
    if operator != "NOT_EXISTS":
        if fact_value is not None:
            facts["test_field"] = fact_value

    assert evaluate_condition(cond, facts) == expected


# =====================================================================
# E. ALL conditions, F. ANY conditions, G. NOT conditions
# =====================================================================

def test_logical_groups_evaluation():
    # ALL group: both x == 1 and y == 2
    all_group = ConditionGroup(
        all=[
            Condition(field="x", operator="EQUALS", value=1),
            Condition(field="y", operator="EQUALS", value=2)
        ]
    )
    assert evaluate_group(all_group, {"x": 1, "y": 2}) is True
    assert evaluate_group(all_group, {"x": 1, "y": 3}) is False

    # ANY group: either x == 1 or y == 2
    any_group = ConditionGroup(
        any=[
            Condition(field="x", operator="EQUALS", value=1),
            Condition(field="y", operator="EQUALS", value=2)
        ]
    )
    assert evaluate_group(any_group, {"x": 1, "y": 99}) is True
    assert evaluate_group(any_group, {"x": 99, "y": 2}) is True
    assert evaluate_group(any_group, {"x": 99, "y": 99}) is False

    # NOT group: not (x == 1)
    not_group = ConditionGroup(
        not_=Condition(field="x", operator="EQUALS", value=1)
    )
    assert evaluate_group(not_group, {"x": 2}) is True
    assert evaluate_group(not_group, {"x": 1}) is False


# =====================================================================
# H. FORWARD CHAINING & I. MULTI-STEP FORWARD CHAINING
# =====================================================================

def test_forward_chaining_basic_and_multi_step():
    # Rule 1: case_type == "DEMO" -> stage = "STAGE_1"
    rule1 = Rule(
        rule_id="RULE-1",
        preconditions=Condition(field="case_type", operator="EQUALS", value="DEMO"),
        conclusions=[Conclusion(field="stage", value="STAGE_1")],
        explanation="Sets stage to STAGE_1 if case_type is DEMO."
    )
    # Rule 2: stage == "STAGE_1" -> status = "READY_FOR_DEMO_MEDIATION"
    rule2 = Rule(
        rule_id="RULE-2",
        preconditions=Condition(field="stage", operator="EQUALS", value="STAGE_1"),
        conclusions=[Conclusion(field="status", value="READY_FOR_DEMO_MEDIATION")],
        explanation="Prepares status if stage is STAGE_1."
    )

    engine = ExpertRuleEngine(rules=[rule1, rule2])

    # Input facts
    initial = [Fact(key="case_type", value="DEMO", source="INPUT", confidence=1.0)]

    result = engine.run_inference(initial)

    assert result.status == "SUCCESS"
    assert "stage" in result.derived_facts
    assert result.derived_facts["stage"] == "STAGE_1"
    assert "status" in result.derived_facts
    assert result.derived_facts["status"] == "READY_FOR_DEMO_MEDIATION"
    assert "RULE-1" in result.fired_rules
    assert "RULE-2" in result.fired_rules


# =====================================================================
# J. LOOP PROTECTION
# =====================================================================

def test_loop_protection():
    # Infinite loop rules: Rule A asserts B, Rule B asserts A
    rule_a = Rule(
        rule_id="LOOP-A",
        preconditions=Condition(field="fact_b", operator="EQUALS", value=True),
        conclusions=[Conclusion(field="fact_a", value=True)],
        explanation="Loop A explanation."
    )
    rule_b = Rule(
        rule_id="LOOP-B",
        preconditions=Condition(field="fact_a", operator="EQUALS", value=True),
        conclusions=[Conclusion(field="fact_b", value=True)],
        explanation="Loop B explanation."
    )

    # Let's run with low max_iterations to test loop protection terminates quickly
    engine = ExpertRuleEngine(rules=[rule_a, rule_b], max_iterations=5)

    initial = [
        Fact(key="fact_b", value=True, source="INPUT", confidence=1.0)
    ]

    result = engine.run_inference(initial)
    # Both will fire exactly once, then no *new* facts are added, so it terminates normally!
    assert result.status == "SUCCESS"
    assert result.derived_facts["fact_a"] is True
    assert len(result.fired_rules) == 2


# =====================================================================
# K. BACKWARD GOAL DISCOVERY & L. MISSING FACT DETECTION
# =====================================================================

def test_backward_goal_discovery():
    rule_a = Rule(
        rule_id="RULE-A",
        preconditions=Condition(field="has_witness", operator="EQUALS", value=True),
        conclusions=[Conclusion(field="evidence_level", value="DEMO_SUPPORTED")],
        explanation="A"
    )
    rule_b = Rule(
        rule_id="RULE-B",
        preconditions=Condition(field="has_written_contract", operator="EQUALS", value=True),
        conclusions=[Conclusion(field="evidence_level", value="DEMO_VERIFIED")],
        explanation="B"
    )

    engine = ExpertRuleEngine(rules=[rule_a, rule_b])

    # Current state: we have witness but not written contract
    current_facts = {"has_witness": True}

    discovery = engine.discover_backward_goals(target_goal="evidence_level", facts=current_facts)

    assert discovery.target_goal == "evidence_level"
    assert "RULE-A" in discovery.rules_found
    assert "RULE-B" in discovery.rules_found

    # "has_witness" is in facts, so it's a known precondition
    assert "has_witness" in discovery.known_preconditions
    # "has_written_contract" is NOT in facts, so it is missing
    assert "has_written_contract" in discovery.missing_preconditions


# =====================================================================
# M. EXPLANATION TRACE
# =====================================================================

def test_explanation_trace():
    rule = Rule(
        rule_id="EXPLAIN-001",
        preconditions=Condition(field="temperature", operator="GREATER_THAN", value=30),
        conclusions=[Conclusion(field="weather", value="HOT", confidence=0.9)],
        explanation="High temperature indicates hot weather.",
        source_reference="DEMO-WEATHER-SOURCE"
    )

    engine = ExpertRuleEngine(rules=[rule])
    initial = [Fact(key="temperature", value=35, source="THERMOMETER", confidence=1.0)]

    result = engine.run_inference(initial)

    assert result.status == "SUCCESS"
    assert len(result.explanation_trace) == 1

    trace = result.explanation_trace[0]
    assert trace.rule_id == "EXPLAIN-001"
    assert trace.source_reference == "DEMO-WEATHER-SOURCE"
    assert trace.explanation == "High temperature indicates hot weather."
    assert len(trace.matched_conditions) == 1
    assert trace.matched_conditions[0]["field"] == "temperature"
    assert trace.matched_conditions[0]["actual_value"] == 35
    assert trace.matched_conditions[0]["matched"] is True


# =====================================================================
# N. CONFLICT DETECTION
# =====================================================================

def test_conflict_detection():
    # Two rules asserting incompatible values for key "resolution"
    rule_mediator = Rule(
        rule_id="RULE-MEDIATE",
        preconditions=Condition(field="has_agreement", operator="EQUALS", value=True),
        conclusions=[Conclusion(field="resolution", value="DEMO_RESOLVED")],
        explanation="Mediate if there is agreement.",
        source_reference="MEDIATOR-REF-1"
    )
    rule_court = Rule(
        rule_id="RULE-COURT",
        preconditions=Condition(field="has_agreement", operator="EQUALS", value=True),
        conclusions=[Conclusion(field="resolution", value="DEMO_COURT")],
        explanation="Court option.",
        source_reference="COURT-REF-2"
    )

    engine = ExpertRuleEngine(rules=[rule_mediator, rule_court])

    initial = [Fact(key="has_agreement", value=True, source="INPUT", confidence=1.0)]

    result = engine.run_inference(initial)

    assert result.status == "CONFLICT_DETECTED"
    assert len(result.conflicts) == 1

    conflict = result.conflicts[0]
    assert conflict.fact_key == "resolution"
    assert len(conflict.conflicts) == 2

    # Both rules' details must be preserved
    rule_ids = [c.rule_id for c in conflict.conflicts]
    assert "RULE-MEDIATE" in rule_ids
    assert "RULE-COURT" in rule_ids

    explanations = [c.explanation for c in conflict.conflicts]
    assert "Mediate if there is agreement." in explanations
    assert "Court option." in explanations

    sources = [c.source_reference for c in conflict.conflicts]
    assert "MEDIATOR-REF-1" in sources
    assert "COURT-REF-2" in sources


# =====================================================================
# O. SAFETY INTERCEPTION
# =====================================================================

@pytest.mark.parametrize(
    "safety_fact_key, safety_fact_value",
    [
        ("danger_level", "LIFE_THREAT"),
        ("danger_level", "CRIMINAL"),
        ("danger_level", "RISK_OF_COERCION"),
        ("weapon_present", True),
        ("immediate_threat", True),
        ("coercion_detected", True),
    ]
)
def test_safety_interception(safety_fact_key, safety_fact_value):
    rule = Rule(
        rule_id="NORMAL-RECONCILE",
        preconditions=Condition(field="has_agreement", operator="EQUALS", value=True),
        conclusions=[Conclusion(field="recommendation", value="DEMO_RECONCILE")],
        explanation="Reconcile normal."
    )

    engine = ExpertRuleEngine(rules=[rule])

    initial = [
        Fact(key="has_agreement", value=True, source="INPUT", confidence=1.0),
        Fact(key=safety_fact_key, value=safety_fact_value, source="INPUT", confidence=1.0)
    ]

    result = engine.run_inference(initial)

    assert result.status == "SAFETY_HALT"
    # Normal recommendation must not be generated
    assert "recommendation" not in result.derived_facts or result.derived_facts.get("recommendation") != "DEMO_RECONCILE"
    # Ensure there's a safety interceptor trace and directive
    assert len(result.explanation_trace) >= 1
    safety_trace = result.explanation_trace[-1]
    assert safety_trace.rule_id == "SAFETY_INTERCEPTOR"
    assert "تنبيه أمني" in safety_trace.explanation


# =====================================================================
# P. CONFIDENCE CALCULATION
# =====================================================================

def test_confidence_calculations():
    # Preconditions: fact A (conf 0.8) and fact B (conf 0.9)
    # Conclusion confidence multiplier: 0.95
    # Result confidence should be min(0.8, 0.9) * 0.95 = 0.8 * 0.95 = 0.76
    rule = Rule(
        rule_id="CONF-RULE",
        preconditions=ConditionGroup(
            all=[
                Condition(field="fact_a", operator="EQUALS", value=True),
                Condition(field="fact_b", operator="EQUALS", value=True)
            ]
        ),
        conclusions=[Conclusion(field="fact_c", value="DERIVED", confidence=0.95)],
        explanation="Confidence calculations rule."
    )

    engine = ExpertRuleEngine(rules=[rule])

    initial = [
        Fact(key="fact_a", value=True, source="INPUT", confidence=0.8),
        Fact(key="fact_b", value=True, source="INPUT", confidence=0.9)
    ]

    result = engine.run_inference(initial)

    assert result.status == "SUCCESS"
    assert result.derived_facts["fact_c"] == "DERIVED"
    # Individual derived fact confidence can be extracted or evaluated via trace
    trace = result.explanation_trace[0]
    assert pytest.approx(trace.generated_conclusions[0]["confidence"], rel=1e-5) == 0.76


# =====================================================================
# Q. DETERMINISTIC REPEATED EXECUTION
# =====================================================================

def test_deterministic_repeated_execution():
    rule1 = Rule(
        rule_id="A-RULE",
        priority=5,
        preconditions=Condition(field="input_val", operator="EQUALS", value=1),
        conclusions=[Conclusion(field="derived_1", value="X")],
        explanation="Rule A"
    )
    rule2 = Rule(
        rule_id="B-RULE",
        priority=10,  # higher priority
        preconditions=Condition(field="input_val", operator="EQUALS", value=1),
        conclusions=[Conclusion(field="derived_2", value="Y")],
        explanation="Rule B"
    )

    engine = ExpertRuleEngine(rules=[rule1, rule2])
    initial = [Fact(key="input_val", value=1, source="INPUT", confidence=1.0)]

    res1 = engine.run_inference(initial)
    res2 = engine.run_inference(initial)
    res3 = engine.run_inference(initial)

    assert res1.model_dump() == res2.model_dump()
    assert res2.model_dump() == res3.model_dump()

    # Priority sorting ensures RULE-B is evaluated and fired first!
    assert res1.fired_rules == ["B-RULE", "A-RULE"]


# =====================================================================
# T. NO EVAL/EXEC EXECUTION
# =====================================================================

def test_no_eval_or_exec():
    # Read the engine code to verify no dynamic Python eval or exec is present
    import pathlib
    import app.expert_system as es

    es_dir = pathlib.Path(es.__file__).parent
    for py_file in es_dir.glob("*.py"):
        content = py_file.read_text()
        assert "eval(" not in content, f"eval() found in {py_file.name}"
        assert "exec(" not in content, f"exec() found in {py_file.name}"
