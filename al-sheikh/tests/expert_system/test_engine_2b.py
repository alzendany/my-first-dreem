import pytest
from pydantic import ValidationError

from app.expert_system.facts import Fact
from app.expert_system.rule_parser import Rule, Condition, ConditionGroup, Conclusion, parse_rule
from app.expert_system.engine import ExpertRuleEngine, InferenceResult, BackwardGoalResult
from app.expert_system.models_2b import KnowledgeContext, MissingFact, InferenceSession


# =====================================================================
# SYNTHETIC RULE SET FIXTURES (DEMO/TEST ONLY)
# =====================================================================

@pytest.fixture
def test_rules_chain_a_to_goal():
    """
    Synthetic demo rules: FACT-A -> RULE-001 -> FACT-B -> RULE-002 -> FACT-C -> RULE-003 -> GOAL
    """
    r1 = Rule(
        rule_id="RULE-001",
        preconditions=Condition(field="fact_a", operator="EQUALS", value="YES"),
        conclusions=[Conclusion(field="fact_b", value="YES", confidence=0.9)],
        explanation="Synthetic Rule 1: Sets fact_b if fact_a is YES",
        applicability_metadata={"custom_id": "CUSTOM-001", "knowledge_version": "1.0.0"}
    )
    r2 = Rule(
        rule_id="RULE-002",
        preconditions=Condition(field="fact_b", operator="EQUALS", value="YES"),
        conclusions=[Conclusion(field="fact_c", value="YES", confidence=0.85)],
        explanation="Synthetic Rule 2: Sets fact_c if fact_b is YES",
        applicability_metadata={"custom_id": "CUSTOM-002", "knowledge_version": "1.0.0"}
    )
    r3 = Rule(
        rule_id="RULE-003",
        preconditions=Condition(field="fact_c", operator="EQUALS", value="YES"),
        conclusions=[Conclusion(field="goal_fact", value="ACHIEVED", confidence=0.95)],
        explanation="Synthetic Rule 3: Sets goal_fact if fact_c is YES",
        applicability_metadata={"custom_id": "CUSTOM-003", "knowledge_version": "1.0.0"}
    )
    return [r1, r2, r3]


# =====================================================================
# A. MULTI-STEP FORWARD CHAIN
# =====================================================================

def test_multi_step_forward_chain(test_rules_chain_a_to_goal):
    engine = ExpertRuleEngine(rules=test_rules_chain_a_to_goal)
    initial = [Fact(key="fact_a", value="YES", source="TEST_SOURCE", confidence=1.0)]

    session = engine.run_inference_session(
        initial_facts=initial,
        context=KnowledgeContext(knowledge_version="1.0.0", geographic_scope="GLOBAL"),
        goals=["goal_fact"]
    )

    assert session.status == "SUCCESS"
    assert session.derived_facts["fact_b"] == "YES"
    assert session.derived_facts["fact_c"] == "YES"
    assert session.derived_facts["goal_fact"] == "ACHIEVED"
    assert "RULE-001" in session.fired_rules
    assert "RULE-002" in session.fired_rules
    assert "RULE-003" in session.fired_rules


# =====================================================================
# B. MULTI-LEVEL BACKWARD CHAIN & C. MISSING FACT DETECTION & D. DEPENDENCY GRAPH & E. CYCLE DETECTION
# =====================================================================

def test_multi_level_backward_chain_and_dependency_graph(test_rules_chain_a_to_goal):
    engine = ExpertRuleEngine(rules=test_rules_chain_a_to_goal)

    # Empty initial facts
    analysis = engine.analyze_backward_goals(
        target_goals=["goal_fact"],
        facts={},
        context=KnowledgeContext(knowledge_version="1.0.0")
    )

    # Check missing facts detected
    mfs = {mf.fact_key: mf for mf in analysis["missing_facts"]}
    assert "fact_a" in mfs
    assert "fact_b" in mfs
    assert "fact_c" in mfs

    # Expected values
    assert mfs["fact_a"].expected_values == ["YES"]

    # Required by rules
    assert "RULE-001" in mfs["fact_a"].required_by_rules
    assert "RULE-002" in mfs["fact_b"].required_by_rules
    assert "RULE-003" in mfs["fact_c"].required_by_rules

    # Dependency graph
    graph = analysis["dependency_graph"]
    assert graph["goals"] == ["goal_fact"]
    assert graph["fact_dependencies"]["goal_fact"] == ["RULE-003"]
    assert graph["fact_dependencies"]["fact_c"] == ["RULE-002"]
    assert graph["fact_dependencies"]["fact_b"] == ["RULE-001"]
    assert graph["cycle_detected"] is False


