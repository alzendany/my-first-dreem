import json
import re
from datetime import datetime
from typing import List, Optional, Dict, Any, Tuple
from sqlalchemy.orm import Session
from app.db.models import (
    KnowledgeVersion, AuditLog, Source, Custom, CustomSource, Rule,
    ExceptionModel, Community, GeographicalScope, Consultation
)
from app.services.source_service import log_audit
from app.schemas.kb import CustomKnowledgeSchema, RuleSchema
from pydantic import ValidationError

# Regex for strict MAJOR.MINOR.PATCH
SEMVER_REGEX = re.compile(r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)$")

def validate_version_format(semver: str) -> bool:
    """
    Validates semantic version string matching MAJOR.MINOR.PATCH format precisely.
    """
    return bool(SEMVER_REGEX.match(semver))

def create_version(db: Session, semver: str, metadata: Optional[Dict[str, Any]] = None) -> KnowledgeVersion:
    """
    Creates a new Knowledge Version in the database.
    """
    if not validate_version_format(semver):
        raise ValueError(f"Invalid semver format: {semver}. Must follow MAJOR.MINOR.PATCH pattern.")

    existing = db.query(KnowledgeVersion).filter(KnowledgeVersion.semver == semver).first()
    if existing:
        raise ValueError(f"Knowledge Version {semver} already exists.")

    meta = dict(metadata) if metadata else {}
    if "status" not in meta:
        meta["status"] = "draft"

    kv = KnowledgeVersion(
        semver=semver,
        released_at=datetime.utcnow(),
        metadata_json=json.dumps(meta)
    )
    db.add(kv)
    db.flush()

    log_audit(db, "version created", {
        "semver": semver,
        "metadata": meta
    })

    return kv

def list_versions(db: Session) -> List[KnowledgeVersion]:
    """
    Lists all recorded knowledge base versions.
    """
    return db.query(KnowledgeVersion).order_by(KnowledgeVersion.released_at.desc()).all()

def get_version(db: Session, semver: str) -> Optional[KnowledgeVersion]:
    """
    Retrieves a single KnowledgeVersion by its semver.
    """
    return db.query(KnowledgeVersion).filter(KnowledgeVersion.semver == semver).first()

def activate_version(db: Session, semver: str) -> KnowledgeVersion:
    """
    Activates a specific version for consultations.
    Ensures that any other active versions are set to inactive.
    """
    target = get_version(db, semver)
    if not target:
        raise ValueError(f"Knowledge Version {semver} not found.")

    # Mark all other active versions as inactive
    all_versions = db.query(KnowledgeVersion).all()
    for kv in all_versions:
        meta = json.loads(kv.metadata_json) if kv.metadata_json else {}
        if kv.semver == semver:
            meta["status"] = "active"
            kv.metadata_json = json.dumps(meta)
        else:
            if meta.get("status") == "active":
                meta["status"] = "inactive"
                kv.metadata_json = json.dumps(meta)

    db.flush()

    log_audit(db, "version activated", {
        "semver": semver
    })

    return target

def archive_version(db: Session, semver: str) -> KnowledgeVersion:
    """
    Archives a specific version.
    """
    target = get_version(db, semver)
    if not target:
        raise ValueError(f"Knowledge Version {semver} not found.")

    meta = json.loads(target.metadata_json) if target.metadata_json else {}
    meta["status"] = "archived"
    target.metadata_json = json.dumps(meta)

    db.flush()

    log_audit(db, "version archived", {
        "semver": semver
    })

    return target

def get_active_version(db: Session) -> Optional[KnowledgeVersion]:
    """
    Helper to get the currently active version.
    """
    all_versions = db.query(KnowledgeVersion).all()
    for kv in all_versions:
        meta = json.loads(kv.metadata_json) if kv.metadata_json else {}
        if meta.get("status") == "active":
            return kv
    return None

