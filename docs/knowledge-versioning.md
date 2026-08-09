# AL-SHEIKH (الشيخ) — Knowledge Base Versioning & Transactional Operations
**Document Version:** KB-VER-1.0.0
**Project Phase:** Phase 1E Implementation

This document specifies the official semantic versioning standards, database transactions, activation rules, and archival workflows.

---

## 1. Semantic Versioning Rules

All AL-SHEIKH Knowledge Base versions follow strict semantic versioning structure:

```
MAJOR.MINOR.PATCH
```

- **MAJOR**: Structural schema changes or complete rewrites of the customary ruleset database.
- **MINOR**: Addition of new geographical scopes, community branches, rules, or significant batches of newly validated customs.
- **PATCH**: Typos, minor metadata updates, or page reference correction inside existing sources.

### Mandatory Rules:
1. Version identifiers must be validated string expressions following semantic versioning precisely (e.g., `1.0.0`, `1.1.0`, `2.0.0`).
2. The system **MUST NOT** automatically invent or guess version numbers when importing production knowledge. Version numbers are explicitly declared in the JSON package manifest.

---

## 2. Version States

A version tracked in the `knowledge_versions` database can exist in one of three states:
- **DRAFT**: A work-in-progress version that is not yet ready for consultation.
- **ACTIVE**: The single selected version currently active for live expert consultations.
- **ARCHIVED**: Obsolete or deprecated version. Cannot be used for new consultations, but remains available for auditing and historical reviews.

---

## 3. Transactional Safety & Importer Rollbacks

Knowledge Base imports must be **atomic**. Since the database contains many interdependent tables (sources, customs, exceptions, rules, scopes, communities, provenance), importing a broken or partial package is catastrophic for the integrity of the Expert Decision Support System.

### Safe Transaction Protocol:
1. **Initiate Transaction:** All DB modifications occur inside a single, dedicated database transaction block.
2. **Structural Validation:** Run rapid syntax & format verification against the schema.
3. **Reference Verification:** Confirm all Foreign Keys are correctly mapped. Ensure there are no duplicate IDs or missing sources.
4. **Validation Report:** Output validation warnings and errors.
5. **Enforce Absolute Rollback:** If any error is encountered during validation or writing to database tables:
   - Execute an immediate `db.rollback()`.
   - Record an `import rejected` action in the audit logs.
   - Inform the user of the precise failure line/column.
6. **Commit on Pass:** If and only if the package passes every validation rule and database write executes successfully:
   - Execute a `db.commit()`.
   - Record `import completed` action in the audit logs.

---

## 4. Integrity Checker

An automated integrity checker runs diagnostics across the active version, reporting:
- **PASS**: The resource is fully compliant and consistent.
- **WARNING**: Inconsistencies that do not prevent consultation but require review (e.g., supported customs with lower documentation confidence, missing optional notes).
- **ERROR**: Critical integrity violations that require immediate correction or disable the version (e.g., orphan customs, missing sources, broken provenance relations).
