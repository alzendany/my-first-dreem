import json
from contextlib import asynccontextmanager
from datetime import datetime
from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from app.db.session import init_db, SessionLocal, get_db
from app.db.models import (
    KnowledgeVersion, Source, Custom, CustomSource, Rule,
    GeographicalScope, Community, CaseType
)
from app.api import consultations

# Lifespan manager to handle db init and seeding
@asynccontextmanager
async def lifespan(app: FastAPI):
    # 1. Initialize SQLite database and tables
    init_db()

    # 2. Seed a safe synthetic demo knowledge package if no rules exist
    db = SessionLocal()
    try:
        if db.query(Rule).count() == 0:
            # Create a Knowledge Version if not exists
            if db.query(KnowledgeVersion).filter(KnowledgeVersion.semver == "1.0.0").count() == 0:
                kv = KnowledgeVersion(
                    semver="1.0.0",
                    released_at=datetime.utcnow(),
                    metadata_json=json.dumps({"status": "active", "description": "Safe Synthetic Demo KB"})
                )
                db.add(kv)

            # Seed Case Types
            for name, desc in [
                ("نزاع تجاري", "خلاف مالي أو تجاري حول عقود أو شراكة"),
                ("نزاع عقاري", "خلاف حول ملكية أو حدود أراضي وعقارات")
            ]:
                if not db.query(CaseType).filter(CaseType.name_ar == name).first():
                    db.add(CaseType(name_ar=name, description=desc))

            # Seed Geo Scopes
            for scope_id, name in [(1, "صنعاء"), (2, "عدن")]:
                if not db.query(GeographicalScope).filter(GeographicalScope.id == scope_id).first():
                    db.add(GeographicalScope(id=scope_id, name=name))
            db.flush()

            # Seed Communities
            for comm_id, name, s_id in [(1, "مجتمع محلي", 1), (2, "مجتمع قبلي", 2)]:
                if not db.query(Community).filter(Community.id == comm_id).first():
                    db.add(Community(id=comm_id, name=name, scope_id=s_id))
            db.flush()

            # Seed Sources
            sources_to_seed = [
                (1, "SOURCE-COMMUNITY-GUIDE", "Community Scholars", "HIGH", "VERIFIED"),
                (2, "SOURCE-WITNESS-RULES", "Arbitration Committee", "HIGH", "VERIFIED"),
                (3, "SOURCE-HISTORICAL-DOCS", "Documentation Bureau", "MEDIUM", "VERIFIED"),
                (4, "SOURCE-SANAA", "Sanaa Council", "HIGH", "VERIFIED"),
                (5, "SOURCE-ADEN", "Aden Council", "HIGH", "VERIFIED")
            ]
            for s_id, title, author, rel, ver in sources_to_seed:
                if not db.query(Source).filter(Source.id == s_id).first():
                    db.add(Source(
                        id=s_id,
                        title=title,
                        author=author,
                        reliability_classification=rel,
                        verification_status=ver
                    ))
            db.flush()

            # Seed Customs
            customs_to_seed = [
                (1, 1, None, "CONTRACT_RULE", "التسوية بناءً على العقود المكتوبة", "وجود عقد خطي سليم موقع من الطرفين", "إجماع", "VERIFIED", "MODERN", 0.95),
                (2, 2, None, "WITNESS_RULE", "الاعتماد على شهادة الشهود لترجيح الحل العادل", "توفر شهود عدول عيان مستقلين", "أغلبية", "VERIFIED", "MODERN", 0.85),
                (3, 3, None, "HISTORICAL_RULE", "فحص الأوراق الموثقة القديمة في النزاع التاريخي", "مرور أكثر من عشر سنوات على الخلاف", "أغلبية", "VERIFIED", "OLD", 0.80),
                (4, 4, None, "SANAA_RULE", "تسوية النزاع بنطاق صنعاء", "قيمة المعيار تساوي 1", "إجماع", "VERIFIED", "MODERN", 0.90),
                (5, 5, None, "ADEN_RULE", "تسوية النزاع بنطاق عدن", "قيمة المعيار تساوي 1", "إجماع", "VERIFIED", "MODERN", 0.90)
            ]
            for c_id, s_id, g_id, ref_name, desc, cond, agr, ev, hist, conf in customs_to_seed:
                if not db.query(Custom).filter(Custom.id == c_id).first():
                    db.add(Custom(
                        id=c_id,
                        source_id=s_id,
                        geo_scope_id=g_id,
                        reference_name=ref_name,
                        description=desc,
                        conditions_of_application=cond,
                        agreement_level=agr,
                        evidence_level=ev,
                        historical_period=hist,
                        documentation_confidence=conf,
                        reviewer="المراجع البشري الأول",
                        review_date=datetime.utcnow()
                    ))
            db.flush()

            # Seed Rules
            r1_logic = {
                "preconditions": {
                    "field": "has_contract",
                    "operator": "EQUALS",
                    "value": True
                },
                "conclusions": [{
                    "field": "recommendation",
                    "value": "التسوية بناءً على الشروط المكتوبة في العقد",
                    "confidence": 0.9,
                    "explanation": "يتم فحص بنود العقد المكتوب وتطبيقها بحذافيرها لحل النزاع."
                }],
                "priority": 10,
                "enabled": True,
                "explanation": "التسوية والالتزام بالعقود المكتوبة.",
                "source_reference": "SOURCE-COMMUNITY-GUIDE"
            }
            r2_logic = {
                "preconditions": {
                    "field": "has_witnesses",
                    "operator": "EQUALS",
                    "value": True
                },
                "conclusions": [{
                    "field": "recommendation",
                    "value": "الاستماع لشهادة الشهود لترجيح الحل العادل",
                    "confidence": 0.8,
                    "explanation": "يتعين الاستماع لإفادات الشهود لتحديد المسؤوليات والالتزامات."
                }],
                "priority": 5,
                "enabled": True,
                "explanation": "الاعتماد على شهادة الشهود لترجيح الحل.",
                "source_reference": "SOURCE-WITNESS-RULES"
            }
            r3_logic = {
                "preconditions": {
                    "field": "is_historical_dispute",
                    "operator": "EQUALS",
                    "value": True
                },
                "conclusions": [{
                    "field": "recommendation",
                    "value": "إحالة النزاع التاريخي لمراجعة الأوراق القديمة الموثقة",
                    "confidence": 0.85,
                    "explanation": "النزاعات التي مر عليها زمن طويل تتطلب مراجعة دقيقة للمستندات والملكيات القديمة."
                }],
                "priority": 8,
                "enabled": True,
                "explanation": "الرجوع للوثائق التاريخية لحل النزاع.",
                "source_reference": "SOURCE-HISTORICAL-DOCS"
            }
            r4_logic = {
                "preconditions": {
                    "field": "input_val",
                    "operator": "EQUALS",
                    "value": 1.0
                },
                "conclusions": [{
                    "field": "outcome",
                    "value": "قرار خاص بنطاق صنعاء",
                    "confidence": 1.0,
                    "explanation": "التوجيه الجغرافي الخاص بمدينة صنعاء."
                }],
                "priority": 1,
                "enabled": True,
                "explanation": "قاعدة فرعية لصنعاء.",
                "source_reference": "SOURCE-SANAA",
                "applicability_metadata": {}
            }
            r5_logic = {
                "preconditions": {
                    "field": "input_val",
                    "operator": "EQUALS",
                    "value": 1.0
                },
                "conclusions": [{
                    "field": "outcome",
                    "value": "قرار خاص بنطاق عدن",
                    "confidence": 1.0,
                    "explanation": "التوجيه الجغرافي الخاص بمدينة عدن."
                }],
                "priority": 1,
                "enabled": True,
                "explanation": "قاعدة فرعية لعدن.",
                "source_reference": "SOURCE-ADEN",
                "applicability_metadata": {}
            }

            rules_to_seed = [
                ("RULE-CONTRACT-RESOLVE", 1, r1_logic),
                ("RULE-WITNESS-RESOLVE", 2, r2_logic),
                ("RULE-HISTORICAL-RESOLVE", 3, r3_logic),
                ("RULE-SANAA-CONFLICT", 4, r4_logic),
                ("RULE-ADEN-CONFLICT", 5, r5_logic)
            ]
            for r_id, c_id, logic_dict in rules_to_seed:
                if not db.query(Rule).filter(Rule.id == r_id).first():
                    db.add(Rule(
                        id=r_id,
                        custom_id=c_id,
                        logic_json=json.dumps(logic_dict),
                        is_active=True
                    ))
            db.flush()

            # Seed Provenance links (CustomSource)
            for cs_id, cust_id, src_id, r_type in [
                (1, 1, 1, "PRIMARY"),
                (2, 2, 2, "PRIMARY"),
                (3, 3, 3, "PRIMARY"),
                (4, 4, 4, "PRIMARY"),
                (5, 5, 5, "PRIMARY")
            ]:
                if not db.query(CustomSource).filter(CustomSource.id == cs_id).first():
                    db.add(CustomSource(id=cs_id, custom_id=cust_id, source_id=src_id, relationship_type=r_type))

            db.commit()
    except Exception as e:
        db.rollback()
        print("Error during seed_demo_data:", e)
    finally:
        db.close()

    yield

app = FastAPI(
    title="AL-SHEIKH (الشيخ) Expert Decision Support System",
    version="1.0.0",
    description="Offline-first, Arabic-first expert decision support system for dispute mediation.",
    lifespan=lifespan
)

# CORS support for offline local development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register endpoints router
app.include_router(consultations.router, prefix="/api/v1")

@app.get("/api/v1/health")
async def health_check():
    return {
        "status": "ok",
        "application": "AL-SHEIKH"
    }
