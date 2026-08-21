# الشيخ (AL-SHEIKH) — Master Architecture & Implementation Plan
## Offline-First, Arabic-First Expert Decision Support System for Mediation, Reconciliation, and Dispute-Resolution Preparation

---

## 1. Executive Architecture Summary

### 1.1 Project Purpose and Scope
**الشيخ (AL-SHEIKH)** is a highly specialized, local-first Expert Decision Support System (EDSS) designed for dispute mediators, community leaders, and reconciliation planners. It acts as an **expert assistant** that structures consultation paths, verifies documented community custom structures, evaluates evidence strength, alerts users to safety risks, and generates explainable, traceable recommendations.

**CRITICAL COMPLIANCE DIRECTIVE:**
The system is **NOT**:
* A replacement for a tribal, community, or religious leader.
* A real Sheikh, judge, arbitrator, lawyer, or religious authority.
* A guarantee of mediation success.

The application must prominently display legal disclaimers stating these boundaries at system startup and within every generated report.

### 1.2 Core Architectural Principles
1. **Explainable Expert System:** Recommendations are computed deterministically. The system does not use black-box models or cloud-based LLMs for authoritative reasoning. All paths from user inputs to output recommendations must be fully auditable and link back to specific, verified source documents.
2. **Deterministic and Traceable Reasoning:** Built using custom Python-based forward and backward chaining engines that match input facts to structured rules.
3. **Offline-First / Zero Cloud Dependency:** The application must operate entirely within a localized environment (e.g., inside VS Code or as a local desktop executable) without accessing public WAN, remote APIs, cloud databases, or external translation/inference engines.
4. **Arabic-First & RTL Native:** The user interface is meticulously tailored for the Arabic language, employing premium RTL (Right-to-Left) typography, responsive layouts, and culturally resonant, highly professional aesthetics.

---

## 2. Complete Proposed Directory Tree

The following clean-architecture structure is engineered to separate concerns, prevent monolith coupling, and facilitate offline deployment.

```
al-sheikh-expert-system/
├── README.md                      # General project information
├── AGENTS.md                      # Automation and development guidelines
├── backend/                       # Python FastAPI Authoritative Backend
│   ├── app/
│   │   ├── api/                   # API routes, Pydantic schemas, and local controllers
│   │   │   ├── router.py          # Unified API router
│   │   │   ├── endpoints/         # Endpoints: consultations, sources, customs, etc.
│   │   │   └── schemas/           # Pydantic data validation schemas
│   │   ├── core/                  # Configuration, safety/security setup, exceptions
│   │   │   ├── config.py          # App settings (environment, DB paths, etc.)
│   │   │   ├── security.py        # Input sanitization and local auth structures
│   │   │   └── exceptions.py      # Custom app exception declarations
│   │   ├── db/                    # Database models and session life-cycle
│   │   │   ├── session.py         # SQLAlchemy engine & session factory
│   │   │   └── models.py          # Declarative SQLAlchemy models (14 tables)
│   │   ├── expert_system/         # Authoritative Rule Engine
│   │   │   ├── engine.py          # Chaining implementation (Forward & Backward)
│   │   │   ├── facts.py           # Fact representation models
│   │   │   ├── rule_parser.py     # Rule syntax validator and interpreter
│   │   │   ├── safety.py          # Safety Engine interceptor
│   │   │   ├── conflict.py        # Conflict Resolution Engine
│   │   │   └── explanation.py     # Explanation Engine (trace back generator)
│   │   └── services/              # Domain business logic
│   │       ├── kb_service.py      # Knowledge Base versioning and importers
│   │       ├── audit_service.py   # Tamper-evident local logging
│   │       └── consultation.py    # Consultation session state handlers
│   ├── main.py                    # FastAPI application initialization
│   └── requirements.txt           # Python backend dependencies
├── frontend/                      # React TypeScript Frontend
│   ├── public/                    # Static assets, local web fonts (Tajawal, Amiri)
│   ├── src/
│   │   ├── assets/                # Local styling, icons, images
│   │   ├── components/            # Reusable UI Components
│   │   │   ├── layout/            # Sidebar, Header, Arabic RTL containers
│   │   │   ├── ui/                # Buttons, cards, modals, tables
│   │   │   └── consultation/      # Dynamic question wizards, explanation views
│   │   ├── pages/                 # High-level Dashboard pages
│   │   │   ├── Dashboard.tsx      # الرئيسية
│   │   │   ├── Consult.tsx        # استشارة جديدة
│   │   │   ├── Cases.tsx          # الحالات
│   │   │   ├── KnowledgeBase.tsx  # قاعدة المعرفة
│   │   │   ├── Sources.tsx        # المصادر والمراجع
│   │   │   ├── Rules.tsx          # القواعد
│   │   │   ├── Glossary.tsx       # المصطلحات
│   │   │   ├── Reports.tsx        # التقارير
│   │   │   ├── ManageKB.tsx       # إدارة المعرفة
│   │   │   ├── Settings.tsx       # الإعدادات
│   │   │   └── About.tsx          # حول النظام
│   │   ├── hooks/                 # Custom React hooks (offline state, sync)
│   │   ├── services/              # API wrapper (Axios configurations)
│   │   ├── types/                 # TypeScript interface declarations
│   │   ├── App.tsx                # React application entry node
│   │   └── main.tsx               # DOM mounter
│   ├── vite.config.ts             # Vite server and RTL build directives
│   ├── package.json               # Frontend package manager manifest
│   └── tsconfig.json              # TypeScript compilation setup
├── knowledge/                     # Decoupled Knowledge Base files
│   ├── schemas/                   # JSON schemas validating rules and customs
│   │   ├── custom.schema.json     # Schema for customs entries
│   │   └── rule.schema.json       # Schema for logic engine rules
│   └── versions/                  # Documented knowledge base releases
│       ├── KB-1.0.0.json          # Production KB Release v1.0.0
│       └── KB-1.1.0.json          # Production KB Release v1.1.0
├── data/                          # Data directory for SQLite engine
│   ├── al_sheikh.db               # Local SQLite database file
│   └── backups/                   # Standard local database backups
├── docs/                          # Developer documentation
│   └── architecture_and_implementation_plan.md
├── scripts/                       # Local management scripts
│   ├── validate_kb.py             # Schema validator CLI
│   └── backup_db.py               # Local backup generator CLI
└── tests/                         # Test suites
    ├── backend/                   # Python unit & API tests
    ├── expert_system/             # Chaining, safety, and explanation verification
    └── frontend/                  # React rendering & interaction tests
```