def test_backward_chaining_cycle_detection():
    # Loop/cycle: A -> B -> A
    r1 = Rule(
        rule_id="RULE-CYCLE-1",
        preconditions=Condition(field="fact_a", operator="EQUALS", value="YES"),
        conclusions=[Conclusion(field="fact_b", value="YES")],
        explanation="Cycle 1"
    )
    r2 = Rule(
        rule_id="RULE-CYCLE-2",
        preconditions=Condition(field="fact_b", operator="EQUALS", value="YES"),
        conclusions=[Conclusion(field="fact_a", value="YES")],
        explanation="Cycle 2"
    )

    engine = ExpertRuleEngine(rules=[r1, r2])
    analysis = engine.analyze_backward_goals(target_goals=["fact_b"], facts={})

    assert analysis["dependency_graph"]["cycle_detected"] is True
    assert len(analysis["dependency_graph"]["cycles"]) >= 1
    cycle = analysis["dependency_graph"]["cycles"][0]
    assert "fact_a" in cycle
    assert "fact_b" in cycle


# =====================================================================
# F. QUESTION PRIORITIZATION & G. SAFETY QUESTION PRIORITIZATION
# =====================================================================

def test_question_prioritization_and_safety():
    r_normal = Rule(
        rule_id="RULE-NORMAL",
        preconditions=Condition(field="normal_input", operator="EQUALS", value="TEST"),
        conclusions=[Conclusion(field="recommendation", value="PROCEED")],
        explanation="Normal rules"
    )

    engine = ExpertRuleEngine(rules=[r_normal])

    # When we analyze with missing facts, a safety fact should have top importance even if not directly requested,
    # and if requested we must handle it. Let's verify our custom prioritizing scores.
    mfs = [
        MissingFact(
            fact_key="normal_input",
            expected_values=["TEST"],
            required_by_rules=["RULE-NORMAL"],
            dependency_depth=1,
            reason="Needed for normal",
            blocking_goals=["recommendation"]
        ),
        MissingFact(
            fact_key="weapon_present",
            expected_values=[True],
            required_by_rules=[],
            dependency_depth=1,
            reason="Safety fact",
            blocking_goals=["recommendation"]
        )
    ]

    # Assign scores using the engine helper
    rules_by_id = {"RULE-NORMAL": r_normal}
    for mf in mfs:
        mf.importance = engine.compute_missing_fact_score(mf, rules_by_id)

    ranked = engine.prioritize_missing_facts(mfs)

    # Weapon present must be ranked first (highest priority) due to safety relevance
    assert ranked[0]["fact_key"] == "weapon_present"
    assert ranked[0]["priority"] >= 10000


def test_safety_priority_blocks_reconciliation_goal():
    # If a reconciliation goal is requested but safety fact 'weapon_present' is unknown:
    rule = Rule(
        rule_id="RULE-RECONCILE",
        preconditions=Condition(field="has_reconciliation_agreement", operator="EQUALS", value=True),
        conclusions=[Conclusion(field="reconciliation_outcome", value="APPROVED")],
        explanation="Approve reconciliation"
    )
    engine = ExpertRuleEngine(rules=[rule])

    initial = [Fact(key="has_reconciliation_agreement", value=True, source="TEST", confidence=1.0)]

    # Target goal includes reconciliation
    session = engine.run_inference_session(
        initial_facts=initial,
        context=KnowledgeContext(),
        goals=["reconciliation_outcome"]
    )

    assert session.status == "SAFETY_BLOCKED"
    assert "reconciliation_outcome" not in session.derived_facts
    # Verify critical safety facts are prioritised
    missing_keys = [mf.fact_key for mf in session.missing_facts]
    assert "weapon_present" in missing_keys
    assert "immediate_threat" in missing_keys


# =====================================================================
# H. GEOGRAPHIC FILTERING & I. HISTORICAL FILTERING & J. CASE-TYPE FILTERING
# =====================================================================

def test_scope_and_applicability_filtering():
    r_geo_sanaa = Rule(
        rule_id="RULE-SANAA",
        scope="SANAA",
        preconditions=Condition(field="input_val", operator="EQUALS", value=1),
        conclusions=[Conclusion(field="derived_outcome", value="SANAA_RESULT")],
        explanation="Sanaa exclusive"
    )
    r_geo_aden = Rule(
        rule_id="RULE-ADEN",
        scope="ADEN",
        preconditions=Condition(field="input_val", operator="EQUALS", value=1),
        conclusions=[Conclusion(field="derived_outcome", value="ADEN_RESULT")],
        explanation="Aden exclusive"
    )

    engine = ExpertRuleEngine(rules=[r_geo_sanaa, r_geo_aden])
    initial = [Fact(key="input_val", value=1, source="TEST", confidence=1.0)]

    # Aden scope
    session_aden = engine.run_inference_session(
        initial_facts=initial,
        context=KnowledgeContext(geographic_scope="ADEN")
    )
    assert session_aden.derived_facts["derived_outcome"] == "ADEN_RESULT"
    assert "RULE-SANAA" in session_aden.blocked_rules

    # Sanaa scope
    session_sanaa = engine.run_inference_session(
        initial_facts=initial,
        context=KnowledgeContext(geographic_scope="SANAA")
    )
    assert session_sanaa.derived_facts["derived_outcome"] == "SANAA_RESULT"
    assert "RULE-ADEN" in session_sanaa.blocked_rules


