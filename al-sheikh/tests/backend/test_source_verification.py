import os
import pytest
from pathlib import Path
from datetime import datetime
from sqlalchemy.orm import Session

# Setup test DB path environment variable to isolate the test database
TEST_DB_PATH = str(Path(__file__).resolve().parents[2] / "data" / "test_al_sheikh.db")
os.environ["AL_SHEIKH_DB_PATH"] = TEST_DB_PATH

from app.db.session import init_db, engine, SessionLocal
from app.db.models import Base, Source, Custom, CustomSource, AuditLog, GeographicalScope
from app.services import source_service

@pytest.fixture(scope="module", autouse=True)
def setup_test_db():
    # Remove existing test DB if any
    test_db_file = Path(TEST_DB_PATH)
    if test_db_file.exists():
        try:
            test_db_file.unlink()
        except OSError:
            pass

    # Initialize database
    init_db()

    yield

    # Teardown
    engine.dispose()
    if test_db_file.exists():
        try:
            test_db_file.unlink()
            for suffix in ["-wal", "-shm"]:
                extra = Path(f"{TEST_DB_PATH}{suffix}")
                if extra.exists():
                    extra.unlink()
        except OSError:
            pass


@pytest.fixture
def db_session():
    session = SessionLocal()
    try:
        yield session
    finally:
        session.rollback()
        session.close()


# 1. Creating a source.
def test_create_source(db_session):
    source_data = {
        "title": "DEMO_SOURCE_001: Historical Arbitration Principles",
        "author": "DEMO_AUTHOR: Al-Asbahi",
        "reliability_classification": "MEDIUM",
        "verification_status": "UNVERIFIED",
        "language": "Arabic",
        "notes": "Test creation notes"
    }
    source = source_service.create_source(db_session, source_data)
    assert source.id is not None
    assert source.title == source_data["title"]
    assert source.author == source_data["author"]
    assert source.reliability_classification == "MEDIUM"
    assert source.verification_status == "UNVERIFIED"

    # Also check audit trail
    audit_log = db_session.query(AuditLog).filter(AuditLog.action == "source_created").order_by(AuditLog.id.desc()).first()
    assert audit_log is not None
    assert f'"source_id": {source.id}' in audit_log.detail_payload


# 2. Reading a source.
def test_read_source(db_session):
    source_data = {
        "title": "DEMO_SOURCE_002: Traditional Mediation Protocols",
        "author": "DEMO_AUTHOR: Al-Hakami",
        "reliability_classification": "HIGH",
        "verification_status": "UNVERIFIED"
    }
    created = source_service.create_source(db_session, source_data)
    retrieved = source_service.get_source(db_session, created.id)
    assert retrieved is not None
    assert retrieved.title == created.title
    assert retrieved.reliability_classification == "HIGH"


# 3. Linking a source to a custom.
def test_link_source_to_custom(db_session):
    source = source_service.create_source(db_session, {
        "title": "DEMO_SOURCE_003: Tribal Councils Protocol",
        "author": "DEMO_AUTHOR: Al-Hamdani"
    })
    custom = Custom(
        description="DEMO_CUSTOM_001: Mediation in crop damage disputes",
        conditions_of_application="When livestock damages crops",
        agreement_level="Majority",
        evidence_level="UNVERIFIED",
        documentation_confidence=0.8
    )
    db_session.add(custom)
    db_session.flush()

    link = source_service.link_source_to_custom(
        db_session,
        custom_id=custom.id,
        source_id=source.id,
        relationship_type="PRIMARY",
        page_section="Chapter 2, Page 45",
        reference_locator="LOC-789"
    )
    assert link.id is not None
    assert link.custom_id == custom.id
    assert link.source_id == source.id
    assert link.relationship_type == "PRIMARY"
    assert link.page_section == "Chapter 2, Page 45"

    # Verify relationship queries work
    provenance = source_service.get_source_provenance(db_session, custom.id)
    assert len(provenance) == 1
    assert provenance[0].source.title == source.title