### Directory Design Justification
* **Decoupled Knowledge Layer (`knowledge/`):** Separating the knowledge base schema and versions from the application code guarantees that knowledge engineers can draft, version-control, and sign off on knowledge assets independently of frontend/backend changes.
* **Granular Backend Expert Engine (`backend/app/expert_system/`):** Isolating the components of reasoning (engine, safety, explanation, conflict, rule parser) ensures modular unit-testability, enabling the validation of individual engine parts without mocking the entire database.

---

## 3. Technology Stack with Justifications

| Layer | Technology | Version | Justification |
| :--- | :--- | :--- | :--- |
| **Operating Runtime** | Local Environment | - | Zero external dependencies; must run fully locally inside an offline workspace. |
| **Backend Framework** | **Python** / **FastAPI** | Python 3.13+, FastAPI 0.115+ | **Python 3.13** provides native structural pattern matching and superior async capabilities for local rules parsing. **FastAPI** provides automatic Swagger schema generation and robust Pydantic integration for lightning-fast parsing. |
| **Data Validation** | **Pydantic** | v2.x | Generates schema validations at the API boundary, guaranteeing strict type conformance for inputs. |
| **Database Engine** | **SQLite** | v3+ | Fully serverless, stored in a single local file, supporting ACID compliance offline with negligible memory footprint. |
| **Database ORM** | **SQLAlchemy** | v2.0 | Standard Python ORM ensuring safe parameterized queries, type-safe models, and easy migration strategies. |
| **Frontend Runtime** | **Vite** | v5+ | High-performance bundling and lightweight local dev server. |
| **Frontend Framework** | **React** | v18+ | Declarative component model suited for developing high-fidelity, reactive dashboard interfaces. |
| **Type Safety** | **TypeScript** | v5+ | Drastically reduces runtime client errors by strictly mapping REST interfaces into typed variables. |
| **Styling** | **Tailwind CSS** | v3+ | Utilizes customized configurations to easily support utility-first RTL rendering natively. |
| **Typography** | **Tajawal & Amiri** | WOFF2 local | Premium, highly readable Arabic fonts bundled locally to guarantee identical presentation in offline environments. |

---

## 4. Backend Architecture

The backend adopts a clean layered architecture designed to prevent tight coupling.

```
+-------------------------------------------------------------+
|                        FastAPI App                          |
|         - Request Sanitization, Route Dispatches             |
+-------------------------------------------------------------+
                              │
                              ▼
+-------------------------------------------------------------+
|                      Services Layer                         |
|         - DB Sessions, Knowledge Importers, Auditing         |
+-------------------------------------------------------------+
                              │
                              ▼
+-------------------------------------------------------------+
|                   Expert System Domain Engine               |
|      - Fact Parsing  - Rule Matching  - Safety Guardrails   |
+-------------------------------------------------------------+
                              │
                              ▼
+-------------------------------------------------------------+
|                     Data Access Layer                       |
|       - SQLAlchemy v2.0 Declarative SQLite Mapper           |
+-------------------------------------------------------------+
```