def preview_kb_package(package_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Analyzes a Knowledge Base JSON package payload and generates a summary preview
    containing record counts, evidence levels, verification statuses, geographic scopes,
    conflicts, warnings, and blocking errors.
    """
    errors = []
    warnings = []

    if not isinstance(package_data, dict):
        return {
            "valid": False,
            "errors": ["Package payload must be a JSON object."],
            "warnings": [],
            "summary": {}
        }

    sources = package_data.get("sources", [])
    customs = package_data.get("customs", [])
    rules = package_data.get("rules", [])
    exceptions = package_data.get("exceptions", [])
    scopes = package_data.get("geographical_scopes", [])

    manifest = package_data.get("manifest", {})
    semver = manifest.get("semver") if isinstance(manifest, dict) else None

    if not semver or not validate_version_format(semver):
        errors.append(f"Invalid or missing semver in package manifest: {semver}")

    # Counts
    num_sources = len(sources) if isinstance(sources, list) else 0
    num_customs = len(customs) if isinstance(customs, list) else 0
    num_rules = len(rules) if isinstance(rules, list) else 0
    num_exceptions = len(exceptions) if isinstance(exceptions, list) else 0
    num_scopes = len(scopes) if isinstance(scopes, list) else 0

    evidence_levels: Dict[str, int] = {}
    verification_statuses: Dict[str, int] = {}
    geographic_scopes: Dict[str, int] = {}
    conflicts_count = 0

    if isinstance(customs, list):
        for c in customs:
            if isinstance(c, dict):
                ev = c.get("evidence_level", "UNKNOWN")
                evidence_levels[ev] = evidence_levels.get(ev, 0) + 1

                ver = c.get("verification_status", "UNKNOWN")
                verification_statuses[ver] = verification_statuses.get(ver, 0) + 1

                g_id = c.get("geo_scope_id")
                geo_label = str(g_id) if g_id is not None else "Global/Unspecified"
                geographic_scopes[geo_label] = geographic_scopes.get(geo_label, 0) + 1

                conf = c.get("conflicting_sources")
                if conf:
                    conflicts_count += 1

                # Validate Pydantic schema
                try:
                    CustomKnowledgeSchema(**c)
                except Exception as e:
                    errors.append(f"Custom record '{c.get('reference_name', 'UNKNOWN')}' error: {str(e)}")

    if isinstance(rules, list):
        for r in rules:
            if isinstance(r, dict):
                rule_str = json.dumps(r)
                for term in ["eval(", "exec(", "lambda ", "__import__"]:
                    if term in rule_str:
                        errors.append(f"Security error in rule '{r.get('id')}': Code pattern '{term}' detected.")

    is_valid = len(errors) == 0

    return {
        "valid": is_valid,
        "semver": semver,
        "summary": {
            "num_sources": num_sources,
            "num_customs": num_customs,
            "num_rules": num_rules,
            "num_exceptions": num_exceptions,
            "num_scopes": num_scopes,
            "num_conflicts": conflicts_count,
            "evidence_levels": evidence_levels,
            "verification_statuses": verification_statuses,
            "geographic_scopes": geographic_scopes
        },
        "errors": errors,
        "warnings": warnings
    }

def import_kb_package(db: Session, package_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Reads a local JSON package, validates structure/schemas, enforces safety constraints,
    runs checks for duplicate IDs and missing sources, and executes within an atomic transaction.
    If validation fails, rolls back the database completely.
    """
    log_audit(db, "import started", {})

    # Validate structure keys are present
    required_sections = [
        "manifest", "sources", "geographical_scopes", "communities",
        "customs", "rules", "exceptions", "provenance_relationships"
    ]
    missing_sections = [s for s in required_sections if s not in package_data]
    if missing_sections:
        log_audit(db, "import rejected", {"reason": f"Missing required sections: {missing_sections}"})
        raise ValueError(f"Malformed package: missing required sections: {missing_sections}")

    manifest = package_data["manifest"]
    semver = manifest.get("semver")
    if not semver:
        log_audit(db, "import rejected", {"reason": "Manifest missing semver."})
        raise ValueError("Package manifest does not declare a semver version.")

    if not validate_version_format(semver):
        log_audit(db, "import rejected", {"reason": f"Invalid semver: {semver}"})
        raise ValueError(f"Invalid semver version: {semver}")

    # Check duplicate IDs inside package itself
    sections_with_ids = [
        "sources", "geographical_scopes", "communities", "customs",
        "rules", "exceptions", "provenance_relationships"
    ]
    for section in sections_with_ids:
        ids = [item.get("id") for item in package_data.get(section, []) if item.get("id") is not None]
        if len(ids) != len(set(ids)):
            log_audit(db, "import rejected", {"reason": f"Duplicate IDs in section: {section}"})
            raise ValueError(f"Duplicate identifiers detected inside package section: {section}")

    # Validate each rule against RuleSchema and detect dangerous code execution patterns
    for rule in package_data.get("rules", []):
        rule_str = json.dumps(rule)
        for term in ["eval(", "exec(", "lambda ", "__import__"]:
            if term in rule_str:
                log_audit(db, "import rejected", {"reason": f"Security violation in rule {rule.get('id')}"})
                raise ValueError(f"Security violation: dangerous code pattern '{term}' detected in rule.")

        # Map logic_json if it is a string to a dict for schema validation
        try:
            logic_dict = json.loads(rule["logic_json"]) if isinstance(rule["logic_json"], str) else rule["logic_json"]
            rule_schema_data = {
                "rule_id": rule["id"],
                "custom_id": rule["custom_id"],
                "preconditions": logic_dict.get("preconditions"),
                "conclusions": logic_dict.get("conclusions"),
                "explanation": rule.get("explanation", "Imported rule"),
                "scope": rule.get("scope", "Geographical"),
                "status": "active" if rule.get("is_active", True) else "inactive"
            }
            RuleSchema(**rule_schema_data)
        except Exception as e:
            log_audit(db, "import rejected", {"reason": f"Rule validation failed: {str(e)}"})
            raise ValueError(f"Rule validation failed for ID {rule.get('id')}: {str(e)}")

    # Validate each custom using CustomKnowledgeSchema
    for c in package_data.get("customs", []):
        # Resolve geographic scope name
        geo_name = None
        if c.get("geo_scope_id") is not None:
            scope_obj = next((g for g in package_data["geographical_scopes"] if g["id"] == c["geo_scope_id"]), None)
            if scope_obj:
                geo_name = scope_obj["name"]

        # Resolve exceptions
        exceptions_list = []
        for ex in package_data.get("exceptions", []):
            if ex["custom_id"] == c["id"]:
                exceptions_list.append({
                    "exception_desc": ex["exception_desc"],
                    "logic_override": ex["logic_override"]
                })

        # Resolve source references
        src_refs = []
        for rel in package_data.get("provenance_relationships", []):
            if rel["custom_id"] == c["id"]:
                src_obj = next((s for s in package_data["sources"] if s["id"] == rel["source_id"]), None)
                if src_obj:
                    src_refs.append({
                        "source": src_obj["title"],
                        "page_section": rel.get("page_section"),
                        "reference_locator": rel.get("reference_locator")
                    })

        # Construct payload for validation
        custom_dict = {
            "reference_name": c.get("reference_name", f"CUSTOM_{c.get('id', 'UNKNOWN')}"),
            "geographic_scope": geo_name,
            "community_scope": c.get("community_scope"),
            "description": c.get("description", ""),
            "conditions_of_application": c.get("conditions_of_application", ""),
            "exceptions": exceptions_list,
            "agreement_level": c.get("agreement_level", ""),
            "documentation_notes": c.get("documentation_notes"),
            "source_references": src_refs,
            "page_section": c.get("page_section"),
            "reference_locator": c.get("reference_locator"),
            "evidence_level": c.get("evidence_level", "UNVERIFIED"),
            "verification_status": c.get("verification_status", "UNVERIFIED"),
            "historical_period": c.get("historical_period"),
            "documentation_confidence": c.get("documentation_confidence", 1.0),
            "reviewer": c.get("reviewer"),
            "review_date": str(c.get("review_date")) if c.get("review_date") else None,
            "conflicting_sources": [x.strip() for x in c.get("conflicting_sources", "").split(",") if x.strip()] if c.get("conflicting_sources") else [],
            "legal_classification": c.get("legal_classification"),
            "religious_classification": c.get("religious_classification"),
            "notes": c.get("notes")
        }

        try:
            CustomKnowledgeSchema(**custom_dict)
        except Exception as e:
            log_audit(db, "import rejected", {"reason": f"Custom validation failed: {str(e)}"})
            raise ValueError(f"Custom validation failed for ID {c.get('id')}: {str(e)}")

    # Enforce NO fabricated Yemeni knowledge rule across imported sources and customs
    for src in package_data.get("sources", []):
        for phrase in ["yemeni", "sanaa", "hadhramaut", "aden", "taiz", "marib", "tribal custom", "yemen"]:
            if phrase in src.get("title", "").lower() or phrase in src.get("author", "").lower():
                # If it's a production source (i.e. not synthetic/demo), reject!
                if src.get("reliability_classification") != "DEMO" and src.get("verification_status") != "DEMO":
                    log_audit(db, "import rejected", {"reason": "Fabricated Yemeni knowledge detection."})
                    raise ValueError("Prohibited Yemeni customary/historical references detected in production records.")

    # Begin sub-transaction for safety and absolute rollback
    sp = db.begin_nested()
    try:
        # Create Knowledge Version (checks if exists)
        create_version(db, semver, metadata=package_data.get("metadata"))

        # Check existing IDs in DB to prevent silent overwrite
        for g in package_data.get("geographical_scopes", []):
            if db.query(GeographicalScope).filter(GeographicalScope.id == g["id"]).first():
                raise ValueError(f"GeographicalScope ID {g['id']} already exists in DB. Overwrite refused.")
            db_scope = GeographicalScope(id=g["id"], name=g["name"], parent_id=g.get("parent_id"))
            db.add(db_scope)
        db.flush()

        for comm in package_data.get("communities", []):
            if db.query(Community).filter(Community.id == comm["id"]).first():
                raise ValueError(f"Community ID {comm['id']} already exists in DB. Overwrite refused.")
            db_comm = Community(id=comm["id"], name=comm["name"], scope_id=comm.get("scope_id"))
            db.add(db_comm)
        db.flush()

        for src in package_data.get("sources", []):
            if db.query(Source).filter(Source.id == src["id"]).first():
                raise ValueError(f"Source ID {src['id']} already exists in DB. Overwrite refused.")
            db_src = Source(
                id=src["id"],
                title=src["title"],
                author=src["author"],
                institution=src.get("institution"),
                year=src.get("year"),
                publisher=src.get("publisher"),
                publication_type=src.get("publication_type"),
                location=src.get("location"),
                language=src.get("language", "Arabic"),
                url=src.get("url"),
                physical_reference=src.get("physical_reference"),
                reliability_classification=src.get("reliability_classification", "UNVERIFIED"),
                verification_status=src.get("verification_status", "UNVERIFIED"),
                notes=src.get("notes")
            )
            db.add(db_src)
        db.flush()

        for c in package_data.get("customs", []):
            if db.query(Custom).filter(Custom.id == c["id"]).first():
                raise ValueError(f"Custom ID {c['id']} already exists in DB. Overwrite refused.")

            rev_date = None
            if c.get("review_date"):
                try:
                    rev_date = datetime.fromisoformat(c["review_date"])
                except Exception:
                    pass

            db_cust = Custom(
                id=c["id"],
                source_id=c.get("source_id"),
                geo_scope_id=c.get("geo_scope_id"),
                reference_name=c.get("reference_name"),
                description=c["description"],
                conditions_of_application=c["conditions_of_application"],
                agreement_level=c["agreement_level"],
                documentation_notes=c.get("documentation_notes"),
                evidence_level=c["evidence_level"],
                historical_period=c.get("historical_period"),
                documentation_confidence=c.get("documentation_confidence", 1.0),
                reviewer=c.get("reviewer"),
                review_date=rev_date,
                conflicting_sources=c.get("conflicting_sources"),
                legal_classification=c.get("legal_classification"),
                religious_classification=c.get("religious_classification"),
                notes=c.get("notes")
            )
            db.add(db_cust)
        db.flush()

        for rule in package_data.get("rules", []):
            if db.query(Rule).filter(Rule.id == rule["id"]).first():
                raise ValueError(f"Rule ID {rule['id']} already exists in DB. Overwrite refused.")
            db_rule = Rule(
                id=rule["id"],
                custom_id=rule["custom_id"],
                logic_json=rule["logic_json"] if isinstance(rule["logic_json"], str) else json.dumps(rule["logic_json"]),
                is_active=rule.get("is_active", True)
            )
            db.add(db_rule)
        db.flush()

        for ex in package_data.get("exceptions", []):
            if db.query(ExceptionModel).filter(ExceptionModel.id == ex["id"]).first():
                raise ValueError(f"Exception ID {ex['id']} already exists in DB. Overwrite refused.")
            db_ex = ExceptionModel(
                id=ex["id"],
                custom_id=ex["custom_id"],
                exception_desc=ex["exception_desc"],
                logic_override=ex["logic_override"] if isinstance(ex["logic_override"], str) else json.dumps(ex["logic_override"])
            )
            db.add(db_ex)
        db.flush()

        for rel in package_data.get("provenance_relationships", []):
            if db.query(CustomSource).filter(CustomSource.id == rel["id"]).first():
                raise ValueError(f"Provenance Relationship ID {rel['id']} already exists in DB. Overwrite refused.")
            db_rel = CustomSource(
                id=rel["id"],
                custom_id=rel["custom_id"],
                source_id=rel["source_id"],
                relationship_type=rel["relationship_type"],
                page_section=rel.get("page_section"),
                reference_locator=rel.get("reference_locator"),
                notes=rel.get("notes")
            )
            db.add(db_rel)
        db.flush()

        sp.commit()
        log_audit(db, "import completed", {"semver": semver})

    except Exception as e:
        sp.rollback()
        log_audit(db, "import rejected", {"semver": semver, "error": str(e)})
        raise e

    return {
        "status": "PASS",
        "errors": [],
        "warnings": [],
        "imported_version": semver
    }

def export_kb_package(db: Session, semver: str) -> Dict[str, Any]:
    """
    Creates a structured offline package from a selected KB version, preserving all components.
    Does not silently omit conflicting sources.
    """
    kv = get_version(db, semver)
    if not kv:
        raise ValueError(f"Knowledge Version {semver} not found.")

    sources = db.query(Source).all()
    scopes = db.query(GeographicalScope).all()
    communities = db.query(Community).all()
    customs = db.query(Custom).all()
    rules = db.query(Rule).all()
    exceptions = db.query(ExceptionModel).all()
    relationships = db.query(CustomSource).all()

    sources_list = []
    for s in sources:
        sources_list.append({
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

    scopes_list = []
    for g in scopes:
        scopes_list.append({
            "id": g.id,
            "name": g.name,
            "parent_id": g.parent_id
        })

    communities_list = []
    for c in communities:
        communities_list.append({
            "id": c.id,
            "name": c.name,
            "scope_id": c.scope_id
        })

    customs_list = []
    for c in customs:
        customs_list.append({
            "id": c.id,
            "source_id": c.source_id,
            "geo_scope_id": c.geo_scope_id,
            "reference_name": c.reference_name,
            "description": c.description,
            "conditions_of_application": c.conditions_of_application,
            "agreement_level": c.agreement_level,
            "documentation_notes": c.documentation_notes,
            "evidence_level": c.evidence_level,
            "historical_period": c.historical_period,
            "documentation_confidence": c.documentation_confidence,
            "reviewer": c.reviewer,
            "review_date": c.review_date.isoformat() if c.review_date else None,
            "conflicting_sources": c.conflicting_sources,
            "legal_classification": c.legal_classification,
            "religious_classification": c.religious_classification,
            "notes": c.notes
        })

    rules_list = []
    for r in rules:
        rules_list.append({
            "id": r.id,
            "custom_id": r.custom_id,
            "logic_json": r.logic_json,
            "is_active": r.is_active
        })

    exceptions_list = []
    for ex in exceptions:
        exceptions_list.append({
            "id": ex.id,
            "custom_id": ex.custom_id,
            "exception_desc": ex.exception_desc,
            "logic_override": ex.logic_override
        })

    provenance_list = []
    for r in relationships:
        provenance_list.append({
            "id": r.id,
            "custom_id": r.custom_id,
            "source_id": r.source_id,
            "relationship_type": r.relationship_type,
            "page_section": r.page_section,
            "reference_locator": r.reference_locator,
            "notes": r.notes
        })

    package = {
        "manifest": {
            "package_id": f"PKG-{semver}",
            "semver": semver,
            "exported_at": datetime.utcnow().isoformat(),
            "format_version": "1.0",
            "description": f"Exported from Knowledge Version {semver}"
        },
        "sources": sources_list,
        "geographical_scopes": scopes_list,
        "communities": communities_list,
        "customs": customs_list,
        "rules": rules_list,
        "exceptions": exceptions_list,
        "provenance_relationships": provenance_list,
        "metadata": json.loads(kv.metadata_json) if kv.metadata_json else {}
    }

    log_audit(db, "export completed", {
        "semver": semver
    })

    return package

def check_integrity(db: Session, semver: Optional[str] = None) -> Dict[str, Any]:
    """
    Audits the current DB integrity for orphans, missing sources, broken provenance,
    invalid rules, invalid geographic scopes, and verification states.
    Returns structured report with PASS, WARNING, or ERROR.
    """
    errors = []
    warnings = []

    # Retrieve all components
    sources = db.query(Source).all()
    scopes = db.query(GeographicalScope).all()
    communities = db.query(Community).all()
    customs = db.query(Custom).all()
    rules = db.query(Rule).all()
    exceptions = db.query(ExceptionModel).all()
    relationships = db.query(CustomSource).all()
    consultations = db.query(Consultation).all()
    versions = db.query(KnowledgeVersion).all()

    source_ids = {s.id for s in sources}
    scope_ids = {g.id for g in scopes}
    custom_ids = {c.id for c in customs}

    # 1. Orphan Customs (no source references in CustomSource)
    for c in customs:
        links = [r for r in relationships if r.custom_id == c.id]
        if not links:
            if c.evidence_level != "DEMO":
                errors.append(f"Production custom ID {c.id} has no source references (orphan custom).")
            else:
                warnings.append(f"Demo custom ID {c.id} has no source references.")

    # 2. Missing Sources
    for rel in relationships:
        if rel.source_id not in source_ids:
            errors.append(f"Provenance link ID {rel.id} points to missing source ID {rel.source_id}.")
    for c in customs:
        if c.source_id is not None and c.source_id not in source_ids:
            errors.append(f"Custom ID {c.id} points to missing direct source ID {c.source_id}.")

    # 3. Broken Provenance
    for rel in relationships:
        if rel.custom_id not in custom_ids:
            errors.append(f"Provenance link ID {rel.id} points to missing custom ID {rel.custom_id}.")

    # 4. Invalid Rules
    for r in rules:
        if r.custom_id not in custom_ids:
            errors.append(f"Rule ID {r.id} points to missing custom ID {r.custom_id}.")
        try:
            json.loads(r.logic_json)
        except Exception:
            errors.append(f"Rule ID {r.id} has malformed or non-serializable logic_json.")

    # 5. Invalid Geographic References
    for c in customs:
        if c.geo_scope_id is not None and c.geo_scope_id not in scope_ids:
            errors.append(f"Custom ID {c.id} points to missing geo_scope_id {c.geo_scope_id}.")
        if c.evidence_level == "LOCAL_PRACTICE" and c.geo_scope_id is None:
            errors.append(f"Custom ID {c.id} is LOCAL_PRACTICE but lacks a geographic scope.")
    for comm in communities:
        if comm.scope_id is not None and comm.scope_id not in scope_ids:
            errors.append(f"Community ID {comm.id} points to missing scope_id {comm.scope_id}.")

    # 6. Invalid Verification States
    for c in customs:
        if c.evidence_level == "VERIFIED":
            if not c.reviewer:
                errors.append(f"Custom ID {c.id} is VERIFIED but lacks a reviewer.")
            if not c.review_date:
                errors.append(f"Custom ID {c.id} is VERIFIED but lacks review_date.")

    # 7. Inconsistent Version References
    version_semvers = {v.semver for v in versions}
    for consultation in consultations:
        if consultation.kb_version_used not in version_semvers:
            warnings.append(f"Consultation ID {consultation.id} references unregistered KB version '{consultation.kb_version_used}'.")

    # 8. Warnings for lower confidence
    for c in customs:
        if c.evidence_level in ["VERIFIED", "SUPPORTED"] and c.documentation_confidence < 0.7:
            warnings.append(f"Custom ID {c.id} is authoritative but has documentation confidence < 0.7 ({c.documentation_confidence}).")

    status = "PASS"
    if errors:
        status = "ERROR"
    elif warnings:
        status = "WARNING"

    log_audit(db, "integrity check completed", {
        "status": status,
        "error_count": len(errors),
        "warning_count": len(warnings)
    })

    return {
        "status": status,
        "errors": errors,
        "warnings": warnings
    }
