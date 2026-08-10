import os
import pytest
import json
from pathlib import Path
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

# Set environment variable before importing session or models to isolate the test database
TEST_DB_PATH = str(Path(__file__).resolve().parents[2] / "data" / "test_kb_manager_db.db")
os.environ["AL_SHEIKH_DB_PATH"] = TEST_DB_PATH

from app.db.session import init_db, engine, SessionLocal
from app.db.models import (
    Base, Source, Custom, CustomSource, Rule, ExceptionModel,
    Community, GeographicalScope, AuditLog, KnowledgeVersion
)
from app.services.kb_manager_service import (
    create_version, list_versions, get_version, activate_version, archive_version,
    import_kb_package, export_kb_package, check_integrity, validate_version_format
)

@pytest.fixture(scope="function", autouse=True)
def setup_test_db():
    # Make sure we clean up database tables cleanly
    Base.metadata.drop_all(bind=engine)
    init_db()
    yield
    # Clean up after test
    Base.metadata.drop_all(bind=engine)


@pytest.fixture
def db_session():
    session = SessionLocal()
    try:
        yield session
    finally:
        session.rollback()
        session.close()


def get_valid_demo_package():
    """Helper to return a completely valid package containing synthetic DEMO data."""
    return {
        "manifest": {
            "package_id": "PKG-1.0.0",
            "semver": "1.0.0",
            "exported_at": "2023-10-27T10:00:00Z",
            "format_version": "1.0",
            "description": "Base DEMO Ruleset"
        },
        "sources": [
            {
                "id": 1,
                "title": "DEMO Manual of Mediation Rules",
                "author": "Dr. Test Author",
                "reliability_classification": "HIGH",
                "verification_status": "VERIFIED",
                "notes": "Used only for sandbox tests."
            }
        ],
        "geographical_scopes": [
            {
                "id": 1,
                "name": "DEMO Test Province",
                "parent_id": None
            }
        ],
        "communities": [
            {
                "id": 1,
                "name": "DEMO Test Community",
                "scope_id": 1
            }
        ],
        "customs": [
            {
                "id": 1,
                "source_id": 1,
                "geo_scope_id": 1,
                "reference_name": "DEMO_RECONCILIATION_CUSTOM",
                "description": "Standard demo reconciliation procedure.",
                "conditions_of_application": "When two demo agents disagree.",
                "agreement_level": "Unanimous",
                "evidence_level": "DEMO",
                "verification_status": "UNVERIFIED",
                "documentation_confidence": 0.95
            }
        ],
        "rules": [
            {
                "id": "DEMO-RULE-001",
                "custom_id": 1,
                "logic_json": '{"preconditions": {"facts": [{"key": "disagreement", "operator": "==", "value": true}]}, "conclusions": {"actions": [{"type": "recommend", "parameters": {"msg": "Arbitrate"}}]}}',
                "is_active": True
            }
        ],
        "exceptions": [
            {
                "id": 1,
                "custom_id": 1,
                "exception_desc": "Demo safety override active",
                "logic_override": '{"preconditions": {"facts": [{"key": "safety_risk", "operator": "==", "value": true}]}, "conclusions": {"actions": [{"type": "stop"}]}}'
            }
        ],
        "provenance_relationships": [
            {
                "id": 1,
                "custom_id": 1,
                "source_id": 1,
                "relationship_type": "PRIMARY",
                "page_section": "Chapter 2",
                "reference_locator": "Page 10"
            }
        ],
        "metadata": {
            "status": "draft"
        }
    }


