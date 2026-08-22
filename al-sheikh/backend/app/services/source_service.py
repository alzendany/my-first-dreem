import json
from datetime import datetime
from typing import List, Optional, Dict, Any
from sqlalchemy.orm import Session
from app.db.models import Source, Custom, CustomSource, AuditLog

def log_audit(db: Session, action: str, detail_payload: Dict[str, Any]) -> AuditLog:
    """Helper function to write to audit logs."""
    log_entry = AuditLog(
        timestamp=datetime.utcnow(),
        action=action,
        detail_payload=json.dumps(detail_payload, default=str)
    )
    db.add(log_entry)
    db.flush()  # Populates log ID and keeps it inside the session/transaction
    return log_entry

def create_source(db: Session, source_data: Dict[str, Any]) -> Source:
    # Set default values if not provided
    data = dict(source_data)
    if "language" not in data:
        data["language"] = "Arabic"
    if "reliability_classification" not in data:
        data["reliability_classification"] = "UNVERIFIED"
    if "verification_status" not in data:
        data["verification_status"] = "UNVERIFIED"

    # Instantiate Source
    source = Source(**data)
    db.add(source)
    db.flush()

    # Audit trail
    log_audit(db, "source_created", {
        "source_id": source.id,
        "title": source.title,
        "author": source.author,
        "reliability_classification": source.reliability_classification,
        "verification_status": source.verification_status
    })

    return source

def get_source(db: Session, source_id: int) -> Optional[Source]:
    return db.query(Source).filter(Source.id == source_id).first()

def list_sources(
    db: Session,
    skip: int = 0,
    limit: int = 100,
    title: Optional[str] = None,
    author: Optional[str] = None,
    reliability_classification: Optional[str] = None,
    verification_status: Optional[str] = None
) -> List[Source]:
    query = db.query(Source)
    if title:
        query = query.filter(Source.title.ilike(f"%{title}%"))
    if author:
        query = query.filter(Source.author.ilike(f"%{author}%"))
    if reliability_classification:
        query = query.filter(Source.reliability_classification == reliability_classification)
    if verification_status:
        query = query.filter(Source.verification_status == verification_status)
    return query.offset(skip).limit(limit).all()

def update_source_review(
    db: Session,
    source_id: int,
    reviewer: str,
    review_date: datetime,
    reliability_classification: str,
    notes: Optional[str] = None,
    verification_status: Optional[str] = None
) -> Source:
    source = get_source(db, source_id)
    if not source:
        raise ValueError(f"Source with id {source_id} not found")

    old_status = source.verification_status
    old_reliability = source.reliability_classification

    # Enforce allowed reliability values
    allowed_reliabilities = {'HIGH', 'MEDIUM', 'LOW', 'UNVERIFIED'}
    if reliability_classification not in allowed_reliabilities:
        raise ValueError(f"Invalid reliability_classification: {reliability_classification}. Must be one of {allowed_reliabilities}")

    source.reliability_classification = reliability_classification

    # Handle optional status change (for UNVERIFIED -> UNDER_REVIEW transition)
    if verification_status:
        # Check transition rules
        # UNVERIFIED -> UNDER_REVIEW
        # If verification_status is VERIFIED, must use verify_source() instead to enforce proper human review
        if verification_status == "VERIFIED" and old_status != "VERIFIED":
            raise ValueError("Direct transition to VERIFIED is not allowed using update_source_review. Use verify_source instead.")

        allowed_statuses = {'VERIFIED', 'UNDER_REVIEW', 'UNVERIFIED'}
        if verification_status not in allowed_statuses:
            raise ValueError(f"Invalid verification_status: {verification_status}. Must be one of {allowed_statuses}")

        # Transition rule: cannot transition directly from UNVERIFIED to VERIFIED
        if old_status == "UNVERIFIED" and verification_status == "VERIFIED":
            raise ValueError("Source must transition to UNDER_REVIEW before becoming VERIFIED")

        source.verification_status = verification_status

    # Preserve reviewer & metadata in notes since they aren't table columns on Source
    metadata = {
        "reviewer": reviewer,
        "review_date": review_date.isoformat(),
        "previous_status": old_status,
        "previous_reliability": old_reliability,
        "review_notes": notes
    }

    meta_str = f"\n[Review Metadata: {json.dumps(metadata, default=str)}]"
    if source.notes:
        source.notes += meta_str
    else:
        source.notes = meta_str.strip()

    db.flush()

    # Audit trail
    log_audit(db, "source_updated", {
        "source_id": source.id,
        "old_status": old_status,
        "new_status": source.verification_status,
        "old_reliability": old_reliability,
        "new_reliability": source.reliability_classification,
        "reviewer": reviewer,
        "review_date": review_date
    })

    return source

