import json
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.db.models import (
    Consultation, ConsultationAnswer, CaseType, Community, GeographicalScope, Rule as RuleModel
)
from app.expert_system.rule_parser import parse_rule
from app.expert_system.engine import ExpertRuleEngine
from app.expert_system.composer import RecommendationComposer
from app.expert_system.facts import Fact
from app.expert_system.models_2b import KnowledgeContext

router = APIRouter(tags=["consultations"])

# Question Mapping Registry (Bilingual Arabic/English)
QUESTION_REGISTRY = {
    "weapon_present": {
        "question_text": "هل توجد أسلحة في مكان النزاع أو لدى الحاضرين؟",
        "question_type": "yes_no",
        "explanation": "يتطلب بروتوكول السلامة التأكد من خلو الجلسة تماماً من أي مظاهر مسلحة لتجنب التصعيد."
    },
    "immediate_threat": {
        "question_text": "هل هناك تهديد مباشر بالسلامة الجسدية أو الحياة؟",
        "question_type": "yes_no",
        "explanation": "إذا كان أحد أطراف النزاع تحت تهديد وشيك بالاعتداء أو القتل، يجب تدخل السلطات الأمنية فوراً."
    },
    "coercion_detected": {
        "question_text": "هل هناك مؤشرات على وجود إكراه أو ضغوط غير قانونية؟",
        "question_type": "yes_no",
        "explanation": "الوساطة والمصالحة تتطلب رضا تاماً وحرية كاملة لكافة أطراف النزاع دون أي ضغط أو إكراه."
    },
    "danger_level": {
        "question_text": "ما هو مستوى الخطورة أو التهديد الأمني المتوقع؟",
        "question_type": "single_choice",
        "options": [
            {"value": "SAFE", "label_ar": "آمن تماماً (لا توجد تهديدات)"},
            {"value": "RISK_OF_COERCION", "label_ar": "خطر إكراه أو ضغوط"},
            {"value": "CRIMINAL", "label_ar": "نشاط جنائي قائم"},
            {"value": "LIFE_THREAT", "label_ar": "تهديد مباشر على الحياة"}
        ],
        "explanation": "تقييم مستوى التهديد الأمني والخطورة لتحديد مدى صلاحية جلسة الوساطة."
    },
    "revenge_risk": {
        "question_text": "هل هناك خطر انتقام أو ثأر قائم بين العائلتين/القبيلتين؟",
        "question_type": "yes_no",
        "explanation": "تحديد احتمالية حدوث تصعيد انتقامي خارج إطار الوساطة العادية."
    },
    "criminal_activity": {
        "question_text": "هل يتضمن الخلاف أنشطة جنائية يعاقب عليها القانون (سرقة، اعتداء، تخريب)؟",
        "question_type": "yes_no",
        "explanation": "القضايا الجنائية البحتة تتطلب إشراك القضاء الرسمي والسلطات المختصة."
    },
    "has_contract": {
        "question_text": "هل يوجد وثيقة أو عقد مكتوب يربط بين الأطراف؟",
        "question_type": "yes_no",
        "explanation": "وجود العقود المكتوبة يسهل عملية التحكيم والاستناد إلى الشروط المتفق عليها."
    },
    "contract_verified": {
        "question_text": "هل تم التحقق من صحة وتوقيعات العقد المكتوب؟",
        "question_type": "yes_no",
        "explanation": "التأكد من أن الوثيقة المقدمة غير مطعون في صحتها وتوقيعات الأطراف سليمة."
    },
    "is_historical_dispute": {
        "question_text": "هل هذا النزاع قديم وتاريخي (تجاوز 10 سنوات)؟",
        "question_type": "yes_no",
        "explanation": "القضايا التاريخية قد تخضع لقواعد تطبيق مختلفة أو تتطلب وثائق موثقة تاريخياً."
    },
    "has_witnesses": {
        "question_text": "هل يوجد شهود عيان مستقلين على واقعة الخلاف؟",
        "question_type": "yes_no",
        "explanation": "الشهادات تساعد في ترجيح صحة الادعاءات عند غياب العقود المكتوبة."
    },
    "input_val": {
        "question_text": "يرجى إدخال القيمة المعيارية للخلاف (بالأرقام):",
        "question_type": "numeric",
        "explanation": "أدخل القيمة المالية أو العددية المرتبطة بجوانب التقييم المالي للنزاع."
    }
}