def test_historical_filtering():
    r_hist_ancient = Rule(
        rule_id="RULE-ANCIENT",
        preconditions=Condition(field="x", operator="EQUALS", value=1),
        conclusions=[Conclusion(field="y", value="ANCIENT_VAL")],
        explanation="Ancient rule only",
        applicability_metadata={"historical_period": "ANCIENT"}
    )
    r_hist_modern = Rule(
        rule_id="RULE-MODERN",
        preconditions=Condition(field="x", operator="EQUALS", value=1),
        conclusions=[Conclusion(field="y", value="MODERN_VAL")],
        explanation="Modern rule only",
        applicability_metadata={"historical_period": "MODERN"}
    )

    engine = ExpertRuleEngine(rules=[r_hist_ancient, r_hist_modern])
    initial = [Fact(key="x", value=1, source="TEST", confidence=1.0)]

    session = engine.run_inference_session(
        initial_facts=initial,
        context=KnowledgeContext(historical_period="MODERN", historical_filtering_enabled=True)
    )

    assert session.derived_facts["y"] == "MODERN_VAL"
    assert "RULE-ANCIENT" in session.blocked_rules


def test_case_type_filtering():
    r_property = Rule(
        rule_id="RULE-PROPERTY",
        preconditions=Condition(field="x", operator="EQUALS", value=1),
        conclusions=[Conclusion(field="y", value="PROP_VAL")],
        explanation="Property dispute only",
        applicability_metadata={"case_type": "PROPERTY"}
    )
    r_commercial = Rule(
        rule_id="RULE-COMMERCIAL",
        preconditions=Condition(field="x", operator="EQUALS", value=1),
        conclusions=[Conclusion(field="y", value="COMM_VAL")],
        explanation="Commercial dispute only",
        applicability_metadata={"case_type": "COMMERCIAL"}
    )

    engine = ExpertRuleEngine(rules=[r_property, r_commercial])
    initial = [Fact(key="x", value=1, source="TEST", confidence=1.0)]

    session = engine.run_inference_session(
        initial_facts=initial,
        context=KnowledgeContext(case_type="COMMERCIAL")
    )

    assert session.derived_facts["y"] == "COMM_VAL"
    assert "RULE-PROPERTY" in session.blocked_rules


# =====================================================================
# K. KNOWLEDGE-VERSION FILTERING & L. INACTIVE RULE FILTERING
# =====================================================================

def test_knowledge_version_and_active_rules_filtering():
    r_v1 = Rule(
        rule_id="RULE-V1",
        preconditions=Condition(field="x", operator="EQUALS", value=1),
        conclusions=[Conclusion(field="y", value="VAL1")],
        explanation="V1 rule",
        applicability_metadata={"knowledge_version": "1.0.0"}
    )
    r_v2 = Rule(
        rule_id="RULE-V2",
        preconditions=Condition(field="x", operator="EQUALS", value=1),
        conclusions=[Conclusion(field="y", value="VAL2")],
        explanation="V2 rule",
        applicability_metadata={"knowledge_version": "2.0.0"}
    )

    engine = ExpertRuleEngine(rules=[r_v1, r_v2])
    initial = [Fact(key="x", value=1, source="TEST", confidence=1.0)]

    session = engine.run_inference_session(
        initial_facts=initial,
        context=KnowledgeContext(knowledge_version="2.0.0")
    )

    assert session.derived_facts["y"] == "VAL2"
    assert "RULE-V1" in session.blocked_rules

    # Active rules filtering
    session_active = engine.run_inference_session(
        initial_facts=initial,
        context=KnowledgeContext(knowledge_version="2.0.0", active_rules=["RULE-V1"])
    )
    # Since RULE-V2 is not in active rules, it is disabled.
    # RULE-V1 is active but has version mismatch. So nothing should be derived!
    assert "y" not in session_active.derived_facts
    assert "RULE-V2" in session_active.blocked_rules


# =====================================================================
# M. PROVENANCE PROPAGATION
# =====================================================================