### Key Architectural Standards:
* **No global shared state:** Every API invocation fetches or initializes a localized database session through FastAPI dependency injection (`Depends(get_db)`), ensuring transaction isolation.
* **Type-Annotated Signatures:** Every function signature must leverage Python type hints to facilitate automated validation.
* **Explicit Error Boundary:** No raw database tracebacks are sent back to the API. Exceptions are captured, logged locally via a tamper-evident audit service, and formatted into safe Arabic/English user errors.

---

## 5. Frontend Architecture

The React client acts as a stateless viewer that drives state transition pages, utilizing a local storage caching paradigm to survive app-restarts.

```
+-----------------------------------------------------------------+
|                       Vite Dev Server (Local)                   |
+-----------------------------------------------------------------+
                                │
                                ▼
+-----------------------------------------------------------------+
|                         App Component                           |
|       - App-level Providers, RTL Styling Layout, RTL Baseline    |
+-----------------------------------------------------------------+
                                │
                                ▼
+-----------------------------------------------------------------+
|                         Page Router                             |
|       - Client-side navigation (الرئيسية, استشارة, إلخ)          |
+-----------------------------------------------------------------+
         │                      │                      │
         ▼                      ▼                      ▼
+------------------+   +------------------+   +------------------+
| Dynamic Wizards  |   | State Handlers   |   | UI Shell / RTL   |
| (Consultation)   |   | (Zustand Cache)  |   | (Tailwind Arabic)|
+------------------+   +------------------+   +------------------+
```

### Key UI Features:
* **RTL Grid & Flex Layouts:** Uses Tailwind's `rtl:` variants and standard flex layouts (e.g., using `space-x-reverse`, `mr-` instead of `ml-`) to prevent structural breaking in Right-to-Left Arabic presentation.
* **Component-Level Safety Interceptors:** Consultation screens include high-priority banners that instantly block normal workflows if critical danger elements (like weapon presence) are flagged, directing users to standardized de-escalation layouts.
* **Stateless Local Caching:** State from an ongoing consultation is mirrored to `localStorage` continuously, allowing the user to resume after an unexpected browser close or application restart.

---

## 6. Expert System Architecture

The authoritative reasoning layer translates declarative custom laws and evaluation rules into structured logic using forward and backward chaining.

```
       FACTS INGESTION (User inputs, location, severities)
                           │
                           ▼
                  [ SAFETY ENGINE ] ──────► Trigger Alert? ──► YES ──► Safe Recommendation
                           │ (No)                                      (Escalation halt)
                           ▼
                 [ RULE MATCHING SYSTEM ] ◄───► [ KNOWLEDGE BASE ]
                           │
                           ▼
               [ INFERENCE & CHAINING ]
               - Forward: evaluate facts to conclude advice
               - Backward: determine next high-value question
                           │
                           ▼
             [ EVIDENCE & CERTAINTY ENGINE ] ◄─── [ SOURCES REGISTRY ]
                           │
                           ▼
             [ CONFLICT RESOLUTION ENGINE ] ──► Split detected? ──► YES ──► Flag Unresolved
                           │ (No)                                           (Expose dual-source)
                           ▼
             [ RECOMMENDATION ENGINE ]
                           │
                           ▼
             [ EXPLANATION ENGINE ] ──► Traceback (What? Why? Who? Scope?)
```

### 6.1 Inference Engine Mechanics
* **Forward Chaining:** Combines user inputs with context (e.g., case type, location) and steps through matching rules. If a rule's preconditions are satisfied, its conclusion is added as a new fact, potentially triggering subsequent rules.
* **Backward Chaining (Goal-Driven Question Selector):** To avoid overwhelming the user, the system prioritizes questions. It identifies target reconciliation paths, checks which facts are missing, and asks only the questions required to validate or exclude those paths.

### 6.2 Evidence and Confidence Engine
* **Source Weight Calculation:** Assigns a reliability metric based on source type (e.g., historical manuscript vs. unverified oral report).
* **Certainty Propagation:** Employs a deterministic certainty algorithm (e.g., modified MYCIN certainty factors) to compute the final recommendation confidence. If any prerequisite fact is unverified or disputed, the confidence score drops accordingly.

### 6.3 Explanation & Conflict Engine
* **Execution Trace:** Maintains a detailed DAG (Directed Acyclic Graph) of activated rules.
* **Trace Resolution:** If two rules generate contradictory recommendations, the Conflict Engine intercepts the path, suspends deterministic selection, and produces a split consultation screen comparing both sources side-by-side.

---

## 7. Database ER-Style Description

The schema represents the 14 core database entities required for metadata modeling, consultation records, and execution audits. All relations and strict SQLite foreign-key constraints are designed below:

```
+------------------+          +------------------+          +-----------------------+
|     sources      |◄─────────|     customs      |◄─────────|      exceptions       |
+------------------+          +------------------+          +-----------------------+
| id (PK)          |          | id (PK)          |          | id (PK)               |
| title (TEXT)     |          | source_id (FK)   |          | custom_id (FK)        |
| author (TEXT)    |          | description (TXT)|          | exception_desc (TEXT) |
| institution (TXT)|          | geo_scope_id(FK) |          | logic_override (TEXT) |
| year (INT)       |          +------------------+          +-----------------------+
+------------------+                   ▲
                                       │
+------------------+          +--------┴---------+          +-----------------------+
|   communities    |◄─────────|geographical_scopes|         |      case_types       |
+------------------+          +------------------+          +-----------------------+
| id (PK)          |          | id (PK)          |          | id (PK)               |
| name (TEXT)      |          | name (TEXT)      |          | name_ar (TEXT)        |
| scope_id (FK)    |          | parent_id (FK)   |          | description (TEXT)    |
+------------------+          +------------------+          +-----------------------+

+------------------+          +-------------------+         +-----------------------+
|  consultations   |◄─────────|consultation_answers|        |   inference_results   |
+------------------+          +-------------------+         +-----------------------+
| id (PK)          |          | id (PK)           |         | id (PK)               |
| case_type_id (FK)|          | consultation_id(FK|         | consultation_id (FK)  |
| community_id (FK)|          | question_key (TXT)|         | status (TEXT)         |
| severity_flag(TXT|          | value (TEXT)      |         | confidence (REAL)     |
| danger_level(TXT)|          +-------------------+         +-----------------------+
+------------------+
         ▲
         │
+--------┴---------+          +-------------------+         +-----------------------+
| triggered_rules  |◄─────────|  recommendations  |         |  knowledge_versions   |
+------------------+          +-------------------+         +-----------------------+
| id (PK)          |          | id (PK)           |         | id (PK)               |
| consultation_idFK|          | consultation_idFK |         | semver (TEXT, UNIQUE) |
| rule_id (TEXT)   |          | triggered_rule_id |         | released_at (DATETIME)|
| explanation (TXT)|          | recommendation_TXT|         | metadata_json (TEXT)  |
+------------------+          +-------------------+         +-----------------------+

+------------------+          +-------------------+
|      rules       |          |    audit_logs     |
+------------------+          +-------------------+
| id (PK)          |          | id (PK)           |
| custom_id (FK)   |          | timestamp (DTTM)  |
| logic_json (TEXT)|          | action (TEXT)     |
| is_active (BOOL) |          | detail_payload(TXT|
+------------------+          +-------------------+
```

### Table Specifications and Constraints:

1. **`sources`**
   * `id`: INTEGER PRIMARY KEY AUTOINCREMENT
   * `title`: TEXT NOT NULL
   * `author`: TEXT NOT NULL
   * `institution`: TEXT
   * `year`: INTEGER
   * `publisher`: TEXT
   * `publication_type`: TEXT (e.g., 'book', 'academic', 'historical', 'interview')
   * `location`: TEXT
   * `language`: TEXT DEFAULT 'Arabic'
   * `url`: TEXT (nullable)
   * `physical_reference`: TEXT
   * `reliability_classification`: TEXT CHECK(reliability_classification IN ('HIGH', 'MEDIUM', 'LOW', 'UNVERIFIED'))
   * `verification_status`: TEXT CHECK(verification_status IN ('VERIFIED', 'UNDER_REVIEW', 'UNVERIFIED'))
   * `notes`: TEXT

2. **`customs`**
   * `id`: INTEGER PRIMARY KEY AUTOINCREMENT
   * `source_id`: INTEGER REFERENCES sources(id) ON DELETE SET NULL
   * `geo_scope_id`: INTEGER REFERENCES geographical_scopes(id)
   * `description`: TEXT NOT NULL
   * `conditions_of_application`: TEXT NOT NULL
   * `agreement_level`: TEXT NOT NULL (e.g., 'Consensus', 'Majority', 'Minority')
   * `documentation_notes`: TEXT
   * `evidence_level`: TEXT CHECK(evidence_level IN ('VERIFIED', 'SUPPORTED', 'LOCAL_PRACTICE', 'UNDER_REVIEW', 'DISPUTED', 'UNVERIFIED', 'DEMO', 'ARCHIVED'))
   * `historical_period`: TEXT
   * `documentation_confidence`: REAL CHECK(documentation_confidence >= 0.0 AND documentation_confidence <= 1.0)
   * `reviewer`: TEXT
   * `review_date`: DATETIME
   * `conflicting_sources`: TEXT (JSON serialized array of references)
   * `legal_classification`: TEXT
   * `religious_classification`: TEXT
   * `notes`: TEXT

3. **`rules`**
   * `id`: TEXT PRIMARY KEY
   * `custom_id`: INTEGER REFERENCES customs(id) ON DELETE CASCADE
   * `logic_json`: TEXT NOT NULL (Pydantic rule definition mapping fact preconditions to logic outcomes)
   * `is_active`: BOOLEAN DEFAULT TRUE

