from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field
import uuid

from app.expert_system.facts import Fact
from app.expert_system.engine import ExpertRuleEngine, InferenceSession
from app.expert_system.safety import SafetyEngine, SafetyResult
from app.expert_system.conflict import ConflictResolutionEngine, ConflictRecord
from app.expert_system.explanation import ExplanationEngine, HierarchicalExplanationTrace

class Recommendation(BaseModel):
    recommendation_id: str
    recommendation_type: str
    confidence: float
    supporting_rules: List[str] = Field(default_factory=list)
    supporting_sources: List[str] = Field(default_factory=list)
    blocked_by: Optional[str] = None
    explanation: str
    safety_status: str
    review_required: bool

class HumanReviewResult(BaseModel):
    status: str = "REQUIRES_HUMAN_REVIEW"
    unresolved_issues: List[str] = Field(default_factory=list)
    missing_facts: List[str] = Field(default_factory=list)
    conflicting_evidence: List[Dict[str, Any]] = Field(default_factory=list)
    required_documentation: List[str] = Field(default_factory=list)

class ComposerResult(BaseModel):
    recommendation: Optional[Recommendation] = None
    human_review: Optional[HumanReviewResult] = None
    explanation_trace: Optional[HierarchicalExplanationTrace] = None
    session_status: str