def verify_source(
    db: Session,
    source_id: int,
    reviewer: str,
    review_date: datetime,
    notes: Optional[str] = None
) -> Source:
    source = get_source(db, source_id)
    if not source:
        raise ValueError(f"Source with id {source_id} not found")

    old_status = source.verification_status

    # Transition rules
    # Source verification must go: UNVERIFIED -> UNDER_REVIEW -> VERIFIED
    # So if old_status is UNVERIFIED, transition directly to VERIFIED is rejected!
    if old_status == "UNVERIFIED":
        raise ValueError("Cannot transition directly from UNVERIFIED to VERIFIED. Must first go through UNDER_REVIEW.")
    elif old_status == "VERIFIED":
        # Already verified, return source as is
        return source

    # Transition: UNDER_REVIEW -> VERIFIED
    source.verification_status = "VERIFIED"

    # Preserve reviewer metadata in notes
    metadata = {
        "reviewer": reviewer,
        "review_date": review_date.isoformat(),
        "action": "verify_source",
        "notes": notes
    }
    meta_str = f"\n[Verification Metadata: {json.dumps(metadata, default=str)}]"
    if source.notes:
        source.notes += meta_str
    else:
        source.notes = meta_str.strip()

    db.flush()

    # Audit trail
    log_audit(db, "verification_approved", {
        "source_id": source.id,
        "status": "VERIFIED",
        "reviewer": reviewer,
        "review_date": review_date
    })

    return source

def link_source_to_custom(
    db: Session,
    custom_id: int,
    source_id: int,
    relationship_type: str,
    page_section: Optional[str] = None,
    reference_locator: Optional[str] = None,
    notes: Optional[str] = None
) -> CustomSource:
    # Check that both custom and source exist
    custom = db.query(Custom).filter(Custom.id == custom_id).first()
    if not custom:
        raise ValueError(f"Custom with id {custom_id} not found")
    source = db.query(Source).filter(Source.id == source_id).first()
    if not source:
        raise ValueError(f"Source with id {source_id} not found")

    # Create relationship record
    association = CustomSource(
        custom_id=custom_id,
        source_id=source_id,
        relationship_type=relationship_type,
        page_section=page_section,
        reference_locator=reference_locator,
        notes=notes
    )
    db.add(association)
    db.flush()

    # Audit trail
    log_audit(db, "source_linked_to_custom", {
        "custom_id": custom_id,
        "source_id": source_id,
        "relationship_type": relationship_type
    })

    return association

def get_source_provenance(db: Session, custom_id: int) -> List[CustomSource]:
    return db.query(CustomSource).filter(CustomSource.custom_id == custom_id).all()

