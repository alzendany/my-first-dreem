# AL-SHEIKH (الشيخ) — Knowledge Base Governance Policy (سياسة حوكمة قاعدة المعرفة)
**Document Version:** KB-GOV-1.0.0
**Project Phase:** Phase 1C Implementation

---

## 1. Introduction & Core Mission

AL-SHEIKH (الشيخ) is an offline-first, Arabic-first expert decision support system designed to assist in dispute mediation, reconciliation, and community dispute resolution. Given the delicate nature of community arbitration and traditional customs, the integrity, traceability, and correctness of the underlying knowledge base are paramount.

This document establishes the official governance rules, schemas, validation logic, and standards for creating, updating, and verifying records within the AL-SHEIKH Knowledge Base.

---

## 2. Prohibition of Fabricated Knowledge (منع تزييف المعرفة)

### **Mandatory Rule: ZERO Fictional/Fabricated Yemeni Knowledge**
To prevent cultural misrepresentation, legal errors, or the spreading of fictional claims, **absolutely no fabricated, fictional, or invented customs, rules, books, scholars, manuscripts, or historical claims may be entered into the production database.**

Any synthetic or demo data used for testing, development, or UI evaluation **MUST** be explicitly labeled:
* **Identifier/Name:** Starts with or includes `DEMO` (e.g., `DEMO_CUSTOM_001`, `DEMO_SOURCE_001`).
* **Evidence Level:** Must be strictly set to `DEMO`.
* **No Authoritative Use:** No synthetic/demo records can ever be mixed with production knowledge or treated as production-ready.

---

## 3. Anatomy of a Knowledge Record (مكونات سجل المعرفة)

A Knowledge Record represents a documented traditional custom, rule of mediation, or community agreement. Every record consists of the following attributes:

| Field Name | Type | Description | Arabic Description |
| :--- | :--- | :--- | :--- |
| `reference_name` | String | Unique identifier or reference name (e.g., `DEMO_CUSTOM_001`) | اسم المرجع المعرفي |
| `geographic_scope` | String | Specific geographical scope where this custom applies | النطاق الجغرافي |
| `community_scope` | String | Target community or tribal scope | النطاق المجتمعي / القبلي |
| `description` | String | Detailed textual description of the custom | وصف العرف المعرفي |
| `conditions_of_application` | String | Preconditions required for this custom to apply | شروط التطبيق والاستدعاء |
| `exceptions` | Array of Objects | Specific situations where this custom does not apply | الاستثناءات من التطبيق |
| `agreement_level` | String | Level of consensus in the community (e.g., Unanimous, Majority) | مستوى الإجماع المجتمعي |
| `documentation_notes` | String | Historical or contextual notes regarding documentation | ملاحظات التوثيق المعرفي |
| `source_references` | Array of Objects | Traceable list of published, physical, or archival sources | مراجع ومصادر الإثبات |
| `page_section` | String | Default page or section indicator inside the source | الصفحة أو القسم الفرعي |
| `reference_locator` | String | Explicit chapter, verse, line, or physical manuscript locator | محدد الموضع الدقيق |
| `publication_year` | Integer | Year the primary source was published or documented | سنة النشر أو التوثيق |
| `source_type` | String | Category of the source (e.g., Book, Archive, Document) | نوع المصدر (كتاب، وثيقة، أرشيف) |
| `evidence_level` | String | Controlled evidence state classification | مستوى الإثبات وحالة الدليل |
| `verification_status` | String | Official validation/review status | حالة التحقق والمراجعة |
| `historical_period` | String | Time period or epoch when this custom originated | الحقبة الزمنية والتاريخية |
| `documentation_confidence` | Float | Confidence value between `0.0` and `1.0` representing documentation fidelity | معامل الثقة في التوثيق |
| `reviewer` | String | Name of the expert reviewer who audited the record | اسم المراجع الخبير |
| `review_date` | String | Date when the latest review was completed | تاريخ المراجعة والتدقيق |
| `conflicting_sources` | Array of Strings | Opposing sources or alternative views where disputed | المصادر المعارضة أو المتعارضة |
| `legal_classification` | String | Modern statutory/civil law alignment of this custom | التصنيف القانوني المعاصر |
| `religious_classification` | String | Sharia-compliance/religious alignment details | التصنيف الشرعي للعرف |
| `notes` | String | General administration or supplementary notes | ملاحظات عامة وإضافية |