def get_valid_production_package():
    """Helper to return a completely valid package containing production-level data (non-Yemeni)."""
    return {
        "manifest": {
            "package_id": "PKG-2.0.0",
            "semver": "2.0.0",
            "exported_at": "2023-10-27T10:00:00Z",
            "format_version": "1.0",
            "description": "Authoritative General Guidelines"
        },
        "sources": [
            {
                "id": 2,
                "title": "General Compendium of Customary Arbitration Agreements",
                "author": "Global Academy of Customary Justice",
                "reliability_classification": "HIGH",
                "verification_status": "VERIFIED",
                "notes": "Highly trusted academic summary."
            }
        ],
        "geographical_scopes": [
            {
                "id": 2,
                "name": "General Desert Steppe Valley",
                "parent_id": None
            }
        ],
        "communities": [
            {
                "id": 2,
                "name": "General Valley Tribe",
                "scope_id": 2
            }
        ],
        "customs": [
            {
                "id": 2,
                "source_id": 2,
                "geo_scope_id": 2,
                "reference_name": "PROD_WATER_SHARING_CUSTOM",
                "description": "Standard agricultural water sharing guidelines.",
                "conditions_of_application": "When irrigation turns are disputed.",
                "agreement_level": "Majority",
                "evidence_level": "SUPPORTED",
                "verification_status": "UNDER_REVIEW",
                "documentation_confidence": 0.85
            }
        ],
        "rules": [
            {
                "id": "PROD-RULE-001",
                "custom_id": 2,
                "logic_json": '{"preconditions": {"facts": [{"key": "water_dispute", "operator": "==", "value": true}]}, "conclusions": {"actions": [{"type": "recommend", "parameters": {"msg": "Rotate turns"}}]}}',
                "is_active": True
            }
        ],
        "exceptions": [],
        "provenance_relationships": [
            {
                "id": 2,
                "custom_id": 2,
                "source_id": 2,
                "relationship_type": "PRIMARY",
                "page_section": "Section 4",
                "reference_locator": "Clause 1a"
            }
        ],
        "metadata": {
            "status": "draft"
        }
    }


# ==============================================================================
# PART 1: VERSIONING, RETRIEVAL, ARCHIVAL & INTEGRITY TESTS
# ==============================================================================

def test_version_validation():
    """Verify version semver validation rules."""
    assert validate_version_format("1.0.0") is True
    assert validate_version_format("2.34.0") is True
    assert validate_version_format("0.0.1") is True
    assert validate_version_format("1.0") is False
    assert validate_version_format("1.0.0-beta") is False
    assert validate_version_format("abc.def.ghi") is False


def test_version_creation_and_retrieval(db_session):
    """Test creating and retrieving knowledge base versions."""
    # Create valid version
    v1 = create_version(db_session, "1.0.0", {"desc": "First release"})
    assert v1.semver == "1.0.0"

    # Creating duplicate semver must fail
    with pytest.raises(ValueError) as exc:
        create_version(db_session, "1.0.0")
    assert "already exists" in str(exc.value)

    # Creating invalid semver format must fail
    with pytest.raises(ValueError) as exc:
        create_version(db_session, "invalid_version")
    assert "Invalid semver format" in str(exc.value)

    # Retrieve versions
    versions = list_versions(db_session)
    assert len(versions) == 1
    assert versions[0].semver == "1.0.0"

    # Get specific version
    retrieved = get_version(db_session, "1.0.0")
    assert retrieved is not None
    assert retrieved.semver == "1.0.0"


def test_version_activation_and_archival(db_session):
    """Verify selecting active version and archiving versions."""
    create_version(db_session, "1.0.0")
    create_version(db_session, "2.0.0")

    # Activate version
    v1_act = activate_version(db_session, "1.0.0")
    meta1 = json.loads(v1_act.metadata_json)
    assert meta1["status"] == "active"

    # Activate another version (ensures previous is set to inactive)
    v2_act = activate_version(db_session, "2.0.0")
    meta2 = json.loads(v2_act.metadata_json)
    assert meta2["status"] == "active"

    meta1_updated = json.loads(get_version(db_session, "1.0.0").metadata_json)
    assert meta1_updated["status"] == "inactive"

    # Archive version
    v1_arc = archive_version(db_session, "1.0.0")
    meta1_arc = json.loads(v1_arc.metadata_json)
    assert meta1_arc["status"] == "archived"


