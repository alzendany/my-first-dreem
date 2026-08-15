import pytest
import json
from datetime import datetime
from fastapi.testclient import TestClient
from main import app
from app.db.session import SessionLocal, init_db
from app.db.models import (
    Rule, Custom, Source, CustomSource, Community, GeographicalScope, CaseType, KnowledgeVersion,
    Consultation, ConsultationAnswer
)

@pytest.fixture(autouse=True)
def clean_and_seed_db():
    init_db()
    db = SessionLocal()
    try:
        # 1. Clean existing records in foreign key dependency order
        db.query(Rule).delete()
        db.query(CustomSource).delete()
        db.query(Custom).delete()
        db.query(Source).delete()
        db.query(ConsultationAnswer).delete()
        db.query(Consultation).delete()
        db.query(Community).delete()
        db.query(GeographicalScope).delete()
        db.query(CaseType).delete()
        db.query(KnowledgeVersion).delete()
        db.commit()

        # 2. Seed a safe synthetic demo knowledge package
        kv = KnowledgeVersion(
            semver="1.0.0",
            released_at=datetime.utcnow(),
            metadata_json=json.dumps({"status": "active", "description": "Safe Synthetic Demo KB"})
        )
        db.add(kv)

        # Seed Case Types
        ct1 = CaseType(name_ar="نزاع تجاري", description="خلاف مالي أو تجاري")
        ct2 = CaseType(name_ar="نزاع عقاري", description="خلاف عقاري")
        db.add_all([ct1, ct2])
        db.flush()

        # Seed Geo Scopes
        gs1 = GeographicalScope(id=1, name="صنعاء")
        gs2 = GeographicalScope(id=2, name="عدن")
        db.add_all([gs1, gs2])
        db.flush()

        # Seed Communities
        comm1 = Community(id=1, name="مجتمع محلي", scope_id=gs1.id)
        comm2 = Community(id=2, name="مجتمع قبلي", scope_id=gs2.id)
        db.add_all([comm1, comm2])
        db.flush()

        # Seed Sources
        s1 = Source(id=1, title="SOURCE-COMMUNITY-GUIDE", author="Community Scholars", reliability_classification="HIGH", verification_status="VERIFIED")
        s2 = Source(id=2, title="SOURCE-WITNESS-RULES", author="Arbitration Committee", reliability_classification="HIGH", verification_status="VERIFIED")
        s3 = Source(id=3, title="SOURCE-HISTORICAL-DOCS", author="Documentation Bureau", reliability_classification="MEDIUM", verification_status="VERIFIED")
        s4 = Source(id=4, title="SOURCE-SANAA", author="Sanaa Council", reliability_classification="HIGH", verification_status="VERIFIED")
        s5 = Source(id=5, title="SOURCE-ADEN", author="Aden Council", reliability_classification="HIGH", verification_status="VERIFIED")
        db.add_all([s1, s2, s3, s4, s5])
        db.flush()

        # Seed Customs
        c1 = Custom(id=1, source_id=1, geo_scope_id=None, reference_name="CONTRACT_RULE", description="التسوية بناءً على العقود المكتوبة", conditions_of_application="وجود عقد خطي", agreement_level="إجماع", evidence_level="VERIFIED", historical_period="MODERN", documentation_confidence=0.95, reviewer="المراجع", review_date=datetime.utcnow())
        c2 = Custom(id=2, source_id=2, geo_scope_id=None, reference_name="WITNESS_RULE", description="الاعتماد على شهادة الشهود لترجيح الحل العادل", conditions_of_application="توفر شهود", agreement_level="أغلبية", evidence_level="VERIFIED", historical_period="MODERN", documentation_confidence=0.85, reviewer="المراجع", review_date=datetime.utcnow())
        c3 = Custom(id=3, source_id=3, geo_scope_id=None, reference_name="HISTORICAL_RULE", description="فحص الأوراق الموثقة القديمة في النزاع التاريخي", conditions_of_application="مرور عشر سنوات", agreement_level="أغلبية", evidence_level="VERIFIED", historical_period="OLD", documentation_confidence=0.80, reviewer="المراجع", review_date=datetime.utcnow())
        c4 = Custom(id=4, source_id=4, geo_scope_id=None, reference_name="SANAA_RULE", description="تسوية النزاع بنطاق صنعاء", conditions_of_application="قيمة المعيار تساوي 1", agreement_level="إجماع", evidence_level="VERIFIED", historical_period="MODERN", documentation_confidence=0.90, reviewer="المراجع", review_date=datetime.utcnow())
        c5 = Custom(id=5, source_id=5, geo_scope_id=None, reference_name="ADEN_RULE", description="تسوية النزاع بنطاق عدن", conditions_of_application="قيمة المعيار تساوي 1", agreement_level="إجماع", evidence_level="VERIFIED", historical_period="MODERN", documentation_confidence=0.90, reviewer="المراجع", review_date=datetime.utcnow())
        db.add_all([c1, c2, c3, c4, c5])
        db.flush()

        # Seed Rules with NO geographic constraints to test conflict logic
        r1_logic = {
            "preconditions": {"field": "has_contract", "operator": "EQUALS", "value": True},
            "conclusions": [{"field": "recommendation", "value": "التسوية بناءً على الشروط المكتوبة في العقد", "confidence": 0.9, "explanation": "تطبيق البنود المكتوبة."}],
            "priority": 10, "enabled": True, "explanation": "عقد مكتوب", "source_reference": "SOURCE-COMMUNITY-GUIDE"
        }
        r2_logic = {
            "preconditions": {"field": "has_witnesses", "operator": "EQUALS", "value": True},
            "conclusions": [{"field": "recommendation", "value": "الاستماع لشهادة الشهود لترجيح الحل العادل", "confidence": 0.8, "explanation": "شهادة الشهود."}],
            "priority": 5, "enabled": True, "explanation": "شهود", "source_reference": "SOURCE-WITNESS-RULES"
        }
        r3_logic = {
            "preconditions": {"field": "is_historical_dispute", "operator": "EQUALS", "value": True},
            "conclusions": [{"field": "recommendation", "value": "إحالة النزاع التاريخي لمراجعة الأوراق القديمة الموثقة", "confidence": 0.85, "explanation": "وثائق قديمة."}],
            "priority": 8, "enabled": True, "explanation": "تاريخي", "source_reference": "SOURCE-HISTORICAL-DOCS"
        }
        r4_logic = {
            "preconditions": {"field": "input_val", "operator": "EQUALS", "value": 1.0},
            "conclusions": [{"field": "outcome", "value": "قرار خاص بنطاق صنعاء", "confidence": 1.0, "explanation": "قرار صنعاء"}],
            "priority": 1, "enabled": True, "explanation": "قاعدة صنعاء", "source_reference": "SOURCE-SANAA", "applicability_metadata": {}
        }
        r5_logic = {
            "preconditions": {"field": "input_val", "operator": "EQUALS", "value": 1.0},
            "conclusions": [{"field": "outcome", "value": "قرار خاص بنطاق عدن", "confidence": 1.0, "explanation": "قرار عدن"}],
            "priority": 1, "enabled": True, "explanation": "قاعدة عدن", "source_reference": "SOURCE-ADEN", "applicability_metadata": {}
        }

        db.add_all([
            Rule(id="RULE-CONTRACT-RESOLVE", custom_id=1, logic_json=json.dumps(r1_logic), is_active=True),
            Rule(id="RULE-WITNESS-RESOLVE", custom_id=2, logic_json=json.dumps(r2_logic), is_active=True),
            Rule(id="RULE-HISTORICAL-RESOLVE", custom_id=3, logic_json=json.dumps(r3_logic), is_active=True),
            Rule(id="RULE-SANAA-CONFLICT", custom_id=4, logic_json=json.dumps(r4_logic), is_active=True),
            Rule(id="RULE-ADEN-CONFLICT", custom_id=5, logic_json=json.dumps(r5_logic), is_active=True)
        ])

        db.add_all([
            CustomSource(id=1, custom_id=1, source_id=1, relationship_type="PRIMARY"),
            CustomSource(id=2, custom_id=2, source_id=2, relationship_type="PRIMARY"),
            CustomSource(id=3, custom_id=3, source_id=3, relationship_type="PRIMARY"),
            CustomSource(id=4, custom_id=4, source_id=4, relationship_type="PRIMARY"),
            CustomSource(id=5, custom_id=5, source_id=5, relationship_type="PRIMARY")
        ])
        db.commit()
    finally:
        db.close()

