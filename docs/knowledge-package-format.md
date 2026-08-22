# AL-SHEIKH (الشيخ) — Knowledge Package Format & Management
**Document Version:** KB-PKG-2.0.0
**Project Phase:** Phase 4B Implementation

---

## 1. Knowledge Base Management & Import/Export Pipeline

Phase 4B implements the operational Knowledge Base Management workflow on top of Phase 4A.

### Import Pipeline Architecture
1. **JSON Payload Inspection:** Parses structured JSON package.
2. **Preview & Diagnostics (`POST /api/v1/kb/preview-import`):** Analyzes counts of sources, customs, rules, exceptions, conflicts, evidence levels, verification statuses, and geographic scopes.
3. **Human Approval Enforcement:** Import requires explicit human reviewer approval (`approved=true`).
4. **Atomic Database Transaction:** Imports within an isolated sub-transaction (`db.begin_nested()`). Any failure triggers a complete rollback with zero partial imports.
5. **New Version Creation:** Successful import creates a new immutable semantic version (SemVer) record in `knowledge_versions`.

---

## 2. Evidence Levels & Governance

| Level | Arabic Label | Production Status | Description |
| :--- | :--- | :--- | :--- |
| `VERIFIED` | موثق | Permitted | Fully verified custom with dual-expert review and traceable provenance. |
| `SUPPORTED` | مدعوم | Permitted | Documented custom backed by valid source citations. |
| `LOCAL_PRACTICE` | ممارسة محلية | Permitted (Scoped) | Localized custom restricted to its documented geographic/community scope. |
| `UNDER_REVIEW` | قيد المراجعة | Blocked | Newly submitted custom under academic or community review. |
| `DISPUTED` | متعارض | Permitted (Flagged) | Disputed custom; exposes opposing sources and flags for human review. |
| `UNVERIFIED` | غير موثق | Blocked | Anecdotal custom lacking traceable provenance. |
| `DEMO` | تجريبي | Blocked (Prod) | Synthetic record for testing only. |
| `ARCHIVED` | مؤرشف | Blocked | Deprecated custom kept for historical records only. |

---

## 3. Round-Trip Verification & Export

Exporting a version (`GET /api/v1/kb/export?semver=X.Y.Z`) packages all sources, customs, rules, exceptions, geographical scopes, communities, and provenance relationships into a standalone JSON file that can be re-imported into a clean database without losing provenance.