4. **`exceptions`**
   * `id`: INTEGER PRIMARY KEY AUTOINCREMENT
   * `custom_id`: INTEGER REFERENCES customs(id) ON DELETE CASCADE
   * `exception_desc`: TEXT NOT NULL
   * `logic_override`: TEXT NOT NULL

5. **`communities`**
   * `id`: INTEGER PRIMARY KEY AUTOINCREMENT
   * `name`: TEXT NOT NULL UNIQUE
   * `scope_id`: INTEGER REFERENCES geographical_scopes(id)

6. **`geographical_scopes`**
   * `id`: INTEGER PRIMARY KEY AUTOINCREMENT
   * `name`: TEXT NOT NULL
   * `parent_id`: INTEGER REFERENCES geographical_scopes(id) ON DELETE CASCADE

7. **`case_types`**
   * `id`: INTEGER PRIMARY KEY AUTOINCREMENT
   * `name_ar`: TEXT NOT NULL UNIQUE
   * `description`: TEXT

8. **`consultations`**
   * `id`: INTEGER PRIMARY KEY AUTOINCREMENT
   * `case_type_id`: INTEGER REFERENCES case_types(id)
   * `community_id`: INTEGER REFERENCES communities(id)
   * `location_desc`: TEXT
   * `parties_summary`: TEXT
   * `severity`: TEXT CHECK(severity IN ('LOW', 'MEDIUM', 'HIGH', 'CRITICAL'))
   * `danger_level`: TEXT CHECK(danger_level IN ('SAFE', 'RISK_OF_COERCION', 'CRIMINAL', 'LIFE_THREAT'))
   * `mediator_name`: TEXT
   * `urgency`: TEXT CHECK(urgency IN ('ROUTINE', 'URGENT', 'IMMEDIATE'))
   * `kb_version_used`: TEXT NOT NULL
   * `created_at`: DATETIME DEFAULT CURRENT_TIMESTAMP

9. **`consultation_answers`**
   * `id`: INTEGER PRIMARY KEY AUTOINCREMENT
   * `consultation_id`: INTEGER REFERENCES consultations(id) ON DELETE CASCADE
   * `question_key`: TEXT NOT NULL
   * `value`: TEXT NOT NULL (User selected answer value)

10. **`inference_results`**
    * `id`: INTEGER PRIMARY KEY AUTOINCREMENT
    * `consultation_id`: INTEGER REFERENCES consultations(id) ON DELETE CASCADE
    * `status`: TEXT NOT NULL
    * `confidence`: REAL NOT NULL
    * `generated_at`: DATETIME DEFAULT CURRENT_TIMESTAMP

11. **`triggered_rules`**
    * `id`: INTEGER PRIMARY KEY AUTOINCREMENT
    * `consultation_id`: INTEGER REFERENCES consultations(id) ON DELETE CASCADE
    * `rule_id`: TEXT REFERENCES rules(id)
    * `explanation_ar`: TEXT NOT NULL

12. **`recommendations`**
    * `id`: INTEGER PRIMARY KEY AUTOINCREMENT
    * `consultation_id`: INTEGER REFERENCES consultations(id) ON DELETE CASCADE
    * `triggered_rule_id`: INTEGER REFERENCES triggered_rules(id)
    * `recommendation_text`: TEXT NOT NULL

13. **`knowledge_versions`**
    * `id`: INTEGER PRIMARY KEY AUTOINCREMENT
    * `semver`: TEXT NOT NULL UNIQUE
    * `released_at`: DATETIME DEFAULT CURRENT_TIMESTAMP
    * `metadata_json`: TEXT

14. **`audit_logs`**
    * `id`: INTEGER PRIMARY KEY AUTOINCREMENT
    * `timestamp`: DATETIME DEFAULT CURRENT_TIMESTAMP
    * `action`: TEXT NOT NULL
    * `detail_payload`: TEXT NOT NULL

---

## 8. Knowledge Model

Every entry inside the knowledge registry enforces explicit traceability to real sources. The backend uses Pydantic to validate that any imported custom matches this strict layout:

### Pydantic Specification Schema
```python
class CustomSchema(BaseModel):
    # Core Fields
    reference_name: str
    geographic_scope: str
    description: str
    conditions_of_application: str
    exceptions: list[str]
    agreement_level: str
    documentation_notes: str

    # Additional Audit & Traceability Fields
    source_id: int
    page_section: str
    publication_year: int
    source_type: str
    evidence_level: str  # Must be one of the 8 status types
    verification_status: str
    historical_period: str
    community_scope: str
    documentation_confidence: float  # 0.0 to 1.0
    reviewer: str
    review_date: str
    conflicting_sources: list[int]
    legal_classification: str
    religious_classification: str
    notes: str
```

---

## 9. Source Verification Model

The credibility of the expert recommendations depends on the strict validation of its sources. The source verification model implements a rigid state-machine flow:

```
                  [ SUBMITTED BY KNOWLEDGE ENGINEER ]
                                   │
                                   ▼
                            [ UNDER_REVIEW ]
                                   │
             ┌─────────────────────┴─────────────────────┐
             ▼ (Passes cross-check)                      ▼ (Rejected / Fails)
       [ SUPPORTED ]                               [ UNVERIFIED ]
             │                                           │
             ▼ (Consensus & Peer review)                 ▼
        [ VERIFIED ]                                [ ARCHIVED ]
```

### Reliability Levels:
1. **VERIFIED:** Sourced from official records, validated academic manuscripts, or peer-reviewed customary compilations. High inference weight.
2. **SUPPORTED:** Sourced from multiple oral field histories or validated secondary publications, lacking formal consensus. Moderate inference weight.
3. **LOCAL_PRACTICE:** Strictly verified within a localized community; engine will block propagation of this rule outside its specific geographical scope.
4. **DISPUTED:** Sourced from contradicting texts; triggers split conflict presentation automatically.
5. **UNVERIFIED / DEMO:** Draft entries; entirely excluded from generating production-level recommendations.

---

## 10. Rule Model

Rules represent operational logic extracted from verified customs.

### Logical Rule DSL Syntax (YAML representation inside the Engine)
```yaml
rule_id: "RULE-LAND-042"
custom_id: 18
preconditions:
  all:
    - field: "case_type"
      operator: "EQUALS"
      value: "property_boundary_dispute"
    - field: "immediate_danger"
      operator: "EQUALS"
      value: "false"
    - field: "parties_agreement_to_mediate"
      operator: "EQUALS"
      value: "true"
conclusions:
  recommendation: "تنفيذ معاينة ميدانية للحدود بحضور شهود عدول من ملاك الأراضي المجاورة."
  confidence_multiplier: 0.95
  explanation: "بناءً على العرف المستقر بوجوب المعاينة الميدانية المشتركة لتجنب الخلافات اللفظية."
```

The system parses these rules securely in Python without invoking dynamic string execution (`eval` or `exec`), ensuring sandboxed execution.

---

## 11. Inference Flow

```
1. Ingest Case Context Facts (Location, Severity, Party types)
2. Ingest User Answers continuously from Step-by-Step wizard
3. Run Safety Interceptor check first
    ├─ If danger flag is True: Immediately halt processing, return high-priority safety directive.
    └─ If Safe: Continue to Rule Matcher.
4. Run Forward Chaining:
    ├─ Locate all rules matching case_type and active scope.
    ├─ Evaluate conditions against ingested facts.
    └─ Append fired rule conclusions to the Temporary Fact Base.
5. Run Backward Chaining Goal Evaluator:
    ├─ Identify remaining unproven high-priority goals (e.g., specific settlement patterns).
    ├─ Calculate which missing facts are blocking those goals.
    └─ Dispatch the next highly-relevant question back to the React UI.
6. Compile final Recommendations:
    └─ Process weights based on source verification level.
```

---

## 12. Explanation Flow

To keep recommendations fully explainable, the engine returns a detailed audit trace mapped to Arabic templates:

```
[ RECOMMENDATION DISPATCHED ]
              │
              ├──► [ WHAT FACTS WERE USED? ]
              │    "المدخلات: نزاع حدودي، الأطراف متوافقون على الوساطة، لا وجود للسلاح."
              │
              ├──► [ WHICH RULES FIRED & WHY? ]
              │    "القاعدة (RULE-LAND-042) تطابقت لأن شروط المعاينة متوفرة."
              │
              ├──► [ WHICH SOURCE SUPPORTS IT? ]
              │    "مصدر الدعم: كتاب 'الأعراف اليمنية في القضاء القبلي'، صفحة ١٤٢."
              │
              ├──► [ WHAT SCOPE & EXCEPTIONS APPLY? ]
              │    "النطاق الجغرافي: صنعاء/همدان. الاستثناء: لا ينطبق في حال وجود رهن سابق."
              │
              └──► [ ARE THERE CONFLICTS OR NEED FOR HUMAN VERIFICATION? ]
                   "مستوى ثقة التوثيق: ٩٥٪. تنبيه: المعاينة تتطلب مهندساً مساحاً بشرياً معتمداً."
```

---

## 13. Conflict-Resolution Flow

The system strictly avoids selecting a recommendation when source guidelines conflict:

```
                     [ DETECT RULE COLLISION ]
               (Rule A recommends path X, Rule B recommends path Y)
                                │
                                ▼
         [ CALCULATE GEOGRAPHICAL & HISTORICAL OVERLAP ]
                                │
                                ▼
         [ ARE BOTH SOURCES ACTIVE & VALID IN THIS SCOPE? ]
                                │
         ┌──────────────────────┴──────────────────────┐
         ▼ (Yes, direct overlap)                       ▼ (No, distinct scopes)
    [ SUSPEND RESOLUTION ]                       [ FILTER BY PRECEDENCE ]
         │                                       - Apply localized rule over
         ▼                                         national rule.
  [ DISPATCH SPLIT VIEWS ]                       - Continue execution.
  - Render Source A + Scope A vs. Source B + Scope B
  - Require the human mediator to manually select the
    authoritative custom for this local session.
```