def test_provenance_propagation(test_rules_chain_a_to_goal):
    engine = ExpertRuleEngine(rules=test_rules_chain_a_to_goal)
    initial = [Fact(key="fact_a", value="YES", source="INPUT_SOURCE", confidence=1.0, metadata={"custom_id": "INIT-META"})]

    session = engine.run_inference_session(
        initial_facts=initial,
        context=KnowledgeContext(knowledge_version="1.0.0")
    )

    assert "goal_fact" in session.provenance
    prov = session.provenance["goal_fact"]
    assert prov["fact_key"] == "goal_fact"
    assert prov["rule_id"] == "RULE-003"
    assert prov["custom_id"] == "CUSTOM-003"
    assert prov["knowledge_version"] == "1.0.0"
    assert "fact_c" in prov["dependencies"]


# =====================================================================
# N. CONFIDENCE PROPAGATION
# =====================================================================

def test_confidence_propagation_with_source_metadata():
    # Precondition Fact A (confidence 0.8)
    # Rule multiplier: 0.9
    # Source confidence: 0.95
    # Combined: 0.8 * 0.9 * 0.95 = 0.684
    rule = Rule(
        rule_id="RULE-CONF",
        preconditions=Condition(field="fact_a", operator="EQUALS", value=True),
        conclusions=[Conclusion(field="fact_b", value=True, confidence=0.9)],
        explanation="Conf test",
        source_reference="SOURCE-ABC"
    )

    engine = ExpertRuleEngine(rules=[rule])
    initial = [Fact(key="fact_a", value=True, source="TEST", confidence=0.8)]

    context = KnowledgeContext(
        source_metadata={"SOURCE-ABC": {"confidence": 0.95}}
    )

    session = engine.run_inference_session(initial_facts=initial, context=context)

    assert session.derived_facts["fact_b"] is True
    prov = session.provenance["fact_b"]
    assert pytest.approx(prov["combined_confidence"], rel=1e-5) == 0.684


# =====================================================================
# O. CONFLICT-AWARE REASONING
# =====================================================================

def test_conflict_aware_reasoning():
    r1 = Rule(
        rule_id="RULE-R1",
        preconditions=Condition(field="input_val", operator="EQUALS", value=1),
        conclusions=[Conclusion(field="result_key", value="YES")],
        explanation="First claim"
    )
    r2 = Rule(
        rule_id="RULE-R2",
        preconditions=Condition(field="input_val", operator="EQUALS", value=1),
        conclusions=[Conclusion(field="result_key", value="NO")],
        explanation="Second conflicting claim"
    )

    engine = ExpertRuleEngine(rules=[r1, r2])
    initial = [Fact(key="input_val", value=1, source="TEST", confidence=1.0)]

    session = engine.run_inference_session(initial_facts=initial)

    assert session.status == "CONFLICT_REQUIRES_HUMAN_REVIEW"
    assert "result_key" not in session.derived_facts  # Preserved but isolated from final derived facts
    assert len(session.conflicts) == 1
    assert session.conflicts[0].fact_key == "result_key"


# =====================================================================
# P. DETERMINISTIC REPEATED EXECUTION
# =====================================================================

def test_deterministic_repeated_execution_2b(test_rules_chain_a_to_goal):
    engine = ExpertRuleEngine(rules=test_rules_chain_a_to_goal)
    initial = [Fact(key="fact_a", value="YES", source="TEST", confidence=1.0)]

    context = KnowledgeContext(knowledge_version="1.0.0")

    s1 = engine.run_inference_session(initial, context)
    s2 = engine.run_inference_session(initial, context)
    s3 = engine.run_inference_session(initial, context)

    # Model dump / serializations must be byte-for-byte equivalent
    assert s1.model_dump_json() == s2.model_dump_json()
    assert s2.model_dump_json() == s3.model_dump_json()


# =====================================================================
# Q. LARGE SYNTHETIC RULE SET
# =====================================================================

def test_large_synthetic_rule_set():
    # Build 100 synthetic rules chained together
    # Rule 001: fact_000 == True -> fact_001 = True
    # ...
    # Rule 100: fact_099 == True -> fact_100 = True
    rules = []
    for i in range(1, 101):
        prev_field = f"fact_{i-1:03d}"
        curr_field = f"fact_{i:03d}"
        rules.append(
            Rule(
                rule_id=f"RULE-{i:03d}",
                preconditions=Condition(field=prev_field, operator="EQUALS", value=True),
                conclusions=[Conclusion(field=curr_field, value=True)],
                explanation=f"Chained rule {i}"
            )
        )

    engine = ExpertRuleEngine(rules=rules, max_iterations=150)
    initial = [Fact(key="fact_000", value=True, source="TEST", confidence=1.0)]

    session = engine.run_inference_session(initial_facts=initial)

    assert session.status == "SUCCESS"
    assert session.derived_facts["fact_100"] is True
    assert len(session.fired_rules) == 100