@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c

def test_api_health(client):
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"

def test_start_consultation_success(client):
    payload = {
        "case_type": "نزاع تجاري",
        "geographic_scope": "صنعاء",
        "community": "مجتمع محلي",
        "location_desc": "نزاع حول إيجار محل",
        "severity": "MEDIUM",
        "urgency": "URGENT"
    }
    response = client.post("/api/v1/consultations/start", json=payload)
    assert response.status_code == 200

    data = response.json()
    assert data["id"] is not None
    assert data["case_context"]["case_type"] == "نزاع تجاري"
    assert data["case_context"]["geographic_scope"] == "صنعاء"
    assert data["case_context"]["community"] == "مجتمع محلي"
    assert data["case_context"]["severity"] == "MEDIUM"
    assert data["case_context"]["urgency"] == "URGENT"
    assert data["knowledge_version"] == "1.0.0"

    # Because safety facts are unconfirmed, the engine should block and prioritize safety questions
    assert data["inference_status"] == "BLOCKED_BY_SAFETY_UNCONFIRMED"
    assert data["current_question"] is not None
    assert data["current_question"]["fact_key"] in ["weapon_present", "immediate_threat", "coercion_detected"]

def test_start_consultation_validation_error(client):
    # Missing required field 'case_type'
    payload = {
        "geographic_scope": "صنعاء",
        "community": "مجتمع محلي"
    }
    response = client.post("/api/v1/consultations/start", json=payload)
    assert response.status_code == 422  # Unprocessable Entity

