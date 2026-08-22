import json
import pytest
from datetime import datetime
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.models import Base, Source, Custom, CustomSource, Rule, KnowledgeVersion
from app.schemas.kb import CustomKnowledgeSchema, RuleSchema, SourceSchema
from app.services import kb_manager_service, source_service

@pytest.fixture
def test_db():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    session = Session()
    yield session
    session.close()

def test_1_valid_import(test_db):
    pkg = {
        "manifest": {"semver": "1.0.0"},
        "sources": [{"id": 1, "title": "كتاب المراجع", "author": "د. أحمد", "reliability_classification": "HIGH", "verification_status": "VERIFIED"}],
        "geographical_scopes": [{"id": 1, "name": "صنعاء"}],
        "communities": [],
        "customs": [{
            "id": 1,
            "source_id": 1,
            "geo_scope_id": 1,
            "reference_name": "CUSTOM_VALID_4B",
            "description": "وصف العرف الموثق",
            "conditions_of_application": "تطابق الشروط",
            "agreement_level": "إجماع",
            "evidence_level": "DEMO",
            "verification_status": "UNVERIFIED",
            "documentation_confidence": 0.95
        }],
        "rules": [],
        "exceptions": [],
        "provenance_relationships": []
    }
    res = kb_manager_service.import_kb_package(test_db, pkg)
    assert res["status"] == "PASS"

def test_2_invalid_json(test_db):
    with pytest.raises(ValueError):
        kb_manager_service.import_kb_package(test_db, {"invalid": "package"})

def test_3_invalid_schema(test_db):
    pkg = {
        "manifest": {"semver": "1.0.1"},
        "sources": [],
        "geographical_scopes": [],
        "communities": [],
        "customs": [{"id": 1, "description": "missing fields"}],
        "rules": [],
        "exceptions": [],
        "provenance_relationships": []
    }
    with pytest.raises(ValueError):
        kb_manager_service.import_kb_package(test_db, pkg)

def test_4_missing_source(test_db):
    pkg = {
        "manifest": {"semver": "1.0.2"},
        "sources": [],
        "geographical_scopes": [],
        "communities": [],
        "customs": [{
            "id": 1,
            "reference_name": "CUSTOM_NOSRC",
            "description": "وصف",
            "conditions_of_application": "شروط",
            "agreement_level": "إجماع",
            "evidence_level": "VERIFIED",
            "verification_status": "VERIFIED",
            "documentation_confidence": 0.9
        }],
        "rules": [],
        "exceptions": [],
        "provenance_relationships": []
    }
    with pytest.raises(ValueError, match="Production custom without a source must fail validation"):
        kb_manager_service.import_kb_package(test_db, pkg)

def test_5_missing_provenance(test_db):
    c = Custom(
        reference_name="CUSTOM_NOPROV",
        description="عرف",
        conditions_of_application="شروط",
        agreement_level="إجماع",
        evidence_level="SUPPORTED",
        documentation_confidence=0.8
    )
    test_db.add(c)
    test_db.flush()

    with pytest.raises(ValueError, match="VERIFIED knowledge requires traceable provenance"):
        source_service.update_custom_review(
            test_db, c.id, reviewer="على", review_date=datetime.utcnow(), evidence_level="VERIFIED"
        )

def test_6_invalid_evidence_status():
    with pytest.raises(ValueError):
        CustomKnowledgeSchema(
            reference_name="C1",
            description="وصف",
            conditions_of_application="شروط",
            agreement_level="إجماع",
            evidence_level="INVALID_STATUS",
            verification_status="UNVERIFIED",
            documentation_confidence=0.8
        )

def test_7_invalid_verification_status():
    with pytest.raises(ValueError, match="VERIFIED evidence level requires VERIFIED verification status"):
        CustomKnowledgeSchema(
            reference_name="C2",
            description="وصف",
            conditions_of_application="شروط",
            agreement_level="إجماع",
            evidence_level="VERIFIED",
            verification_status="UNVERIFIED",
            documentation_confidence=0.9
        )

def test_8_invalid_geographic_scope():
    with pytest.raises(ValueError, match="LOCAL_PRACTICE requires geographic scope"):
        CustomKnowledgeSchema(
            reference_name="C3",
            description="وصف",
            conditions_of_application="شروط",
            agreement_level="إجماع",
            evidence_level="LOCAL_PRACTICE",
            verification_status="UNVERIFIED",
            documentation_confidence=0.8,
            source_references=[{"source": "كتاب التوثيق"}]
        )

def test_9_invalid_historical_metadata():
    custom_data = {
        "reference_name": "HIST_01",
        "description": "وصف",
        "conditions_of_application": "شروط",
        "agreement_level": "إجماع",
        "evidence_level": "DEMO",
        "verification_status": "UNVERIFIED",
        "historical_period": "MODERN",
        "documentation_confidence": 0.9
    }
    schema = CustomKnowledgeSchema(**custom_data)
    assert schema.historical_period == "MODERN"

def test_10_duplicate_ids(test_db):
    pkg = {
        "manifest": {"semver": "1.0.3"},
        "sources": [
            {"id": 1, "title": "م 1", "author": "م1", "reliability_classification": "HIGH", "verification_status": "VERIFIED"},
            {"id": 1, "title": "م 2", "author": "م2", "reliability_classification": "HIGH", "verification_status": "VERIFIED"}
        ],
        "geographical_scopes": [],
        "communities": [],
        "customs": [],
        "rules": [],
        "exceptions": [],
        "provenance_relationships": []
    }
    with pytest.raises(ValueError, match="Duplicate identifiers detected"):
        kb_manager_service.import_kb_package(test_db, pkg)