def test_integrity_checker_pass_and_errors(db_session):
    """Test the integrity checker reports correctly."""
    # Empty DB has PASS status
    report = check_integrity(db_session)
    assert report["status"] == "PASS"
    assert len(report["errors"]) == 0

    # Let's create an orphan production custom (no linked sources in CustomSource)
    orphan = Custom(
        id=10,
        description="Orphan production custom",
        conditions_of_application="None",
        agreement_level="Consensus",
        evidence_level="SUPPORTED",
        documentation_confidence=0.8
    )
    db_session.add(orphan)
    db_session.commit()

    report = check_integrity(db_session)
    assert report["status"] == "ERROR"
    assert any("has no source references" in err for err in report["errors"])


# ==============================================================================
# PART 2: PACKAGE IMPORT, EXPORT, ROLLBACK, RULES & METADATA
# ==============================================================================

def test_valid_package_import(db_session):
    """Test importing a completely valid DEMO package."""
    pkg = get_valid_demo_package()
    res = import_kb_package(db_session, pkg)
    assert res["status"] == "PASS"
    assert res["imported_version"] == "1.0.0"

    # Verify entities are written in DB
    assert db_session.query(Source).count() == 1
    assert db_session.query(Custom).count() == 1
    assert db_session.query(Rule).count() == 1
    assert db_session.query(CustomSource).count() == 1

    # Verify audit logs contain appropriate entries
    logs = db_session.query(AuditLog).all()
    actions = [log.action for log in logs]
    assert "import started" in actions
    assert "import completed" in actions


def test_invalid_package_rejection_and_transaction_rollback(db_session):
    """Verify that any validation error completely rolls back the import."""
    pkg = get_valid_demo_package()
    # Let's make the rule invalid by inserting an invalid operator
    pkg["rules"][0]["logic_json"] = '{"preconditions": {"facts": [{"key": "disagreement", "operator": "INVALID_OP", "value": true}]}, "conclusions": {"actions": []}}'

    with pytest.raises(ValueError) as exc:
        import_kb_package(db_session, pkg)
    assert "Rule validation failed" in str(exc.value)

    # Verify that database remains completely clean (transaction rolled back)
    assert db_session.query(KnowledgeVersion).count() == 0
    assert db_session.query(Source).count() == 0
    assert db_session.query(Custom).count() == 0
    assert db_session.query(Rule).count() == 0

    # Audit logs must contain 'import rejected'
    logs = db_session.query(AuditLog).all()
    actions = [log.action for log in logs]
    assert "import rejected" in actions


def test_missing_source_rejection(db_session):
    """Verify that a production custom without a valid source is rejected."""
    pkg = get_valid_production_package()
    # Remove the provenance relationship linking custom to source
    pkg["provenance_relationships"] = []

    with pytest.raises(ValueError) as exc:
        import_kb_package(db_session, pkg)
    assert "Production custom without a source" in str(exc.value)


def test_broken_provenance_detection(db_session):
    """Verify integrity check catches broken links in CustomSource table."""
    db_session.execute(text("PRAGMA foreign_keys=OFF"))
    # Manually seed a broken relationship record pointing to non-existent custom
    rel = CustomSource(
        id=99,
        custom_id=9999,  # Doesn't exist
        source_id=1,      # Doesn't exist
        relationship_type="PRIMARY"
    )
    db_session.add(rel)
    db_session.commit()
    db_session.execute(text("PRAGMA foreign_keys=ON"))

    report = check_integrity(db_session)
    assert report["status"] == "ERROR"
    assert any("points to missing custom ID 9999" in err for err in report["errors"])


def test_duplicate_identifier_rejection(db_session):
    """Test importing duplicate IDs in package, or overwriting silently is rejected."""
    pkg = get_valid_demo_package()
    # Inject duplicate source ID inside package
    pkg["sources"].append({
        "id": 1,
        "title": "Duplicate Source",
        "author": "Another Author"
    })

    with pytest.raises(ValueError) as exc:
        import_kb_package(db_session, pkg)
    assert "Duplicate identifiers detected" in str(exc.value)