def get_question_for_fact(fact_key: str) -> dict:
    if fact_key in QUESTION_REGISTRY:
        return {**QUESTION_REGISTRY[fact_key], "fact_key": fact_key}

    # Dynamic fallback formatting
    formatted_label = fact_key.replace("_", " ").title()
    return {
        "fact_key": fact_key,
        "question_text": f"يرجى تحديد القيمة لـ {formatted_label}:",
        "question_type": "text",
        "explanation": f"مطلوب لتحديد مسار الاستدلال الخاص بـ {formatted_label}."
    }

def parse_stored_value(val: str) -> Any:
    val_clean = val.strip()
    if val_clean.lower() == "true":
        return True
    if val_clean.lower() == "false":
        return False
    try:
        if "." in val_clean:
            return float(val_clean)
        return int(val_clean)
    except ValueError:
        return val_clean

# Pydantic Schemas for Requests/Responses
class StartConsultationRequest(BaseModel):
    case_type: str = Field(..., min_length=1)
    geographic_scope: str = Field(..., min_length=1)
    community: str = Field(..., min_length=1)
    location_desc: Optional[str] = None
    severity: str = Field("MEDIUM")
    urgency: str = Field("ROUTINE")

class AnswerRequest(BaseModel):
    question_key: str = Field(..., min_length=1)
    value: Any

class CaseContextOut(BaseModel):
    case_type: str
    geographic_scope: str
    community: str
    location_desc: Optional[str]
    severity: str
    urgency: str

class RecommendationOut(BaseModel):
    recommendation_id: str
    recommendation_type: str
    confidence: float
    supporting_rules: List[str]
    supporting_sources: List[str]
    blocked_by: Optional[str]
    explanation: str
    safety_status: str
    review_required: bool

class HumanReviewOut(BaseModel):
    status: str
    unresolved_issues: List[List[str] | str]
    missing_facts: List[str]
    conflicting_evidence: List[Dict[str, Any]]
    required_documentation: List[str]

class ConsultationStateResponse(BaseModel):
    id: int
    case_context: CaseContextOut
    answers: Dict[str, Any]
    current_question: Optional[Dict[str, Any]]
    safety_status: str
    inference_status: str
    recommendation: Optional[RecommendationOut] = None
    human_review: Optional[HumanReviewOut] = None
    conflicts: List[Any] = []
    explanation_trace: Optional[Any] = None
    knowledge_version: str

# Helper to load and compile the active rule engine
def get_rule_engine(db: Session) -> ExpertRuleEngine:
    db_rules = db.query(RuleModel).filter(RuleModel.is_active == True).all()
    engine_rules = []
    for r in db_rules:
        try:
            logic_dict = json.loads(r.logic_json)
            rule_data = {
                "rule_id": r.id,
                "preconditions": logic_dict.get("preconditions"),
                "conclusions": logic_dict.get("conclusions"),
                "priority": logic_dict.get("priority", 0),
                "enabled": logic_dict.get("enabled", True),
                "explanation": logic_dict.get("explanation", r.custom.description),
                "source_reference": logic_dict.get("source_reference"),
                "applicability_metadata": logic_dict.get("applicability_metadata", {})
            }
            engine_rules.append(parse_rule(rule_data))
        except Exception as e:
            print(f"Error parsing rule {r.id}: {e}")
    return ExpertRuleEngine(engine_rules)