---

## 14. Safety Architecture

Mediators frequently handle emotionally charged or high-stakes community disputes. The Safety Engine acts as a robust check on all system outputs.

### Crucial Safety Interceptors:
1. **Immediate Violence Risk:** If the input variables contain indicators of bodily harm, active weapons, life threats, or immediate blood-revenge (ثأر) risk:
   * **Inference Halt:** Instantly halt standard mediation recommendations.
   * **Safety Action:** Generate a prominent safety overlay directing the mediator to halt the session and request professional safety intervention, highlighting standard de-escalation guidelines.
2. **Anti-Coercion Check:** Detects signs of forced agreement or severe power imbalances (e.g., vulnerable parties being threatened), disabling "consensus" rules and displaying a warning layout instead.
3. **Escalation Prevention Filter:** A strict validation step ensuring the system never recommends physical pressure, intimidation, or tribal mobilization.

---

## 15. API Architecture

The FastAPI API is fully stateless, exposing REST endpoints secured behind input schemas.

### Primary API Route Envelopes:

* `POST /api/v1/consultations/start`
  * **Payload:** Case metadata (case type, geographical scope, initial severity flags)
  * **Response:** Consultation ID, initial backward-chaining questions, safety warning headers.

* `POST /api/v1/consultations/{id}/answer`
  * **Payload:** Target question keys and selected user values.
  * **Response:** Updated facts base, subsequent dynamically selected questions, or final explainable recommendations if the reasoning chain finishes.

* `GET /api/v1/knowledge/sources`
  * **Payload:** Filtering criteria (scope, status, source type).
  * **Response:** Fully structured reference lists with validation classifications.

* `GET /api/v1/knowledge/customs`
  * **Payload:** Geographical boundaries or custom classifications.
  * **Response:** Traceable custom definitions.

---

## 16. Frontend Page/Component Architecture

The React app implements a premium Arabic-first experience, complete with an RTL sidebar, clean typography, and a dashboard feel:

### Main Application Views
1. **الرئيسية (Dashboard):** Rich visual layout displaying ongoing consultation stats, safety alerts, and quick action access points.
2. **استشارة جديدة (New Consultation):** Step-by-step interactive wizard using progressive discovery, loading questions dynamically based on the engine's backward-chaining state.
3. **الحالات (Cases):** Log of past consultations, with status indicators (e.g., Completed, Safe Halt, Open).
4. **قاعدة المعرفة (Knowledge Base):** Searchable index of customs, categorized by geographical scope and custom type.
5. **المصادر والمراجع (Sources & References):** Interactive library of registry entries.
6. **القواعد (Rules):** Visualization showing active logical rule definitions mapping to customs.
7. **المصطلحات (Glossary):** Comprehensive glossary of local mediation and arbitration terms.
8. **التقارير (Reports):** Clean layout with PDF generation controls for mediation reports and audit traces.
9. **إدارة المعرفة (Manage KB):** Admin tools for local JSON knowledge import/export and schema validation checks.
10. **الإعدادات (Settings):** Database maintenance configurations, theme toggles, and offline caching options.
11. **حول النظام (About):** Essential developer information and standard liability disclaimers.

---

## 17. Testing Strategy

High-fidelity expert systems require strict test coverage to maintain deterministic accuracy.

### Testing Plan
* **Backend Logic Tests (PyTest):** Automated assertions confirming that forward/backward chaining algorithms operate correctly over simple mock datasets (containing zero fictional tribal data).
* **Deterministic Inference Tests:** Verifies that injecting structured inputs produces expected outputs with consistent confidence scores.
* **Safety Assertions:** Integrates tests that inject violent indicator flags to verify that the system halts standard mediation and outputs safety instructions.
* **Frontend Vitest Suites:** Unit-tests component layout rendering under RTL modes, ensuring CSS classes are applied correctly.

---

## 18. Security Strategy

Because the application is designed to run locally in sensitive environments, its security architecture emphasizes local containment and tamper-evidence.

### Security Implementation Specifications:
* **No `eval()` or `exec()` usage:** The Python rules-engine processes structured logical expressions (such as equality or greater-than) using explicit mapping dicts rather than raw python code execution.
* **Strict Local Input Validation:** Every incoming API string is processed through Pydantic validators to prevent SQL-injection attempts.
* **Tamper-Evident Auditing:** Every configuration update, knowledge version load, or consultation status modification writes a cryptographic checksum row to the local `audit_logs` table.

---

