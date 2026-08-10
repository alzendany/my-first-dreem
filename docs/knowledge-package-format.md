# AL-SHEIKH (الشيخ) — Knowledge Base Package Format Specification
**Document Version:** KB-PKG-1.0.0
**Project Phase:** Phase 1E Implementation

This document specifies the official offline-first format for exportable and importable AL-SHEIKH Knowledge Base packages.

---

## 1. Overview

The AL-SHEIKH system operates completely offline. In order to manage version changes, perform updates, and audit the knowledge base without remote API or internet connectivity, all knowledge content is compiled into structured JSON package files.

Every package is a single, self-contained JSON file containing a manifest, schema-validated record lists, and topological link definitions preserving full source-to-custom provenance.

---

## 2. Package Structure

An offline package contains 9 mandatory components:

1. **`manifest`**: Administrative metadata describing the exported package and version info.
2. **`sources`**: List of published books, manuscripts, decrees, and institutional records serving as authority.
3. **`geographical_scopes`**: Hierarchical geographic regions where customs may apply.
4. **`communities`**: Social/tribal entities linked to geographical scopes.
5. **`customs`**: Documented customary reconciliation practices and rules of dispute resolution.
6. **`rules`**: Declarative logical preconditions, conditions, and actions mapped to customs.
7. **`exceptions`**: Logic override conditions for customs.
8. **`provenance_relationships`**: Core link records showing exactly which sources validate which customs.
9. **`metadata`**: Optional package-wide extensibility metadata.

---

## 3. Structural Specification & Schema

```json
{
  "manifest": {
    "package_id": "PKG-e362c702",
    "semver": "1.0.0",
    "exported_at": "2023-10-27T10:00:00Z",
    "format_version": "1.0",
    "description": "Initial base customary knowledge ruleset"
  },
  "sources": [
    {
      "id": 1,
      "title": "Ancient Customary Laws of Reconciliation",
      "author": "Al-Hakami",
      "institution": "Sanaa Historical Institute",
      "year": 1985,
      "publisher": "Al-Adab Publishing",
      "publication_type": "Book",
      "location": "Sanaa",
      "language": "Arabic",
      "url": "http://local-archive/laws-hakam.pdf",
      "physical_reference": "Shelf 12, Vol 4",
      "reliability_classification": "HIGH",
      "verification_status": "VERIFIED",
      "notes": "Primary reference for tribal truce guidelines."
    }
  ],
  "geographical_scopes": [
    {
      "id": 1,
      "name": "Sanaa Region",
      "parent_id": null
    }
  ],
  "communities": [
    {
      "id": 1,
      "name": "Sanaa Central Tribe",
      "scope_id": 1
    }
  ],
  "customs": [
    {
      "id": 1,
      "source_id": 1,
      "geo_scope_id": 1,
      "description": "Tribal truce (قواعد الصلح والهدنة في النزاعات)",
      "conditions_of_application": "Triggered when active hostilities cease during arbitration.",
      "agreement_level": "Unanimous",
      "documentation_notes": "Highly documented in 20th century decrees.",
      "evidence_level": "VERIFIED",
      "historical_period": "Modern",
      "documentation_confidence": 0.95,
      "reviewer": "Sheikh Al-Zubairi",
      "review_date": "2023-10-01T12:00:00Z",
      "conflicting_sources": "",
      "legal_classification": "Aligned with civil reconciliation codes",
      "religious_classification": "Fully compliant with Sharia peace guidelines",
      "notes": ""
    }
  ],
  "rules": [
    {
      "id": "RULE_001",
      "custom_id": 1,
      "logic_json": "{\"preconditions\": {\"facts\": [{\"key\": \"hostilities_ceased\", \"operator\": \"==\", \"value\": true}]}, \"conclusions\": {\"actions\": [{\"type\": \"recommendation\", \"parameters\": {\"message\": \"Enforce ceasefire timeline\"}}]}}",
      "is_active": true
    }
  ],
  "exceptions": [
    {
      "id": 1,
      "custom_id": 1,
      "exception_desc": "Breach of trust during truce",
      "logic_override": "{\"preconditions\": {\"facts\": [{\"key\": \"truce_violation\", \"operator\": \"==\", \"value\": true}]}, \"conclusions\": {\"actions\": [{\"type\": \"escalate\"}]}}"
    }
  ],
  "provenance_relationships": [
    {
      "id": 1,
      "custom_id": 1,
      "source_id": 1,
      "relationship_type": "PRIMARY",
      "page_section": "Chapter 3, Page 150",
      "reference_locator": "Paragraph 4",
      "notes": "Exact citation matches traditional truce protocols."
    }
  ],
  "metadata": {
    "compiled_by": "AL-SHEIKH Academic Panel"
  }
}
```

---

## 4. Validation Rules

A package will be immediately **rejected** if any of the following occur during import:
1. **Malformed JSON:** Basic syntax errors in the package file.
2. **Missing required fields:** Manifest, sources, geographical_scopes, communities, customs, rules, exceptions, and provenance_relationships keys must all exist (even if empty).
3. **Duplicate IDs:** Detection of duplicate primary keys within any section (e.g., duplicate rule IDs or duplicate source IDs).
4. **Missing source references:** Any production custom (where `evidence_level` is not `DEMO`) that lacks a corresponding valid source reference or association in `provenance_relationships`.
5. **Invalid geographical scopes:** Customs claiming `LOCAL_PRACTICE` must have a defined `geo_scope_id` pointing to an existing scope record.
6. **Invalid evidence/verification states:** Enforces strict state alignments (e.g. `evidence_level == 'VERIFIED'` requires `verification_status == 'VERIFIED'`).
7. **Fabricated Yemeni Custom Detection:** Production records must not contain fabricated citations.

---

## 5. Absolute Traceability Requirement

Each production record in `customs` must have a matching entry in `provenance_relationships` linking it to a `source`. Anonymous or vague strings such as "known custom" or "according to elders" are banned as primary source titles and will trigger validation errors.