# 4. Multiple sources linked to one custom.
def test_multiple_sources_linked_to_one_custom(db_session):
    source1 = source_service.create_source(db_session, {"title": "DEMO_SOURCE_004A", "author": "DEMO_AUTHOR1"})
    source2 = source_service.create_source(db_session, {"title": "DEMO_SOURCE_004B", "author": "DEMO_AUTHOR2"})
    custom = Custom(
        description="DEMO_CUSTOM_002: Boundary division rituals",
        conditions_of_application="None",
        agreement_level="Unanimous",
        evidence_level="UNVERIFIED",
        documentation_confidence=0.9
    )
    db_session.add(custom)
    db_session.flush()

    source_service.link_source_to_custom(db_session, custom.id, source1.id, "PRIMARY")
    source_service.link_source_to_custom(db_session, custom.id, source2.id, "SUPPORTING")

    provenance = source_service.get_source_provenance(db_session, custom.id)
    assert len(provenance) == 2
    titles = {p.source.title for p in provenance}
    assert "DEMO_SOURCE_004A" in titles
    assert "DEMO_SOURCE_004B" in titles


# 5. Conflicting sources preserved.
def test_conflicting_sources_preserved(db_session):
    source1 = source_service.create_source(db_session, {"title": "DEMO_SOURCE_005A", "author": "DEMO_AUTHOR1"})
    source2 = source_service.create_source(db_session, {"title": "DEMO_SOURCE_005B", "author": "DEMO_AUTHOR2"})
    custom = Custom(
        description="DEMO_CUSTOM_003: Water rights allocation",
        conditions_of_application="None",
        agreement_level="Majority",
        evidence_level="DISPUTED",
        conflicting_sources="DEMO_SOURCE_005B",
        documentation_confidence=0.7
    )
    db_session.add(custom)
    db_session.flush()

    source_service.link_source_to_custom(db_session, custom.id, source1.id, "PRIMARY")
    source_service.link_source_to_custom(db_session, custom.id, source2.id, "CONFLICTING")

    provenance = source_service.get_source_provenance(db_session, custom.id)
    assert len(provenance) == 2
    types = [p.relationship_type for p in provenance]
    assert "PRIMARY" in types
    assert "CONFLICTING" in types


# 6. Valid verification transition.
def test_valid_verification_transitions(db_session):
    # Transition Source: UNVERIFIED -> UNDER_REVIEW -> VERIFIED
    source = source_service.create_source(db_session, {
        "title": "DEMO_SOURCE_006: Arbitration Codes",
        "author": "DEMO_AUTHOR: Al-Hajri"
    })
    assert source.verification_status == "UNVERIFIED"

    # Transition to UNDER_REVIEW
    source_service.update_source_review(
        db_session,
        source_id=source.id,
        reviewer="DEMO_REVIEWER: Al-Wazir",
        review_date=datetime.utcnow(),
        reliability_classification="MEDIUM",
        verification_status="UNDER_REVIEW"
    )
    assert source.verification_status == "UNDER_REVIEW"

    # Transition to VERIFIED via verify_source()
    source_service.verify_source(
        db_session,
        source_id=source.id,
        reviewer="DEMO_REVIEWER: Al-Wazir",
        review_date=datetime.utcnow(),
        notes="High confidence review completed"
    )
    assert source.verification_status == "VERIFIED"


# 7. Invalid verification transition rejected.
def test_invalid_verification_transition_rejected(db_session):
    source = source_service.create_source(db_session, {
        "title": "DEMO_SOURCE_007: Unverified Manual",
        "author": "DEMO_AUTHOR: Al-Sana'ani"
    })
    assert source.verification_status == "UNVERIFIED"

    # Attempt direct transition from UNVERIFIED to VERIFIED via verify_source (should fail)
    with pytest.raises(ValueError) as exc:
        source_service.verify_source(
            db_session,
            source_id=source.id,
            reviewer="DEMO_REVIEWER",
            review_date=datetime.utcnow()
        )
    assert "Must first go through UNDER_REVIEW" in str(exc.value)

    # Attempt direct transition from UNVERIFIED to VERIFIED via update_source_review (should fail)
    with pytest.raises(ValueError) as exc:
        source_service.update_source_review(
            db_session,
            source_id=source.id,
            reviewer="DEMO_REVIEWER",
            review_date=datetime.utcnow(),
            reliability_classification="MEDIUM",
            verification_status="VERIFIED"
        )
    assert "Direct transition to VERIFIED is not allowed using update_source_review" in str(exc.value)