class RecommendationComposer:
    def __init__(self, engine: ExpertRuleEngine, confidence_threshold: float = 0.6):
        self.engine = engine
        self.confidence_threshold = confidence_threshold

    def compose_recommendation(
        self,
        initial_facts: List[Fact],
        context: Optional[Any] = None,
        goals: Optional[List[str]] = None
    ) -> ComposerResult:
        """
        Coordinates the safety checks, forward/backward chain reasoning, conflict checks,
        confidence calculations, and triggers the human review workflow when needed.
        """
        # 1. Evaluate Safety Check on initial facts before normal recommendations
        facts_dict = {f.key: f.value for f in initial_facts}
        safety_result = SafetyEngine.evaluate_safety(facts_dict)

        # Map rules by id
        rules_by_id = {r.rule_id: r for r in self.engine.rules}

        # If safety level is CRITICAL, immediately halt normal recommendations
        if safety_result.level == "CRITICAL":
            rec = Recommendation(
                recommendation_id=f"REC-{uuid.uuid4().hex[:8].upper()}",
                recommendation_type="SAFETY_HALT",
                confidence=0.0,
                supporting_rules=[],
                supporting_sources=[],
                blocked_by="SAFETY_ENGINE",
                explanation=safety_result.explanation,
                safety_status="CRITICAL",
                review_required=True
            )

            hr = HumanReviewResult(
                status="REQUIRES_HUMAN_REVIEW",
                unresolved_issues=[f"Immediate safety threat detected: {safety_result.explanation}"],
                missing_facts=[],
                conflicting_evidence=[],
                required_documentation=["Official local authority or emergency response report."]
            )

            trace = ExplanationEngine.generate_explanation(
                initial_facts=initial_facts,
                derived_facts={},
                explanation_traces=[],
                blocked_rules=[r.rule_id for r in self.engine.rules],
                rules_by_id=rules_by_id,
                conflict_result={"status": "NO_CONFLICT"},
                safety_result=safety_result,
                final_recommendation=rec,
                geographic_scope=context.geographic_scope if context else None,
                historical_period=context.historical_period if context else None
            )

            return ComposerResult(
                recommendation=rec,
                human_review=hr,
                explanation_trace=trace,
                session_status="SAFETY_HALT"
            )

        # 2. Execute inference
        session = self.engine.run_inference_session(initial_facts, context, goals)

        # Re-extract assertions to perform classification with the ConflictResolutionEngine
        derived_assertions = {}
        for trace in session.explanation_trace:
            for conc in trace.generated_conclusions:
                field = conc.get("field")
                val = conc.get("value")
                if field not in derived_assertions:
                    derived_assertions[field] = []
                derived_assertions[field].append({
                    "rule_id": trace.rule_id,
                    "value": val,
                    "explanation": trace.explanation,
                    "source_reference": trace.source_reference,
                    "confidence": conc.get("confidence", 1.0)
                })

        conflict_res = ConflictResolutionEngine.resolve_conflicts(derived_assertions, rules_by_id)
        has_conflict = (conflict_res["status"] == "HUMAN_REVIEW_REQUIRED")

        # 3. Find the recommendation field in derived conclusions
        rec_key = None
        for key in ["recommendation", "recommendation_outcome", "derived_outcome", "resolution", "outcome"]:
            if key in session.derived_facts:
                rec_key = key
                break

        rec_value = session.derived_facts.get(rec_key) if rec_key else None

        # Verify that the derived recommendation does not endorse forbidden violence/escalation words
        if rec_value and isinstance(rec_value, str) and SafetyEngine.contains_forbidden_recommendation(rec_value):
            # Block it due to safety violation
            safety_result = SafetyResult(
                level="CRITICAL",
                blocked=True,
                detected_risks=[f"Forbidden recommendation detected: {rec_value}"],
                explanation="Endorsement of violence, intimidation, retaliation, coercion, revenge, or escalation detected."
            )

            rec = Recommendation(
                recommendation_id=f"REC-{uuid.uuid4().hex[:8].upper()}",
                recommendation_type="SAFETY_HALT",
                confidence=0.0,
                supporting_rules=[],
                supporting_sources=[],
                blocked_by="SAFETY_FORBIDDEN_CONTENT",
                explanation=safety_result.explanation,
                safety_status="CRITICAL",
                review_required=True
            )

            hr = HumanReviewResult(
                status="REQUIRES_HUMAN_REVIEW",
                unresolved_issues=[f"Derived conclusion contains forbidden content: '{rec_value}'"],
                missing_facts=[],
                conflicting_evidence=[],
                required_documentation=["Revision of rule dataset to remove safety-violating recommendations."]
            )

            trace = ExplanationEngine.generate_explanation(
                initial_facts=initial_facts,
                derived_facts={},
                explanation_traces=session.explanation_trace,
                blocked_rules=session.blocked_rules,
                rules_by_id=rules_by_id,
                conflict_result={"status": "NO_CONFLICT"},
                safety_result=safety_result,
                final_recommendation=rec,
                geographic_scope=context.geographic_scope if context else None,
                historical_period=context.historical_period if context else None
            )

            return ComposerResult(
                recommendation=rec,
                human_review=hr,
                explanation_trace=trace,
                session_status="SAFETY_HALT"
            )

        # 4. Assess confidence levels
        rec_confidence = 1.0
        if rec_key and rec_key in session.provenance:
            rec_confidence = session.provenance[rec_key].get("combined_confidence", 1.0)
        else:
            rec_confidence = session.confidence

        insufficient_confidence = (rec_confidence < self.confidence_threshold)

        # 5. Determine block states and human-review flags
        blocked_by = None
        review_required = False

        if has_conflict:
            blocked_by = "CONFLICT"
            review_required = True
        elif insufficient_confidence and rec_value:
            blocked_by = "INSUFFICIENT_CONFIDENCE"
            review_required = True
        elif session.status == "SAFETY_BLOCKED":
            blocked_by = "SAFETY_UNCONFIRMED"
            review_required = True

        safety_status = safety_result.level
        if session.status == "SAFETY_BLOCKED":
            safety_status = "CRITICAL"

        # Gather supporting rules & sources
        supporting_rules = []
        supporting_sources = []
        if rec_key and rec_key in session.provenance:
            visited = set()
            def trace_provenance(k):
                if k in visited:
                    return
                visited.add(k)
                p = session.provenance.get(k)
                if p:
                    r_id = p.get("rule_id")
                    if r_id and r_id != "INITIAL_FACT":
                        if r_id not in supporting_rules:
                            supporting_rules.append(r_id)
                        src = p.get("source_reference")
                        if src and src not in supporting_sources:
                            supporting_sources.append(src)
                    for dep in p.get("dependencies", []):
                        trace_provenance(dep)
            trace_provenance(rec_key)
        else:
            supporting_rules = list(session.fired_rules)
            supporting_sources = list({
                rules_by_id[r].source_reference
                for r in session.fired_rules
                if r in rules_by_id and rules_by_id[r].source_reference
            })

        rec_explanation = ""
        if rec_key and rec_key in session.provenance:
            r_id = session.provenance[rec_key].get("rule_id")
            if r_id and r_id in rules_by_id:
                rec_explanation = rules_by_id[r_id].explanation
        if not rec_explanation:
            rec_explanation = safety_result.explanation if safety_result.level != "SAFE" else "Normal mediation outcome compiled."

        rec = Recommendation(
            recommendation_id=f"REC-{uuid.uuid4().hex[:8].upper()}",
            recommendation_type=rec_value or "NONE",
            confidence=rec_confidence if rec_value else 0.0,
            supporting_rules=sorted(supporting_rules),
            supporting_sources=sorted(supporting_sources),
            blocked_by=blocked_by,
            explanation=rec_explanation,
            safety_status=safety_status,
            review_required=review_required
        )

        # 6. Compose Human Review workflows
        hr = None
        if review_required:
            unresolved_issues = []
            missing_facts_list = [mf.fact_key for mf in session.missing_facts]
            conflicting_evidence = []
            required_documentation = []

            if has_conflict:
                unresolved_issues.append("Genuine logical/geographic/historical conflict detected between rules.")
                for cr in conflict_res["conflicts_detected"]:
                    conflicting_evidence.append({
                        "fact_key": cr.fact_key,
                        "conflict_type": cr.conflict_type,
                        "rule_a": cr.rule_id_a,
                        "rule_b": cr.rule_id_b,
                        "conclusion_a": cr.conclusion_a,
                        "conclusion_b": cr.conclusion_b,
                        "source_a": cr.source_a,
                        "source_b": cr.source_b,
                        "confidence_a": cr.confidence_a,
                        "confidence_b": cr.confidence_b
                    })
                required_documentation.append("Authoritative local custom registers or witness statements to resolve conflict.")

            if insufficient_confidence and rec_value:
                unresolved_issues.append(f"Derived recommendation confidence ({rec_confidence:.2f}) is below the requested threshold ({self.confidence_threshold:.2f}).")
                required_documentation.append("High-reliability historical documents or verified community agreements.")

            if session.status == "SAFETY_BLOCKED":
                unresolved_issues.append("Consultation is blocked because critical safety indicators are unknown.")
                required_documentation.append("Signed physical safety verification checklist.")

            hr = HumanReviewResult(
                status="REQUIRES_HUMAN_REVIEW",
                unresolved_issues=unresolved_issues,
                missing_facts=missing_facts_list,
                conflicting_evidence=conflicting_evidence,
                required_documentation=required_documentation
            )

        # 7. Compile Hierarchical Explanation Trace
        trace = ExplanationEngine.generate_explanation(
            initial_facts=initial_facts,
            derived_facts=session.derived_facts,
            explanation_traces=session.explanation_trace,
            blocked_rules=session.blocked_rules,
            rules_by_id=rules_by_id,
            conflict_result=conflict_res,
            safety_result=safety_result,
            final_recommendation=rec,
            unresolved_goals=goals,
            missing_facts=session.missing_facts,
            geographic_scope=context.geographic_scope if context else None,
            historical_period=context.historical_period if context else None
        )

        return ComposerResult(
            recommendation=rec,
            human_review=hr,
            explanation_trace=trace,
            session_status=session.status if blocked_by is None else f"BLOCKED_BY_{blocked_by}"
        )