def test_answer_safety_flow_and_halt(client):
    # Start consultation
    payload = {
        "case_type": "نزاع تجاري",
        "geographic_scope": "صنعاء",
        "community": "مجتمع محلي",
        "location_desc": "نزاع حول إيجار محل"
    }
    start_resp = client.post("/api/v1/consultations/start", json=payload)
    c_id = start_resp.json()["id"]

    # Answer 'weapon_present' as true to trigger safety halt!
    ans_payload = {
        "question_key": "weapon_present",
        "value": True
    }
    ans_resp = client.post(f"/api/v1/consultations/{c_id}/answer", json=ans_payload)
    assert ans_resp.status_code == 200

    data = ans_resp.json()
    assert data["safety_status"] == "CRITICAL"
    assert data["inference_status"] == "SAFETY_HALT"
    assert data["current_question"] is None
    assert data["recommendation"] is not None
    assert data["recommendation"]["blocked_by"] in ["SAFETY_ENGINE", "SAFETY_FORBIDDEN_CONTENT"]
    assert data["recommendation"]["review_required"] is True
    assert data["human_review"] is not None
    assert "Immediate safety threat" in data["human_review"]["unresolved_issues"][0]

def test_full_inference_path_to_recommendation(client):
    # Start consultation
    payload = {
        "case_type": "نزاع تجاري",
        "geographic_scope": "صنعاء",
        "community": "مجتمع محلي",
        "location_desc": "خلاف مالي"
    }
    start_resp = client.post("/api/v1/consultations/start", json=payload)
    c_id = start_resp.json()["id"]

    # Provide safe answers to all critical safety questions
    for sf in ["weapon_present", "immediate_threat", "coercion_detected"]:
        client.post(f"/api/v1/consultations/{c_id}/answer", json={"question_key": sf, "value": False})

    # State is now SAFE, should ask for next facts
    state_resp = client.get(f"/api/v1/consultations/{c_id}")
    assert state_resp.status_code == 200
    data = state_resp.json()
    assert data["safety_status"] == "SAFE"
    assert data["current_question"]["fact_key"] in ["has_contract", "input_val"]

    # Answer has_contract = True
    ans_resp = client.post(f"/api/v1/consultations/{c_id}/answer", json={"question_key": "has_contract", "value": True})
    data = ans_resp.json()

    # Should successfully complete inference with our rule-contract recommendation!
    assert data["inference_status"] in ["SUCCESS", "BLOCKED_BY_SAFETY_UNCONFIRMED"]
    assert data["recommendation"] is not None
    assert data["recommendation"]["recommendation_type"] == "التسوية بناءً على الشروط المكتوبة في العقد"
    assert data["recommendation"]["confidence"] > 0.5
    assert "RULE-CONTRACT-RESOLVE" in data["recommendation"]["supporting_rules"]
    assert "SOURCE-COMMUNITY-GUIDE" in data["recommendation"]["supporting_sources"]

    # Verification of explanation trace
    assert data["explanation_trace"] is not None
    assert len(data["explanation_trace"]["matched_rules"]) >= 1

def test_geographic_conflict_path(client):
    # Start consultation with a community named 'مجتمع عام' linked to 'GLOBAL' scope
    payload2 = {
        "case_type": "نزاع تجاري",
        "geographic_scope": "GLOBAL",
        "community": "مجتمع عام"
    }
    start_resp2 = client.post("/api/v1/consultations/start", json=payload2)
    c_id2 = start_resp2.json()["id"]

    for sf in ["weapon_present", "immediate_threat", "coercion_detected"]:
        client.post(f"/api/v1/consultations/{c_id2}/answer", json={"question_key": sf, "value": False})

    client.post(f"/api/v1/consultations/{c_id2}/answer", json={"question_key": "has_contract", "value": False})

    # Submit input_val = 1.0 which fires both SANAA and ADEN rules causing a conflict
    ans_resp = client.post(f"/api/v1/consultations/{c_id2}/answer", json={"question_key": "input_val", "value": 1.0})
    data = ans_resp.json()

    # Conflicting rules fire and outcome conflicts!
    assert data["recommendation"]["blocked_by"] == "CONFLICT" or "CONFLICT" in data["inference_status"]
    assert data["recommendation"]["review_required"] is True
    assert len(data["conflicts"]) >= 1
    assert data["conflicts"][0]["fact_key"] == "outcome"

def test_list_consultations(client):
    resp = client.get("/api/v1/consultations")
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)
