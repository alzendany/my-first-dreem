from typing import Optional, List, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.services import kb_manager_service, source_service
from app.db.models import Custom, Source, Rule, GeographicalScope, Community

router = APIRouter()

@router.get("/customs", response_model=List[Dict[str, Any]])
def list_custom_knowledge_entries(
    evidence_level: Optional[str] = Query(None, description="Filter by evidence level (e.g. VERIFIED, SUPPORTED, DEMO)"),
    geographic_scope: Optional[str] = Query(None, description="Filter by geographic scope name"),
    db: Session = Depends(get_db)
):
    """
    List custom knowledge entries with detailed provenance and review metadata.
    """
    query = db.query(Custom)
    if evidence_level:
        query = query.filter(Custom.evidence_level == evidence_level)
    if geographic_scope:
        query = query.join(Custom.geo_scope).filter(GeographicalScope.name.ilike(f"%{geographic_scope}%"))

    customs = query.all()
    results = []
    for c in customs:
        provenance = source_service.get_source_provenance(db, c.id)
        prov_list = []
        for p in provenance:
            prov_list.append({
                "source_id": p.source_id,
                "relationship_type": p.relationship_type,
                "page_section": p.page_section,
                "reference_locator": p.reference_locator,
                "source_title": p.source.title if p.source else None
            })

        conflicts = [x.strip() for x in c.conflicting_sources.split(",") if x.strip()] if c.conflicting_sources else []

        results.append({
            "id": c.id,
            "reference_name": c.reference_name,
            "geographic_scope": c.geo_scope.name if c.geo_scope else None,
            "community_scope": None,
            "description": c.description,
            "conditions_of_application": c.conditions_of_application,
            "agreement_level": c.agreement_level,
            "documentation_notes": c.documentation_notes,
            "evidence_level": c.evidence_level,
            "historical_period": c.historical_period,
            "documentation_confidence": c.documentation_confidence,
            "reviewer": c.reviewer,
            "review_date": c.review_date.isoformat() if c.review_date else None,
            "conflicting_sources": conflicts,
            "legal_classification": c.legal_classification,
            "religious_classification": c.religious_classification,
            "notes": c.notes,
            "provenance": prov_list
        })
    return results

@router.get("/customs/{custom_id}", response_model=Dict[str, Any])
def get_custom_knowledge_entry(custom_id: int, db: Session = Depends(get_db)):
    """
    Retrieve full detailed knowledge entry including provenance, exceptions, and review metadata.
    """
    c = db.query(Custom).filter(Custom.id == custom_id).first()
    if not c:
        raise HTTPException(status_code=404, detail=f"Custom entry with id {custom_id} not found")

    provenance = source_service.get_source_provenance(db, c.id)
    prov_list = []
    for p in provenance:
        prov_list.append({
            "source_id": p.source_id,
            "relationship_type": p.relationship_type,
            "page_section": p.page_section,
            "reference_locator": p.reference_locator,
            "source_title": p.source.title if p.source else None,
            "source_author": p.source.author if p.source else None
        })

    exceptions_list = []
    for ex in c.exceptions:
        exceptions_list.append({
            "id": ex.id,
            "exception_desc": ex.exception_desc,
            "logic_override": ex.logic_override
        })

    conflicts = [x.strip() for x in c.conflicting_sources.split(",") if x.strip()] if c.conflicting_sources else []

    return {
        "id": c.id,
        "reference_name": c.reference_name,
        "geographic_scope": c.geo_scope.name if c.geo_scope else None,
        "community_scope": None,
        "description": c.description,
        "conditions_of_application": c.conditions_of_application,
        "exceptions": exceptions_list,
        "agreement_level": c.agreement_level,
        "documentation_notes": c.documentation_notes,
        "evidence_level": c.evidence_level,
        "verification_status": c.reviewer and "VERIFIED" or "UNVERIFIED",
        "historical_period": c.historical_period,
        "documentation_confidence": c.documentation_confidence,
        "reviewer": c.reviewer,
        "review_date": c.review_date.isoformat() if c.review_date else None,
        "conflicting_sources": conflicts,
        "legal_classification": c.legal_classification,
        "religious_classification": c.religious_classification,
        "notes": c.notes,
        "provenance": prov_list
    }