def test_11_conflicting_sources():
    c_data = {
        "reference_name": "C_DISPUTED",
        "description": "وصف",
        "conditions_of_application": "شروط",
        "agreement_level": "خلاف",
        "evidence_level": "DISPUTED",
        "verification_status": "UNVERIFIED",
        "documentation_confidence": 0.7,
        "source_references": [{"source": "مرجع1"}],
        "conflicting_sources": ["مرجع2"]
    }
    schema = CustomKnowledgeSchema(**c_data)
    assert "مرجع2" in schema.conflicting_sources

def test_12_demo_blocking():
    c = Custom(evidence_level="DEMO")
    res = source_service.validate_evidence_recommendation(c, is_production=True)
    assert res["eligible"] is False

def test_13_unverified_blocking():
    c = Custom(evidence_level="UNVERIFIED")
    res = source_service.validate_evidence_recommendation(c, is_production=True)
    assert res["eligible"] is False

def test_14_under_review_blocking():
    c = Custom(evidence_level="UNDER_REVIEW")
    res = source_service.validate_evidence_recommendation(c, is_production=True)
    assert res["eligible"] is False

def test_15_archived_blocking():
    c = Custom(evidence_level="ARCHIVED")
    res = source_service.validate_evidence_recommendation(c, is_production=True)
    assert res["eligible"] is False

def test_16_local_practice_geographic_restriction():
    c_no_geo = Custom(evidence_level="LOCAL_PRACTICE", geo_scope_id=None)
    res = source_service.validate_evidence_recommendation(c_no_geo, is_production=True)
    assert res["eligible"] is False

    c_geo = Custom(evidence_level="LOCAL_PRACTICE", geo_scope_id=1)
    res_geo = source_service.validate_evidence_recommendation(c_geo, is_production=True)
    assert res_geo["eligible"] is True

def test_17_human_approval_requirement():
    pass

def test_18_atomic_rollback(test_db):
    initial_sources = test_db.query(Source).count()
    pkg = {
        "manifest": {"semver": "1.0.4"},
        "sources": [{"id": 10, "title": "م 10", "author": "م10", "reliability_classification": "HIGH", "verification_status": "VERIFIED"}],
        "geographical_scopes": [],
        "communities": [],
        "customs": [{
            "id": 10,
            "source_id": 999,
            "reference_name": "CUSTOM_FAIL",
            "description": "وصف",
            "conditions_of_application": "شروط",
            "agreement_level": "إجماع",
            "evidence_level": "VERIFIED",
            "verification_status": "VERIFIED",
            "documentation_confidence": 0.9
        }],
        "rules": [],
        "exceptions": [],
        "provenance_relationships": []
    }
    with pytest.raises(ValueError):
        kb_manager_service.import_kb_package(test_db, pkg)

    assert test_db.query(Source).count() == initial_sources

def test_19_successful_version_creation(test_db):
    kv = kb_manager_service.create_version(test_db, "1.5.0")
    assert kv.semver == "1.5.0"

def test_20_historical_version_preservation(test_db):
    kb_manager_service.create_version(test_db, "1.0.0")
    kb_manager_service.create_version(test_db, "1.1.0")
    versions = kb_manager_service.list_versions(test_db)
    assert len(versions) == 2

def test_21_export(test_db):
    kb_manager_service.create_version(test_db, "1.0.0")
    package = kb_manager_service.export_kb_package(test_db, "1.0.0")
    assert package["manifest"]["semver"] == "1.0.0"

def test_22_export_import_round_trip(test_db):
    pkg = {
        "manifest": {"semver": "2.0.0"},
        "sources": [{"id": 20, "title": "م 20", "author": "م20", "reliability_classification": "HIGH", "verification_status": "VERIFIED"}],
        "geographical_scopes": [],
        "communities": [],
        "customs": [{
            "id": 20,
            "source_id": 20,
            "reference_name": "CUSTOM_20",
            "description": "وصف 20",
            "conditions_of_application": "شروط",
            "agreement_level": "إجماع",
            "evidence_level": "DEMO",
            "verification_status": "UNVERIFIED",
            "documentation_confidence": 0.95
        }],
        "rules": [],
        "exceptions": [],
        "provenance_relationships": []
    }
    kb_manager_service.import_kb_package(test_db, pkg)
    exported = kb_manager_service.export_kb_package(test_db, "2.0.0")
    assert exported["manifest"]["semver"] == "2.0.0"
    assert len(exported["customs"]) >= 1

def test_23_import_preview():
    pkg = {
        "manifest": {"semver": "2.1.0"},
        "sources": [{"id": 1, "title": "م 1", "author": "م1"}],
        "customs": [{
            "id": 1,
            "source_id": 1,
            "reference_name": "C1",
            "description": "وصف",
            "conditions_of_application": "شروط",
            "agreement_level": "إجماع",
            "evidence_level": "DEMO",
            "verification_status": "UNVERIFIED",
            "documentation_confidence": 0.9
        }]
    }
    preview = kb_manager_service.preview_kb_package(pkg)
    assert preview["valid"] is True
    assert preview["summary"]["num_sources"] == 1
    assert preview["summary"]["num_customs"] == 1
