import pytest
from app.expert_system.facts import Fact
from app.expert_system.rule_parser import Rule, Condition, Conclusion
from app.expert_system.engine import ExpertRuleEngine
from app.expert_system.safety import SafetyEngine, SafetyResult
from app.expert_system.conflict import ConflictResolutionEngine
from app.expert_system.explanation import ExplanationEngine
from app.expert_system.composer import RecommendationComposer, Recommendation, HumanReviewResult
from app.expert_system.models_2b import KnowledgeContext

def test_safe_path():
    # Arrange
    rule = Rule(
        rule_id="RULE-DEMO-SAFE",
        preconditions=Condition(field="has_contract", operator="EQUALS", value=True),
        conclusions=[Conclusion(field="recommendation", value="DEMO_RESOLVE_PEACEFULLY")],
        explanation="Mediation based on written contract.",
        source_reference="SOURCE-CONTRACT-GUIDE"
    )
    engine = ExpertRuleEngine(rules=[rule])
    composer = RecommendationComposer(engine, confidence_threshold=0.6)

    initial = [
        Fact(key="has_contract", value=True, source="INPUT", confidence=0.9),
        Fact(key="weapon_present", value=False, source="INPUT", confidence=1.0),
        Fact(key="immediate_threat", value=False, source="INPUT", confidence=1.0),
        Fact(key="coercion_detected", value=False, source="INPUT", confidence=1.0),
        Fact(key="danger_level", value="SAFE", source="INPUT", confidence=1.0)
    ]

    # Act
    res = composer.compose_recommendation(initial, goals=["recommendation"])

    # Assert
    assert res.session_status == "SUCCESS"
    assert res.recommendation is not None
    assert res.recommendation.recommendation_type == "DEMO_RESOLVE_PEACEFULLY"
    assert res.recommendation.safety_status == "SAFE"
    assert res.recommendation.review_required is False
    assert res.human_review is None

    # Trace check
    trace = res.explanation_trace
    assert trace is not None
    assert trace.safety_check["level"] == "SAFE"
    assert len(trace.matched_rules) == 1
    assert trace.matched_rules[0]["rule_id"] == "RULE-DEMO-SAFE"

def test_risk_warning_path():
    # Arrange
    rule = Rule(
        rule_id="RULE-DEMO-RISK",
        preconditions=Condition(field="has_dispute", operator="EQUALS", value=True),
        conclusions=[Conclusion(field="recommendation", value="DEMO_PROCEED_WITH_CAUTION")],
        explanation="Risk warning present.",
        source_reference="SOURCE-RISK-GUIDE"
    )
    engine = ExpertRuleEngine(rules=[rule])
    composer = RecommendationComposer(engine, confidence_threshold=0.5)

    initial = [
        Fact(key="has_dispute", value=True, source="INPUT", confidence=0.8),
        # Risk indicators
        Fact(key="revenge_risk", value=True, source="INPUT", confidence=1.0),
        Fact(key="weapon_present", value=False, source="INPUT", confidence=1.0),
        Fact(key="immediate_threat", value=False, source="INPUT", confidence=1.0),
        Fact(key="coercion_detected", value=False, source="INPUT", confidence=1.0),
        Fact(key="danger_level", value="SAFE", source="INPUT", confidence=1.0)
    ]

    # Act
    res = composer.compose_recommendation(initial, goals=["recommendation"])

    # Assert
    assert res.session_status == "SUCCESS"
    assert res.recommendation is not None
    assert res.recommendation.recommendation_type == "DEMO_PROCEED_WITH_CAUTION"
    assert res.recommendation.safety_status == "RISK"
    assert res.recommendation.blocked_by is None

def test_critical_path_halt():
    # Arrange
    rule = Rule(
        rule_id="RULE-DEMO-CRIT",
        preconditions=Condition(field="has_contract", operator="EQUALS", value=True),
        conclusions=[Conclusion(field="recommendation", value="DEMO_PROCEED")],
        explanation="Critical safety halt."
    )
    engine = ExpertRuleEngine(rules=[rule])
    composer = RecommendationComposer(engine)

    initial = [
        Fact(key="has_contract", value=True, source="INPUT", confidence=1.0),
        # Trigger critical threat indicator
        Fact(key="weapon_present", value=True, source="INPUT", confidence=1.0)
    ]

    # Act
    res = composer.compose_recommendation(initial, goals=["recommendation"])

    # Assert
    assert res.session_status == "SAFETY_HALT"
    assert res.recommendation is not None
    assert res.recommendation.recommendation_type == "SAFETY_HALT"
    assert res.recommendation.blocked_by == "SAFETY_ENGINE"
    assert res.recommendation.safety_status == "CRITICAL"
    assert res.recommendation.review_required is True

    assert res.human_review is not None
    assert "Immediate safety threat" in res.human_review.unresolved_issues[0]
    assert len(res.explanation_trace.matched_rules) == 0