def update_custom_review(
    db: Session,
    custom_id: int,
    reviewer: str,
    review_date: datetime,
    evidence_level: str,
    notes: Optional[str] = None,
    conflicting_sources: Optional[List[str]] = None
) -> Custom:
    custom = db.query(Custom).filter(Custom.id == custom_id).first()
    if not custom:
        raise ValueError(f"Custom with id {custom_id} not found")

    old_evidence_level = custom.evidence_level

    # Strict transitions for Custom evidence level:
    # UNVERIFIED -> UNDER_REVIEW -> SUPPORTED -> VERIFIED
    allowed_transitions = {
        "UNVERIFIED": {"UNDER_REVIEW", "UNVERIFIED"},
        "UNDER_REVIEW": {"SUPPORTED", "UNVERIFIED", "UNDER_REVIEW"},
        "SUPPORTED": {"VERIFIED", "UNDER_REVIEW", "SUPPORTED"},
        "VERIFIED": {"SUPPORTED", "VERIFIED"}
    }

    # If starting evidence level or target evidence level are in the main workflow
    if old_evidence_level in allowed_transitions:
        if evidence_level not in allowed_transitions[old_evidence_level]:
            raise ValueError(
                f"Invalid transition from {old_evidence_level} to {evidence_level}. "
                f"Must follow UNVERIFIED -> UNDER_REVIEW -> SUPPORTED -> VERIFIED."
            )

    # If the target is VERIFIED, we must check Rule 1: VERIFIED knowledge requires traceable provenance.
    if evidence_level == "VERIFIED":
        provenance = get_source_provenance(db, custom_id)
        if not provenance:
            raise ValueError("VERIFIED knowledge requires traceable provenance (at least one linked source).")

    # Update fields
    custom.evidence_level = evidence_level
    custom.reviewer = reviewer
    custom.review_date = review_date
    if notes:
        custom.notes = notes
    if conflicting_sources is not None:
        custom.conflicting_sources = ",".join(conflicting_sources)

    db.flush()

    # Audit trail
    log_audit(db, "verification_status_changed", {
        "custom_id": custom.id,
        "old_evidence_level": old_evidence_level,
        "new_evidence_level": custom.evidence_level,
        "reviewer": reviewer,
        "review_date": review_date
    })

    return custom

def verify_custom(
    db: Session,
    custom_id: int,
    reviewer: str,
    review_date: datetime,
    notes: Optional[str] = None
) -> Custom:
    custom = db.query(Custom).filter(Custom.id == custom_id).first()
    if not custom:
        raise ValueError(f"Custom with id {custom_id} not found")

    if custom.evidence_level != "SUPPORTED":
        raise ValueError(
            f"Cannot verify custom. Current state must be SUPPORTED. Got: {custom.evidence_level}"
        )

    return update_custom_review(
        db=db,
        custom_id=custom_id,
        reviewer=reviewer,
        review_date=review_date,
        evidence_level="VERIFIED",
        notes=notes
    )

def validate_evidence_recommendation(custom: Custom, is_production: bool = True) -> Dict[str, Any]:
    """
    Evaluates evidence eligibility rules.
    Returns a dict with 'eligible' (bool) and 'reason' (str).
    """
    evidence_level = custom.evidence_level

    if evidence_level == "UNVERIFIED":
        return {
            "eligible": False,
            "reason": "UNVERIFIED knowledge cannot produce authoritative recommendations."
        }
    if evidence_level == "UNDER_REVIEW":
        return {
            "eligible": False,
            "reason": "UNDER_REVIEW knowledge cannot produce production recommendations."
        }
    if evidence_level == "DEMO":
        if is_production:
            return {
                "eligible": False,
                "reason": "DEMO knowledge cannot produce production recommendations."
            }
        else:
            return {
                "eligible": True,
                "reason": "DEMO knowledge is eligible only in non-production environments."
            }
    if evidence_level == "ARCHIVED":
        return {
            "eligible": False,
            "reason": "ARCHIVED knowledge cannot produce recommendations."
        }
    if evidence_level == "DISPUTED":
        return {
            "eligible": True,
            "is_disputed": True,
            "reason": "DISPUTED knowledge can produce recommendations, but must remain explicitly disputed."
        }
    if evidence_level == "LOCAL_PRACTICE":
        # Check geographic or community scope
        if not custom.geo_scope_id and not custom.geo_scope:
            return {
                "eligible": False,
                "reason": "LOCAL_PRACTICE must have a geographic/community scope."
            }
        return {
            "eligible": True,
            "reason": "LOCAL_PRACTICE is eligible and restricted to local scope."
        }

    return {
        "eligible": True,
        "reason": f"Evidence level '{evidence_level}' is eligible."
    }