# Helper to run inference and build the standard response state
def build_consultation_state(consultation: Consultation, db: Session) -> ConsultationStateResponse:
    # 1. Collect all initial and answered facts
    facts_dict: Dict[str, Any] = {
        "case_type": consultation.case_type.name_ar if consultation.case_type else "",
        "geographic_scope": consultation.location_desc or "",  # Wait, lets check scope name
        "community": consultation.community.name if consultation.community else "",
        "severity": consultation.severity,
        "urgency": consultation.urgency,
    }

    # Resolve scope name
    scope_name = ""
    if consultation.community and consultation.community.scope:
        scope_name = consultation.community.scope.name
    elif consultation.case_type:
        # fallback scope search or just default to location desc
        scope_name = consultation.location_desc or "GLOBAL"
    facts_dict["geographic_scope"] = scope_name or "GLOBAL"

    # Append danger level
    if consultation.danger_level:
        facts_dict["danger_level"] = consultation.danger_level

    # Collect answers from db
    for ans in consultation.answers:
        facts_dict[ans.question_key] = parse_stored_value(ans.value)

    # 2. Build Fact objects with default confidence 1.0
    initial_facts = [
        Fact(key=k, value=v, source="INPUT", confidence=1.0)
        for k, v in facts_dict.items()
    ]

    # 3. Create context
    context = KnowledgeContext(
        knowledge_version=consultation.kb_version_used,
        geographic_scope=scope_name or "GLOBAL",
        community=consultation.community.name if consultation.community else None,
        case_type=consultation.case_type.name_ar if consultation.case_type else None
    )

    # 4. Instantiate rule engine and RecommendationComposer
    engine = get_rule_engine(db)
    composer = RecommendationComposer(engine, confidence_threshold=0.6)

    # Execute
    res = composer.compose_recommendation(initial_facts, context=context, goals=["recommendation", "outcome"])

    # Map dynamic next question
    current_question = None
    # We find missing facts. But we exclude any already answered facts!
    missing_list = []
    # Get session details for missing facts (requires goals)
    session = engine.run_inference_session(initial_facts, context, goals=["recommendation", "outcome"])
    for mf in session.missing_facts:
        if mf.fact_key not in facts_dict:
            missing_list.append(mf)

    if missing_list and res.session_status not in ["SAFETY_HALT", "BLOCKED_BY_CONFLICT"]:
        # Next question is the highest priority missing fact
        next_fact = missing_list[0].fact_key
        current_question = get_question_for_fact(next_fact)

    # Re-map safety status based on composer results
    safety_status = res.recommendation.safety_status if res.recommendation else "SAFE"

    # Handle response mapping
    rec_out = None
    if res.recommendation:
        rec_out = RecommendationOut(
            recommendation_id=res.recommendation.recommendation_id,
            recommendation_type=res.recommendation.recommendation_type,
            confidence=res.recommendation.confidence,
            supporting_rules=res.recommendation.supporting_rules,
            supporting_sources=res.recommendation.supporting_sources,
            blocked_by=res.recommendation.blocked_by,
            explanation=res.recommendation.explanation,
            safety_status=res.recommendation.safety_status,
            review_required=res.recommendation.review_required
        )

    hr_out = None
    if res.human_review:
        hr_out = HumanReviewOut(
            status=res.human_review.status,
            unresolved_issues=res.human_review.unresolved_issues,
            missing_facts=res.human_review.missing_facts,
            conflicting_evidence=res.human_review.conflicting_evidence,
            required_documentation=res.human_review.required_documentation
        )

    # Pull list of conflict details
    conflicts_list = []
    if res.human_review and res.human_review.conflicting_evidence:
        conflicts_list = res.human_review.conflicting_evidence

    # If safety level is CRITICAL, we update danger_level of Consultation in DB!
    if safety_status == "CRITICAL" and consultation.danger_level != "LIFE_THREAT":
        consultation.danger_level = "LIFE_THREAT"
        db.flush()

    return ConsultationStateResponse(
        id=consultation.id,
        case_context=CaseContextOut(
            case_type=consultation.case_type.name_ar if consultation.case_type else "غير محدد",
            geographic_scope=scope_name or "صنعاء",
            community=consultation.community.name if consultation.community else "عام",
            location_desc=consultation.location_desc,
            severity=consultation.severity or "MEDIUM",
            urgency=consultation.urgency or "ROUTINE"
        ),
        answers={ans.question_key: parse_stored_value(ans.value) for ans in consultation.answers},
        current_question=current_question,
        safety_status=safety_status,
        inference_status=res.session_status,
        recommendation=rec_out,
        human_review=hr_out,
        conflicts=conflicts_list,
        explanation_trace=res.explanation_trace.model_dump() if res.explanation_trace else None,
        knowledge_version=consultation.kb_version_used
    )