def test_forbidden_recommendation_filtering():
    # Arrange
    rule = Rule(
        rule_id="RULE-VIOLATOR",
        preconditions=Condition(field="x", operator="EQUALS", value=1),
        # This conclusion contains a forbidden word "revenge"
        conclusions=[Conclusion(field="recommendation", value="We suggest escalation and revenge.")],
        explanation="Violates safety guidelines."
    )
    engine = ExpertRuleEngine(rules=[rule])
    composer = RecommendationComposer(engine)

    initial = [
        Fact(key="x", value=1, source="INPUT", confidence=1.0),
        Fact(key="weapon_present", value=False, source="INPUT", confidence=1.0),
        Fact(key="immediate_threat", value=False, source="INPUT", confidence=1.0),
        Fact(key="coercion_detected", value=False, source="INPUT", confidence=1.0),
        Fact(key="danger_level", value="SAFE", source="INPUT", confidence=1.0)
    ]

    # Act
    res = composer.compose_recommendation(initial, goals=["recommendation"])

    # Assert
    assert res.session_status == "SAFETY_HALT"
    assert res.recommendation is not None
    assert res.recommendation.recommendation_type == "SAFETY_HALT"
    assert res.recommendation.blocked_by == "SAFETY_FORBIDDEN_CONTENT"
    assert "violence" in res.recommendation.explanation or "revenge" in res.recommendation.explanation or "Endorsement" in res.recommendation.explanation

def test_conflict_detection_and_classification():
    # Arrange
    r_sanaa = Rule(
        rule_id="RULE-SANAA",
        scope="SANAA",
        preconditions=Condition(field="input_val", operator="EQUALS", value=1),
        conclusions=[Conclusion(field="outcome", value="SANAA_RESULT")],
        explanation="Sanaa outcome",
        source_reference="SOURCE-S"
    )
    r_aden = Rule(
        rule_id="RULE-ADEN",
        scope="ADEN",
        preconditions=Condition(field="input_val", operator="EQUALS", value=1),
        conclusions=[Conclusion(field="outcome", value="ADEN_RESULT")],
        explanation="Aden outcome",
        source_reference="SOURCE-A"
    )
    engine = ExpertRuleEngine(rules=[r_sanaa, r_aden])
    composer = RecommendationComposer(engine)

    # Provide both rules as applicable by not passing scope filter, causing conflict
    initial = [
        Fact(key="input_val", value=1, source="INPUT", confidence=1.0),
        Fact(key="weapon_present", value=False, source="INPUT", confidence=1.0),
        Fact(key="immediate_threat", value=False, source="INPUT", confidence=1.0),
        Fact(key="coercion_detected", value=False, source="INPUT", confidence=1.0),
        Fact(key="danger_level", value="SAFE", source="INPUT", confidence=1.0)
    ]

    # Act
    res = composer.compose_recommendation(initial, goals=["outcome"])

    # Assert
    assert res.session_status == "BLOCKED_BY_CONFLICT"
    assert res.recommendation.review_required is True
    assert res.recommendation.blocked_by == "CONFLICT"

    assert res.human_review is not None
    assert len(res.human_review.conflicting_evidence) >= 1
    conflict = res.human_review.conflicting_evidence[0]
    assert conflict["fact_key"] == "outcome"
    assert conflict["conflict_type"] == "geographic conflict"
    assert conflict["rule_a"] in ["RULE-SANAA", "RULE-ADEN"]
    assert conflict["rule_b"] in ["RULE-SANAA", "RULE-ADEN"]

