import os
import pytest
from pathlib import Path
from sqlalchemy import create_engine, inspect
from sqlalchemy.orm import sessionmaker
from sqlalchemy.exc import IntegrityError, StatementError

# Set environment variable before importing session or models to isolate the test database
TEST_DB_PATH = str(Path(__file__).resolve().parents[2] / "data" / "test_al_sheikh.db")
os.environ["AL_SHEIKH_DB_PATH"] = TEST_DB_PATH

from app.db.session import init_db, engine, SessionLocal
from app.db.models import (
    Base, Source, Custom, CustomSource, Rule, ExceptionModel,
    Community, GeographicalScope, CaseType, Consultation,
    ConsultationAnswer, InferenceResult, TriggeredRule,
    Recommendation, KnowledgeVersion, AuditLog
)

@pytest.fixture(scope="module", autouse=True)
def setup_test_db():
    # Remove existing test DB if any
    test_db_file = Path(TEST_DB_PATH)
    if test_db_file.exists():
        try:
            test_db_file.unlink()
        except OSError:
            pass

    # Initialize the test database
    init_db()

    yield

    # Teardown: close engine connection and remove test DB file
    engine.dispose()
    if test_db_file.exists():
        try:
            # Delete database and its WAL files if they exist
            test_db_file.unlink()
            wal_file = Path(f"{TEST_DB_PATH}-wal")
            if wal_file.exists():
                wal_file.unlink()
            shm_file = Path(f"{TEST_DB_PATH}-shm")
            if shm_file.exists():
                shm_file.unlink()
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


def test_database_initialization():
    """
    Verify that the test database file is created and the folder exists.
    """
    db_file = Path(TEST_DB_PATH)
    assert db_file.exists(), "Test database file was not created by init_db()"


def test_all_tables_exist():
    """
    Verify that all 14 database tables plus custom_sources exist.
    """
    inspector = inspect(engine)
    existing_tables = inspector.get_table_names()

    expected_tables = {
        'sources',
        'customs',
        'custom_sources',
        'rules',
        'exceptions',
        'communities',
        'geographical_scopes',
        'case_types',
        'consultations',
        'consultation_answers',
        'inference_results',
        'triggered_rules',
        'recommendations',
        'knowledge_versions',
        'audit_logs'
    }

    for table in expected_tables:
        assert table in existing_tables, f"Expected table '{table}' was not found in the database. Found: {existing_tables}"


def test_foreign_key_enforcement(db_session):
    """
    Verify that SQLite foreign-key enforcement is enabled and active.
    A Rule referencing a non-existent Custom ID must raise an IntegrityError.
    """
    # Insert a rule pointing to an invalid custom ID (999999)
    bad_rule = Rule(
        id="TEST-RULE-001",
        custom_id=999999,  # Doesn't exist
        logic_json='{"preconditions": {}, "conclusions": {}}',
        is_active=True
    )

    db_session.add(bad_rule)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_basic_insert_and_query(db_session):
    """
    Verify basic CRUD capabilities: inserting and querying records.
    """
    test_case = CaseType(
        name_ar="نزاع حدود أراضي",
        description="Test case description"
    )
    db_session.add(test_case)
    db_session.commit()

    retrieved = db_session.query(CaseType).filter_by(name_ar="نزاع حدود أراضي").first()
    assert retrieved is not None
    assert retrieved.name_ar == "نزاع حدود أراضي"
    assert retrieved.description == "Test case description"


def test_custom_source_relationship(db_session):
    """
    Verify the relationships and custom_sources association between Custom and Source.
    """
    # Create test source
    source = Source(
        title="Test Ancient Customary Manuscript",
        author="Test Scholar Name",
        reliability_classification="HIGH",
        verification_status="VERIFIED"
    )
    db_session.add(source)
    db_session.flush() # populate ID

    # Create test scope
    scope = GeographicalScope(name="Test Region")
    db_session.add(scope)
    db_session.flush()

    # Create test custom
    custom = Custom(
        description="Test custom rule description",
        conditions_of_application="Test conditions",
        agreement_level="Consensus",
        evidence_level="VERIFIED",
        geo_scope_id=scope.id,
        documentation_confidence=0.9
    )
    db_session.add(custom)
    db_session.flush()

    # Link custom and source via custom_sources association
    association = CustomSource(
        custom_id=custom.id,
        source_id=source.id,
        relationship_type="PRIMARY",
        page_section="Chapter 3, Page 15",
        reference_locator="LOC-4523"
    )
    db_session.add(association)
    db_session.commit()

    # Verify relationships from both directions
    retrieved_custom = db_session.query(Custom).filter_by(id=custom.id).first()
    assert retrieved_custom is not None
    assert len(retrieved_custom.source_associations) == 1
    assert retrieved_custom.source_associations[0].relationship_type == "PRIMARY"
    assert retrieved_custom.source_associations[0].source.title == "Test Ancient Customary Manuscript"

    retrieved_source = db_session.query(Source).filter_by(id=source.id).first()
    assert retrieved_source is not None
    assert len(retrieved_source.custom_associations) == 1
    assert retrieved_source.custom_associations[0].relationship_type == "PRIMARY"
    assert retrieved_source.custom_associations[0].custom.description == "Test custom rule description"


def test_invalid_constrained_values_rejected(db_session):
    """
    Verify that invalid enum/constrained values are rejected by SQLAlchemy validators.
    """
    # 1. Test Source reliability_classification validator
    with pytest.raises(ValueError) as exc_info:
        Source(
            title="Title",
            author="Author",
            reliability_classification="INVALID_RELIABILITY"
        )
    assert "reliability_classification" in str(exc_info.value)

    # 2. Test Source verification_status validator
    with pytest.raises(ValueError) as exc_info:
        Source(
            title="Title",
            author="Author",
            verification_status="INVALID_STATUS"
        )
    assert "verification_status" in str(exc_info.value)

    # 3. Test Custom evidence_level validator
    with pytest.raises(ValueError) as exc_info:
        Custom(
            description="Desc",
            conditions_of_application="Conds",
            agreement_level="Consensus",
            evidence_level="INVALID_EVIDENCE"
        )
    assert "evidence_level" in str(exc_info.value)

    # 4. Test Custom documentation_confidence validator
    with pytest.raises(ValueError) as exc_info:
        Custom(
            description="Desc",
            conditions_of_application="Conds",
            agreement_level="Consensus",
            evidence_level="VERIFIED",
            documentation_confidence=1.5 # Out of bounds
        )
    assert "documentation_confidence" in str(exc_info.value)

    # 5. Test CustomSource relationship_type validator
    with pytest.raises(ValueError) as exc_info:
        CustomSource(
            custom_id=1,
            source_id=1,
            relationship_type="INVALID_RELATIONSHIP"
        )
    assert "relationship_type" in str(exc_info.value)

    # 6. Test Consultation severity validator
    with pytest.raises(ValueError) as exc_info:
        Consultation(
            kb_version_used="KB-1.0.0",
            severity="INVALID_SEVERITY"
        )
    assert "severity" in str(exc_info.value)

    # 7. Test Consultation danger_level validator
    with pytest.raises(ValueError) as exc_info:
        Consultation(
            kb_version_used="KB-1.0.0",
            danger_level="INVALID_DANGER"
        )
    assert "danger_level" in str(exc_info.value)

    # 8. Test Consultation urgency validator
    with pytest.raises(ValueError) as exc_info:
        Consultation(
            kb_version_used="KB-1.0.0",
            urgency="INVALID_URGENCY"
        )
    assert "urgency" in str(exc_info.value)