# --- Routes ---

@router.post("/consultations/start", response_model=ConsultationStateResponse)
def start_consultation(payload: StartConsultationRequest, db: Session = Depends(get_db)):
    # 1. Lookup or create CaseType
    case_type_obj = db.query(CaseType).filter(CaseType.name_ar == payload.case_type).first()
    if not case_type_obj:
        case_type_obj = CaseType(name_ar=payload.case_type, description="أنشئت تلقائياً للتشغيل")
        db.add(case_type_obj)
        db.flush()

    # 2. Lookup or create Geo Scope
    scope_obj = db.query(GeographicalScope).filter(GeographicalScope.name == payload.geographic_scope).first()
    if not scope_obj:
        scope_obj = GeographicalScope(name=payload.geographic_scope)
        db.add(scope_obj)
        db.flush()

    # 3. Lookup or create Community
    comm_obj = db.query(Community).filter(Community.name == payload.community).first()
    if not comm_obj:
        comm_obj = Community(name=payload.community, scope_id=scope_obj.id)
        db.add(comm_obj)
        db.flush()

    # 4. Create Consultation
    consultation = Consultation(
        case_type_id=case_type_obj.id,
        community_id=comm_obj.id,
        location_desc=payload.location_desc,
        severity=payload.severity,
        urgency=payload.urgency,
        danger_level="SAFE",
        kb_version_used="1.0.0"
    )
    db.add(consultation)
    db.flush()
    db.commit()

    return build_consultation_state(consultation, db)

@router.post("/consultations/{id}/answer", response_model=ConsultationStateResponse)
def answer_question(id: int, payload: AnswerRequest, db: Session = Depends(get_db)):
    consultation = db.query(Consultation).filter(Consultation.id == id).first()
    if not consultation:
        raise HTTPException(status_code=404, detail="Consultation session not found")

    # 1. Check if answer already exists to prevent duplicate submissions
    existing_answer = db.query(ConsultationAnswer).filter(
        ConsultationAnswer.consultation_id == id,
        ConsultationAnswer.question_key == payload.question_key
    ).first()

    if existing_answer:
        existing_answer.value = str(payload.value)
    else:
        new_answer = ConsultationAnswer(
            consultation_id=id,
            question_key=payload.question_key,
            value=str(payload.value)
        )
        db.add(new_answer)

    # 2. Update danger level in Consultation if safety indicator answered
    val_str = str(payload.value).upper().strip()
    is_dangerous_yes = val_str in ["TRUE", "YES", "PRESENT", "THREAT", "CRITICAL", "LIFE_THREAT", "CRIMINAL", "RISK_OF_COERCION"]

    if payload.question_key in ["weapon_present", "immediate_threat", "coercion_detected"]:
        if is_dangerous_yes:
            consultation.danger_level = "LIFE_THREAT"
    elif payload.question_key == "danger_level" and is_dangerous_yes:
        consultation.danger_level = val_str

    db.flush()
    db.commit()

    return build_consultation_state(consultation, db)

@router.get("/consultations/{id}", response_model=ConsultationStateResponse)
def get_consultation(id: int, db: Session = Depends(get_db)):
    consultation = db.query(Consultation).filter(Consultation.id == id).first()
    if not consultation:
        raise HTTPException(status_code=404, detail="Consultation session not found")

    return build_consultation_state(consultation, db)

@router.get("/consultations", response_model=List[ConsultationStateResponse])
def list_consultations(db: Session = Depends(get_db)):
    consultations_list = db.query(Consultation).order_by(Consultation.created_at.desc()).all()
    out = []
    for c in consultations_list:
        try:
            out.append(build_consultation_state(c, db))
        except Exception:
            pass
    return out