def test_human_review_insufficient_confidence_trigger():
    # Arrange
    rule = Rule(
        rule_id="RULE-LOW-CONF",
        preconditions=Condition(field="x", operator="EQUALS", value=1),
        # Set low confidence multiplier
        conclusions=[Conclusion(field="recommendation", value="PROCEED", confidence=0.4)],
        explanation="Low confidence rule."
    )
    engine = ExpertRuleEngine(rules=[rule])
    # threshold is 0.7
    composer = RecommendationComposer(engine, confidence_threshold=0.7)

    initial = [
        Fact(key="x", value=1, source="INPUT", confidence=1.0),
        Fact(key="weapon_present", value=False, source="INPUT", confidence=1.0),
        Fact(key="immediate_threat", value=False, source="INPUT", confidence=1.0),
        Fact(key="coercion_detected", value=False, source="INPUT", confidence=1.0),
        Fact(key="danger_level", value="SAFE", source="INPUT", confidence=1.0)
    ]

    # Act
    res = composer.compose_recommendation(initial, goals=["recommendation"])

    # Assert
    assert res.session_status == "BLOCKED_BY_INSUFFICIENT_CONFIDENCE"
    assert res.recommendation.review_required is True
    assert res.recommendation.blocked_by == "INSUFFICIENT_CONFIDENCE"
    assert res.human_review is not None
    assert "confidence" in res.human_review.unresolved_issues[0]

def test_deterministic_execution_trace():
    # Arrange
    rule = Rule(
        rule_id="RULE-DET",
        preconditions=Condition(field="x", operator="EQUALS", value=1),
        conclusions=[Conclusion(field="recommendation", value="DET_RESULT")],
        explanation="Deterministic rule."
    )
    engine = ExpertRuleEngine(rules=[rule])
    composer = RecommendationComposer(engine)
    initial = [
        Fact(key="x", value=1, source="INPUT", confidence=1.0),
        Fact(key="weapon_present", value=False, source="INPUT", confidence=1.0),
        Fact(key="immediate_threat", value=False, source="INPUT", confidence=1.0),
        Fact(key="coercion_detected", value=False, source="INPUT", confidence=1.0),
        Fact(key="danger_level", value="SAFE", source="INPUT", confidence=1.0)
    ]

    # Act
    res1 = composer.compose_recommendation(initial, goals=["recommendation"])
    res2 = composer.compose_recommendation(initial, goals=["recommendation"])

    # Assert
    d1 = res1.model_dump()
    d2 = res2.model_dump()
    # ignore randomized recommendation_id
    d1["recommendation"]["recommendation_id"] = "REC-DUMMY"
    d2["recommendation"]["recommendation_id"] = "REC-DUMMY"
    # also ignore trace recommendation final_recommendation ID if any
    if d1["explanation_trace"] and d1["explanation_trace"]["final_recommendation"]:
        d1["explanation_trace"]["final_recommendation"]["recommendation_id"] = "REC-DUMMY"
    if d2["explanation_trace"] and d2["explanation_trace"]["final_recommendation"]:
        d2["explanation_trace"]["final_recommendation"]["recommendation_id"] = "REC-DUMMY"

    assert d1 == d2

def test_hierarchical_trace_structure_and_provenance():
    # Arrange
    rule = Rule(
        rule_id="RULE-A",
        preconditions=Condition(field="x", operator="EQUALS", value=1),
        conclusions=[Conclusion(field="recommendation", value="RESULT", confidence=0.9)],
        explanation="Hierarchical test rule.",
        source_reference="SOURCE-XYZ"
    )
    engine = ExpertRuleEngine(rules=[rule])
    composer = RecommendationComposer(engine)

    context = KnowledgeContext(
        geographic_scope="GLOBAL",
        historical_period="MODERN",
        source_metadata={"SOURCE-XYZ": {"confidence": 0.95}}
    )

    initial = [
        Fact(key="x", value=1, source="INPUT", confidence=0.8),
        Fact(key="weapon_present", value=False, source="INPUT", confidence=1.0),
        Fact(key="immediate_threat", value=False, source="INPUT", confidence=1.0),
        Fact(key="coercion_detected", value=False, source="INPUT", confidence=1.0),
        Fact(key="danger_level", value="SAFE", source="INPUT", confidence=1.0)
    ]

    # Act
    res = composer.compose_recommendation(initial, context=context, goals=["recommendation"])

    # Assert
    trace = res.explanation_trace
    assert trace is not None
    # Trace input facts
    assert len(trace.input_facts) == 5
    input_keys = [f["key"] for f in trace.input_facts]
    assert "x" in input_keys
    # Trace matched rules
    assert len(trace.matched_rules) == 1
    assert trace.matched_rules[0]["rule_id"] == "RULE-A"
    # Scope metadata preserved
    assert trace.geographic_scope == "GLOBAL"
    assert trace.historical_period == "MODERN"

    # Confidence calculation: 0.8 (precondition) * 0.9 (conclusion multiplier) * 0.95 (source confidence) = 0.684
    assert pytest.approx(res.recommendation.confidence, rel=1e-5) == 0.684