# 8. VERIFIED without provenance rejected.
def test_verified_without_provenance_rejected(db_session):
    custom = Custom(
        description="DEMO_CUSTOM_004: Arbitrated trade rates",
        conditions_of_application="None",
        agreement_level="Majority",
        evidence_level="SUPPORTED",
        documentation_confidence=0.8
    )
    db_session.add(custom)
    db_session.flush()

    # Try to verify Custom directly (should fail since no linked sources exist)
    with pytest.raises(ValueError) as exc:
        source_service.verify_custom(
            db_session,
            custom_id=custom.id,
            reviewer="DEMO_REVIEWER",
            review_date=datetime.utcnow()
        )
    assert "VERIFIED knowledge requires traceable provenance" in str(exc.value)


# 9. DEMO cannot become production recommendation evidence.
def test_demo_cannot_produce_production_recommendation(db_session):
    custom = Custom(
        description="DEMO_CUSTOM_005",
        conditions_of_application="None",
        agreement_level="Unanimous",
        evidence_level="DEMO",
        documentation_confidence=0.5
    )
    res = source_service.validate_evidence_recommendation(custom, is_production=True)
    assert res["eligible"] is False
    assert "DEMO knowledge cannot produce production recommendations" in res["reason"]


# 10. UNVERIFIED cannot become authoritative evidence automatically.
def test_unverified_cannot_become_authoritative_automatically(db_session):
    custom = Custom(
        description="DEMO_CUSTOM_006",
        conditions_of_application="None",
        agreement_level="Majority",
        evidence_level="UNVERIFIED",
        documentation_confidence=0.5
    )
    # Check that recommendation logic rejects it
    res = source_service.validate_evidence_recommendation(custom)
    assert res["eligible"] is False
    assert "UNVERIFIED knowledge cannot produce authoritative recommendations" in res["reason"]

    # Verify that trying to transition directly from UNVERIFIED to VERIFIED raises a ValueError
    with pytest.raises(ValueError):
        source_service.update_custom_review(
            db_session,
            custom_id=custom.id,
            reviewer="DEMO_REVIEWER",
            review_date=datetime.utcnow(),
            evidence_level="VERIFIED"
        )


# 11. Audit records created for verification actions.
def test_audit_records_created_for_verification_actions(db_session):
    source = source_service.create_source(db_session, {
        "title": "DEMO_SOURCE_011: Protocol of Mediation",
        "author": "DEMO_AUTHOR: Al-Razi"
    })

    # 1. Source creation audit log
    log1 = db_session.query(AuditLog).filter(AuditLog.action == "source_created").order_by(AuditLog.id.desc()).first()
    assert log1 is not None
    assert f'"source_id": {source.id}' in log1.detail_payload

    # 2. Transition to UNDER_REVIEW
    source_service.update_source_review(
        db_session,
        source_id=source.id,
        reviewer="DEMO_REVIEWER: Al-Shafi",
        review_date=datetime.utcnow(),
        reliability_classification="HIGH",
        verification_status="UNDER_REVIEW"
    )
    log2 = db_session.query(AuditLog).filter(AuditLog.action == "source_updated").order_by(AuditLog.id.desc()).first()
    assert log2 is not None
    assert f'"new_status": "UNDER_REVIEW"' in log2.detail_payload

    # 3. Transition to VERIFIED
    source_service.verify_source(
        db_session,
        source_id=source.id,
        reviewer="DEMO_REVIEWER: Al-Shafi",
        review_date=datetime.utcnow(),
        notes="All clear"
    )
    log3 = db_session.query(AuditLog).filter(AuditLog.action == "verification_approved").order_by(AuditLog.id.desc()).first()
    assert log3 is not None
    assert f'"status": "VERIFIED"' in log3.detail_payload


# 12. No fabricated production knowledge exists.
def test_no_fabricated_production_knowledge_exists(db_session):
    # This test queries the test database to verify that only DEMO/TEST elements exist.
    all_customs = db_session.query(Custom).all()
    for c in all_customs:
        assert "DEMO" in c.description or c.evidence_level == "DEMO"

    all_sources = db_session.query(Source).all()
    for s in all_sources:
        assert "DEMO" in s.title or "DEMO" in s.author or s.verification_status == "DEMO"