def test_export_import_round_trip(db_session):
    """Verify that exporting an imported version preserves all elements perfectly."""
    pkg = get_valid_demo_package()
    # Inject Arabic UTF-8 text to explicitly test Arabic preservation
    pkg["customs"][0]["description"] = "إجراءات الصلح النموذجية لفض النزاعات"
    import_kb_package(db_session, pkg)

    # Export
    exported = export_kb_package(db_session, "1.0.0")
    assert exported["manifest"]["semver"] == "1.0.0"
    assert len(exported["sources"]) == 1
    assert len(exported["customs"]) == 1
    assert len(exported["rules"]) == 1

    # Verify reference name is preserved perfectly
    assert exported["customs"][0]["reference_name"] == "DEMO_RECONCILIATION_CUSTOM"

    # Verify Arabic UTF-8 text is preserved perfectly
    assert exported["customs"][0]["description"] == "إجراءات الصلح النموذجية لفض النزاعات"

    # Cleanup DB to test importing the exported package
    db_session.query(CustomSource).delete()
    db_session.query(ExceptionModel).delete()
    db_session.query(Rule).delete()
    db_session.query(Custom).delete()
    db_session.query(Source).delete()
    db_session.query(Community).delete()
    db_session.query(GeographicalScope).delete()
    db_session.query(KnowledgeVersion).delete()
    db_session.commit()

    # Re-import under a new version (e.g. 1.1.0)
    exported["manifest"]["semver"] = "1.1.0"
    exported["manifest"]["package_id"] = "PKG-1.1.0"
    res = import_kb_package(db_session, exported)
    assert res["status"] == "PASS"
    assert db_session.query(KnowledgeVersion).count() == 1
    assert db_session.query(Custom).count() == 1

    reimported_custom = db_session.query(Custom).first()
    assert reimported_custom.reference_name == "DEMO_RECONCILIATION_CUSTOM"
    assert reimported_custom.description == "إجراءات الصلح النموذجية لفض النزاعات"


def test_conflicting_sources_preserved(db_session):
    """Verify conflicting sources are not omitted on export."""
    pkg = get_valid_production_package()
    # Add conflicting sources text
    pkg["customs"][0]["conflicting_sources"] = "Alternative Historical Compendium, Codex B"

    import_kb_package(db_session, pkg)

    exported = export_kb_package(db_session, "2.0.0")
    assert exported["customs"][0]["conflicting_sources"] == "Alternative Historical Compendium, Codex B"


def test_demo_never_treated_as_authoritative(db_session):
    """Verify DEMO rules and customs cannot be upgraded or treated as authoritative."""
    # Standard helper verification
    pkg = get_valid_demo_package()
    import_kb_package(db_session, pkg)

    custom = db_session.query(Custom).first()
    assert custom.evidence_level == "DEMO"

    # Verify that a DEMO record is explicitly marked and cannot be treated as authoritative in consultations
    from app.services.source_service import validate_evidence_recommendation
    rec_val = validate_evidence_recommendation(custom, is_production=True)
    assert rec_val["eligible"] is False
    assert "DEMO knowledge cannot produce production recommendations" in rec_val["reason"]


def test_no_fabricated_production_knowledge(db_session):
    """Verify that any attempt to import real-sounding but fabricated Yemeni customary records is strictly rejected."""
    pkg = get_valid_production_package()
    # Inject real-sounding but fabricated Yemeni manuscript
    pkg["sources"][0]["title"] = "The Ancient Yemen Customary Tribal Truces of Sana'a and Marib"

    with pytest.raises(ValueError) as exc:
        import_kb_package(db_session, pkg)
    assert "Prohibited Yemeni customary" in str(exc.value)
