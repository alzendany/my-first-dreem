# AL-SHEIKH (الشيخ) — Source Verification & Provenance Policy
**Document Version:** KB-VER-1.0.0
**Project Phase:** Phase 1D Implementation

---

## 1. Provenance Principles (مبادئ التوثيق وإسناد المصادر)

Every custom inside the AL-SHEIKH system must be strictly traceable to one or more verified sources of knowledge. Fictional, vague, or anonymous references (such as "traditional practice" or "known custom") are forbidden.
For a record to be authoritative, it must reference:
1. **Title and Author/Institution**: The book, manuscript, or council decree that documents the custom.
2. **Page/Section and Reference Locator**: The precise page or chapter where the custom is defined.
3. **Relationship Type**: The connection between the custom and the source.

---

## 2. Supported Relationship Types (أنواع العلاقات الإثباتية)

We support five deterministic relationship classifications between customs and their sources:
* **PRIMARY**: The definitive primary documentation containing the exact text/rule.
* **SUPPORTING**: Corroborative documentation confirming the practice is indeed current/historical.
* **CONFLICTING**: Sources presenting opposing customs or alternative mediation models.
* **HISTORICAL**: Sources detailing how the custom developed over time.
* **SECONDARY**: Interpretative commentary or academic analysis of the custom.

---

## 3. Source Reliability Classifications (تصنيف موثوقية المصادر)

Each registered source is labeled with one of the following reliability levels:
* **HIGH**: Universally recognized manuscripts, official decrees, or peer-reviewed legal compilations.
* **MEDIUM**: Local administrative records, family letters, or secondary publications by recognized scholars.
* **LOW**: Uncorroborated modern claims or single-respondent interview transcriptions.
* **UNVERIFIED**: Oral reporting lacking physical references or published records.

---

## 4. Verification States & Transitions (حالات التحقق والتدقيق)

Every source and custom follows a strict, non-skippable workflow.

### **Source Verification Workflow**
```
UNVERIFIED -> UNDER_REVIEW -> VERIFIED
```
* **UNVERIFIED**: Newly entered source. No validation has been performed yet.
* **UNDER_REVIEW**: An expert has started auditing the provenance and checking details.
* **VERIFIED**: The source is verified to be completely authentic. Transition to this state requires explicit human review and reviewer/date metadata.

### **Custom Evidence Workflow**
```
UNVERIFIED -> UNDER_REVIEW -> SUPPORTED -> VERIFIED
```
* **UNVERIFIED**: Cannot produce authoritative recommendations.
* **UNDER_REVIEW**: Under academic and mediation-expert validation.
* **SUPPORTED**: Authenticated custom, but awaiting dual-reviewer consensus or final signing.
* **VERIFIED**: Fully authentic custom. Requiring **explicit traceable provenance** (at least one linked source) and cannot be reached without an explicit human review action.

---

## 5. Explicit Human Review Requirement (شرط المراجعة البشرية الصريحة)

The system **never** transitions a source or custom to `VERIFIED` automatically. Human verification is a mandatory, auditable action that must preserve:
* **Reviewer Name**: The verified identity of the expert reviewer.
* **Review Date**: The exact time of approval.
* **Review Notes**: Qualitative assessment of accuracy, consistency, and compliance.
* **Transition Rejection**: Any attempt to skip workflow steps (e.g. `UNVERIFIED` to `VERIFIED`) must be strictly rejected by the backend engine.

---

## 6. Conflicting Sources & Disputes (التعامل مع التعارض والنزاعات المعرفية)

If a custom contains conflicting sources:
* **Preservation Policy**: All primary and conflicting source associations must be explicitly preserved in `CustomSource` mapping.
* **Disputed Status**: The custom must remain explicitly in the `DISPUTED` evidence level.
* **No Silent Resolution**: The system must expose the dispute clearly to the mediator rather than silently resolving it, ensuring both sides of the conflict remain fully visible.

---

## 7. Geographic and Community Scope (النطاق الجغرافي والمجتمعي)

Customs categorized as `LOCAL_PRACTICE` must have a geographic/community scope defined (referencing a `GeographicalScope` or a `Community` record). Without a defined local scope, the custom will fail validation.

---

## 8. Audit Trail (سجل التدقيق والرقابة)

Every state transition and registry action creates a permanent entry in the `audit_logs` table containing:
* **Action Type**: (e.g. `source_created`, `source_updated`, `verification_approved`, `source_linked_to_custom`, `verification_status_changed`).
* **Timestamp**: Accurate UTC time.
* **Detail Payload**: Structuring the reviewer, old/new states, linked entity IDs, and notes, while preserving absolute data safety.

---

## 9. Absolute Prohibition Against Fabricated Knowledge (منع تزييف المعرفة)

AL-SHEIKH is designed for real-world legal and mediation assistance. **No fictional or fabricated Yemeni tribal custom, book, manuscript, citation, scholar, or historical claim may be seeded into the production environment.**
All test data used in development and automated testing must be clearly marked with `DEMO` or `TEST`.