@router.get("/sources", response_model=List[Dict[str, Any]])
def list_sources(
    reliability_classification: Optional[str] = Query(None),
    verification_status: Optional[str] = Query(None),
    db: Session = Depends(get_db)
):
    """
    Browse and list knowledge sources.
    """
    sources = source_service.list_sources(
        db=db,
        reliability_classification=reliability_classification,
        verification_status=verification_status
    )
    results = []
    for s in sources:
        results.append({
            "id": s.id,
            "title": s.title,
            "author": s.author,
            "institution": s.institution,
            "year": s.year,
            "publisher": s.publisher,
            "publication_type": s.publication_type,
            "location": s.location,
            "language": s.language,
            "url": s.url,
            "physical_reference": s.physical_reference,
            "reliability_classification": s.reliability_classification,
            "verification_status": s.verification_status,
            "notes": s.notes
        })
    return results

@router.get("/rules", response_model=List[Dict[str, Any]])
def list_rules(
    is_active: Optional[bool] = Query(None),
    db: Session = Depends(get_db)
):
    """
    Browse inference rules.
    """
    query = db.query(Rule)
    if is_active is not None:
        query = query.filter(Rule.is_active == is_active)

    rules = query.all()
    results = []
    for r in rules:
        results.append({
            "id": r.id,
            "custom_id": r.custom_id,
            "logic_json": r.logic_json,
            "is_active": r.is_active
        })
    return results

@router.get("/versions", response_model=List[Dict[str, Any]])
def list_versions(db: Session = Depends(get_db)):
    """
    List version history.
    """
    versions = kb_manager_service.list_versions(db)
    results = []
    for v in versions:
        results.append({
            "id": v.id,
            "semver": v.semver,
            "released_at": v.released_at.isoformat() if v.released_at else None,
            "metadata": v.metadata_json
        })
    return results

@router.post("/preview-import", response_model=Dict[str, Any])
def preview_import_package(package_data: Dict[str, Any]):
    """
    Inspects a Knowledge Package JSON payload and returns summary counts, evidence levels,
    verification statuses, geographic scopes, warnings, and blocking errors.
    """
    return kb_manager_service.preview_kb_package(package_data)

@router.post("/import", response_model=Dict[str, Any])
def import_package(package_data: Dict[str, Any], approved: bool = Query(False, description="Must be True for human approval"), db: Session = Depends(get_db)):
    """
    Safely import and validate a Knowledge Package JSON.
    Requires explicit human approval (`approved=True`).
    Rolls back automatically if validation fails.
    """
    if not approved:
        raise HTTPException(
            status_code=400,
            detail="Human approval required before importing a knowledge package. Pass approved=True."
        )

    try:
        res = kb_manager_service.import_kb_package(db, package_data)
        db.commit()
        return res
    except ValueError as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Import error: {str(e)}")

@router.get("/export", response_model=Dict[str, Any])
def export_package(semver: str = Query(..., description="Semantic version to export"), db: Session = Depends(get_db)):
    """
    Export an active knowledge base package JSON.
    """
    try:
        package = kb_manager_service.export_kb_package(db, semver)
        return package
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))

@router.post("/validate", response_model=Dict[str, Any])
def validate_package(package_data: Dict[str, Any]):
    """
    Validate JSON package payload without persisting changes.
    """
    preview = kb_manager_service.preview_kb_package(package_data)
    return {
        "valid": preview["valid"],
        "status": "PASS" if preview["valid"] else "ERROR",
        "errors": preview["errors"],
        "warnings": preview["warnings"]
    }