---

## 4. Controlled Evidence & Verification States (مستويات الإثبات وحالات التحقق)

To guarantee safety and transparency, every custom record belongs to one of eight controlled **Evidence States**.

### **1. VERIFIED (مُثبت ومحقق)**
* **Meaning:** Highly verified, authentic custom backed by multiple high-reliability sources and dual-expert review.
* **Rule:** Requires explicit `verification_status` of `VERIFIED`. The system must never automatically upgrade any record to `VERIFIED` without an explicit expert action.

### **2. SUPPORTED (مدعوم)**
* **Meaning:** Valid custom backed by solid documentation, but has not yet undergone the strict dual-review required for the highest verification level.

### **3. LOCAL_PRACTICE (ممارسة محلية)**
* **Meaning:** A custom restricted to a specific geographical village, valley, or sub-tribe.
* **Rule:** Must always remain geographically restricted. It **requires** a non-empty `geographic_scope` attribute to pass validation.

### **4. UNDER_REVIEW (قيد المراجعة والتدقيق)**
* **Meaning:** A newly compiled custom undergoing academic or community-expert validation.
* **Rule:** Cannot be used to generate automated recommendations until review completes.

### **5. DISPUTED (مُتنازع عليه)**
* **Meaning:** A custom with known, documented contradictions, opposing opinions, or geographical conflicts.
* **Rule:** Must remain visible as disputed. It **requires** a list of `conflicting_sources` to be populated to expose the dispute clearly to the mediator instead of silently resolving it.

### **6. UNVERIFIED (غير مؤكد)**
* **Meaning:** Anecdotal or oral reports that lack proper written or traceable citation.
* **Rule:** Cannot produce authoritative recommendations within the consultation logic.

### **7. DEMO (تجريبي / افتراضي)**
* **Meaning:** Purely synthetic records used for developer testing, automated pipeline runs, or interface verification.
* **Rule:** Cannot be treated as production knowledge. Must be cleanly separated.

### **8. ARCHIVED (مؤرشف)**
* **Meaning:** Obsolete, deprecated, or legally prohibited practices (e.g., customs violating basic human rights or local statutory laws).
* **Rule:** Kept purely for historical analysis. Cannot be used to produce recommendations.

---

## 5. Strict Provenance & Source Requirements (شروط إثبات المصدر)

Every production custom (where `evidence_level` is not `DEMO`) must be fully traceable. Any record lacking valid source references fails validation.

### **Traceability Elements**
A source reference object must identify:
1. **`source`**: The author, title, or institutional publisher of the source.
2. **`page_section` / `reference_locator`**: The location within the source where the custom is cited (where available).
3. **`geographic_scope`**: The geographical area of applicability (where relevant).
4. **`historical_period`**: The historical period of applicability (where relevant).

### **Prohibition of Vague Provenance**
The system forbids general, anonymous, or untraceable strings. The following terms **CANNOT** qualify as valid provenance by themselves and will fail the validation process:
* `"known custom"`
* `"traditional practice"`
* `"according to elders"`

If oral testimony or tribal council agreements are used, they must be rigorously structured (e.g., naming the specific tribe, date, council, and recorded protocol locator).

---

## 6. Understanding Documentation Confidence (فهم معامل ثقة التوثيق)

The field `documentation_confidence` represents a numeric score between **`0.0` (no confidence) and `1.0` (absolute certainty)**.

### **Crucial Distinction**
* `documentation_confidence` represents the **credibility and reliability of the documentation itself** (e.g., is the manuscript legible? Is the author a highly reliable historian? Is the decree physically signed?).
* It **does NOT** represent the probability of mediation success, nor does it represent the popularity of the custom.

---

## 7. JSON Rule Schema & Code Execution Policy (حوكمة صياغة القواعد المعرفية)

Future rules are defined as strictly declarative JSON structures.

### **Zero Arbitrary Execution Policy**
To ensure complete local security and sandboxing:
* The system is forbidden from executing arbitrary strings or code inside rules.
* The functions `eval()` and `exec()` **must never** be called or used to parse rules.
* Preconditions and conclusions must be formatted as structured JSON query trees (attributes, operators, values, actions), which are parsed and verified deterministically by the backend service.