## 19. Offline Strategy

This application is designed to operate seamlessly without internet access (WAN-independent).

### Offline Engineering Directives:
* **Bundled Assets:** All styles, libraries, and fonts (Amiri, Tajawal) are bundled locally in the React app build package.
* **Local API Routing:** The React app addresses its requests to a loopback address (e.g., `http://localhost:8000`), expecting FastAPI to be run locally.
* **Persistent Local Storage:** Continuous client-side state is preserved inside the browser's native `localStorage`, enabling recovery from a local system restart or power interruption.

---

## 20. Development Phases

The development roadmap is divided into structured milestones to ensure incremental validation:

```
┌──────────────────────────────────────┐
│  Phase 1: Database & KB Core Schemas │
└──────────────────┬───────────────────┘
                   ▼
┌──────────────────────────────────────┐
│  Phase 2: Core Python Rules Engine   │
└──────────────────┬───────────────────┘
                   ▼
┌──────────────────────────────────────┐
│  Phase 3: Rest API & Safety Layer    │
└──────────────────┬───────────────────┘
                   ▼
┌──────────────────────────────────────┐
│  Phase 4: Responsive RTL Frontend    │
└──────────────────┬───────────────────┘
                   ▼
┌──────────────────────────────────────┐
│  Phase 5: Consultation Logic & QA    │
└──────────────────┬───────────────────┘
                   ▼
┌──────────────────────────────────────┐
│  Phase 6: Integration & Verification │
└──────────────────────────────────────┘
```

---

## 21. Dependencies

### Python Backend (requirements.txt)
```text
fastapi>=0.115.0
uvicorn[standard]>=0.30.0
pydantic>=2.8.0
sqlalchemy>=2.0.0
pytest>=8.0.0
pyyaml>=6.0.0
```

### Frontend (package.json)
```json
{
  "dependencies": {
    "react": "^18.3.0",
    "react-dom": "^18.3.0",
    "react-router-dom": "^6.24.0",
    "lucide-react": "^0.395.0",
    "zustand": "^4.5.0",
    "axios": "^1.7.0"
  },
  "devDependencies": {
    "typescript": "^5.4.0",
    "vite": "^5.3.0",
    "tailwindcss": "^3.4.0",
    "autoprefixer": "^10.4.0",
    "postcss": "^8.4.0"
  }
}
```

---

## 22. Local Development Workflow

A robust, localized workspace workflow handles the offline orchestration:

### 1. Database Setup
```bash
# Set up database file and run seed setup
cd backend
python -c "from app.db.session import init_db; init_db()"
```

### 2. Launch Backend Server
```bash
# Start FastAPI backend locally on port 8000
uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

### 3. Launch Frontend Client
```bash
# In another terminal tab, run Vite dev server
cd frontend
npm install
npm run dev -- --port 3000
```

Open a local browser and navigate to `http://localhost:3000` to interact with the full Arabic RTL interface.

---

## 23. Potential Architectural Risks & 24. Mitigations

### 1. Risk: Backward Chaining Performance Lag
* **Description:** As the rule base grows, resolving missing rules recursively can introduce latency on slow or older local processors.
* **Mitigation:** Compile logical dependencies into static DAGs at startup, converting complex chaining operations into simple lookup operations.

### 2. Risk: Local File Locking (SQLite)
* **Description:** Concurrent queries or rapid UI operations might lock the single-user local SQLite database.
* **Mitigation:** Enable Write-Ahead Logging (WAL) mode in SQLAlchemy connection parameters, allowing multiple concurrent reads with isolated writes.

### 3. Risk: RTL Typography Rendering Inconsistencies
* **Description:** Variations in rendering engines on local browsers can cause text truncation or visual clipping in Arabic RTL views.
* **Mitigation:** Enforce strict CSS box layouts using Tailwind’s absolute sizes combined with localized web fonts rather than system fonts.

---

## 25. Exact Implementation Order

To ensure a structured, risk-mitigated build, developers should adhere to this exact sequence:

1. **Local Database Core & Seed Configurations:** Build models, establish local file sessions, and define relational constraints.
2. **Knowledge Base Schema & CLI Validator:** Build JSON schemas and command-line parsing validators inside the `scripts/` directory.
3. **Core Engine Forward & Backward Chaining:** Write unit tests for chaining mechanics using simple, synthetic logic.
4. **Safety & Conflict Engine Interceptors:** Implement active guardrails and dual-source collision logic.
5. **Rest API Routes Integration:** Package expert engine modules inside clean, async FastAPI routers.
6. **RTL Web Layout Frame and Theme:** Set up Tailwind typography and layout frameworks in the React workspace.
7. **Dynamic Consultation Wizard Interface:** Build reactive components to render backward-chaining questions based on API responses.
8. **E2E Offline Verification:** Run automated test suites to ensure proper functioning of the local components.

---
*End of Master Architecture Specification.*
