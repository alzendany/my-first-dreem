# Expert Inference Engine (Phases 2A, 2B & 2C) Documentation

This document explains the design, components, and usage of the deterministic, offline-first expert inference engine implemented in Phase 2A, upgraded in Phase 2B, and finalized with Phase 2C.

## Table of Contents
1. [Core Design Principles](#core-design-principles)
2. [Fact Model](#fact-model)
3. [Rule Model & Operators](#rule-model--operators)
4. [Multi-Step Forward Chaining](#multi-step-forward-chaining)
5. [Goal-Oriented Backward Reasoning](#goal-oriented-backward-reasoning)
6. [Structured Models (Phase 2B)](#structured-models-phase-2b)
7. [Question Prioritization & Ranking](#question-prioritization--ranking)
8. [Safety Priority & Blocking](#safety-priority--blocking)
9. [Rule Applicability & Filtering](#rule-applicability--filtering)
10. [Provenance Chain Tracing](#provenance-chain-tracing)
11. [Deterministic Confidence Propagation](#deterministic-confidence-propagation)
12. [Conflict-Aware Reasoning](#conflict-aware-reasoning)
13. [Phase 2C Final Core Additions](#phase-2c-final-core-additions)
14. [How to Run Engine Tests](#how-to-run-engine-tests)

---

## Core Design Principles
The AL-SHEIKH Expert Inference Engine is designed with three core constraints:
- **No Dynamic Code Execution:** Absolutely no `eval()`, `exec()`, or dynamic imports are used. All logic is parsed into structured Pydantic models and evaluated through an explicit comparison registry.
- **Offline-First Determinism:** Identical input facts combined with the same rule set will always produce identical derived conclusions, regardless of platform or network state.
- **Separation of Safety:** Safety interception is decoupled from normal inference to guarantee immediate intervention in case of danger.

---

## Fact Model
A **Fact** represents a discrete unit of information inputted or derived during a consultation.
Implemented in `backend/app/expert_system/facts.py`, a `Fact` is represented by an immutable Pydantic model containing:
- `key` (str): Unique identifier of the fact (e.g., `case_type`).
- `value` (Any): The factual value (can be boolean, string, numeric, or a list).
- `source` (str): Reference to the origin of the fact (e.g., `INPUT`, `RULE-001`).
- `confidence` (float): Degree of documentation or source reliability, bounded between `0.0` and `1.0`.
- `metadata` (dict): Additional key-value context.

---

## Rule Model & Operators
Rules are represented as structured data models in `backend/app/expert_system/rule_parser.py`.
Each **Rule** contains:
- `rule_id` (str): Unique rule code (e.g. `DEMO-RULE-001`).
- `scope` (str): Geographic or community scope.
- `preconditions` (Union[ConditionGroup, Condition]): Logical conditions that must evaluate to True.
- `conclusions` (List[Conclusion]): Derived assertions produced if preconditions are met.
- `priority` (int): Sort order; higher priority rules fire first.
- `enabled` (bool): True if the rule is active.
- `explanation` (str): Natural language reasoning.
- `source_reference` (str): Links to the verified source in the database.
- `applicability_metadata` (dict): Metadata containing scope constraints (historical period, case type, version, etc.).

### Supported Operators
The safe comparison registry supports exactly these operators:
- `EQUALS`
- `NOT_EQUALS`
- `CONTAINS`
- `NOT_CONTAINS`
- `GREATER_THAN`
- `GREATER_OR_EQUAL`
- `LESS_THAN`
- `LESS_OR_EQUAL`
- `IN`
- `NOT_IN`
- `EXISTS`
- `NOT_EXISTS`

### Condition Groups
Structured logic can be nested recursively using:
- `all` (ALL conditions in list must match)
- `any` (ANY condition in list must match)
- `not` (Negation of nested condition)

---

## Multi-Step Forward Chaining
Forward Chaining starts with initial facts, matches active rules, and iteratively adds derived facts until a stable fact base is reached.
- **Cycle and Loop Protection:** An iteration threshold (`max_iterations`, default `50`) halts execution if cyclic rules exist.
- **Deterministic Evaluation Order:** Rules are sorted descending by `priority`, and then alphabetically by `rule_id`.
- **Immutability:** The engine never mutates the original list of input facts.
- **Session-Based Inference:** In Phase 2B, `run_inference_session` encapsulates the complete forward chain, performing contextual filtering, tracing rule statuses (MATCHED, FIRED, DISABLED, NOT_APPLICABLE, MISSING_FACTS, CONFLICTED), propagating confidence, and recording provenance.

---

## Goal-Oriented Backward Reasoning
Backward Chaining is triggered with a list of targeted goals (e.g. `["recommendation"]`). The engine:
1. Identifies which active rules can conclude the target goal.
2. Inspects their prerequisites.
3. Separates known preconditions from missing preconditions.
4. Recursively traces rules capable of establishing missing preconditions.
5. Builds a complete dependency graph mapping facts and rules.
6. Detects cyclic dependencies to prevent infinite recursion.
7. Produces a structured reasoning path.

This recursive logic is implemented in `analyze_backward_goals`.

---

## Structured Models (Phase 2B)
Phase 2B introduces three vital models defined in `backend/app/expert_system/models_2b.py`:

### `KnowledgeContext`
Encapsulates current metadata environment:
- `knowledge_version` (str): Active KB version.
- `geographic_scope` (str): Active geographic scope (e.g. SANAA, ADEN).
- `community` (str): Targeted community name.
- `historical_period` (str): Historical era filtering.
- `case_type` (str): Dispute category (PROPERTY, COMMERCIAL, etc.).
- `active_rules` (List[str]): List of active/enabled rule IDs.
- `source_metadata` (Dict[str, Any]): Dictionary storing source details including source-level confidence values.

### `MissingFact`
Tracks facts needed to resolve goals:
- `fact_key` (str): Name of missing fact.
- `expected_values` (List[Any]): Possible values from precondition checks.
- `required_by_rules` (List[str]): Rule IDs directly blocked by this missing fact.
- `importance` (float): Deterministic priority ranking score.
- `dependency_depth` (int): Shortest recursion depth from target goals.
- `reason` (str): Reason for request.
- `blocking_goals` (List[str]): Target goals blocked by this missing fact.

### `InferenceSession`
A complete, serializable and deterministic summary of inference:
- `initial_facts` (List[Fact]): Facts supplied at start.
- `derived_facts` (Dict[str, Any]): Derived conclusions.
- `goals` (List[str]): Requested target goals.
- `fired_rules` (List[str]): Ordered list of rule IDs fired.
- `blocked_rules` (List[str]): List of rules rejected due to context or missing facts.
- `missing_facts` (List[MissingFact]): Deterministically sorted missing facts.
- `conflicts` (List[Conflict]): Incompatible conclusion conflicts.
- `provenance` (Dict[str, Any]): Traceability chain for every derived fact.
- `explanation_trace` (List[ExplanationTrace]): Explanatory trace of evaluated rules.
- `safety_state` (Dict[str, Any]): Flags safety halt and directive alerts.
- `confidence` (float): Combined evidence confidence.
- `status` (str): Execution status.

---

## Question Prioritization & Ranking
The engine features a deterministic **Question Prioritizer** that assigns importance scores to missing facts and ranks them to select the **NEXT BEST QUESTION** without machine learning or LLMs.

### Scoring Formula:
$$\text{Priority} = S_{safety} + S_{goals} + S_{rules} + S_{depth} + S_{priority}$$

- **Safety Relevance ($S_{safety}$):** $+10000.0$ if the fact is a critical safety flag (`weapon_present`, `immediate_threat`, `coercion_detected`, `danger_level`).
- **Blocked Goals ($S_{goals}$):** $+100.0 \times \text{number of blocked goals}$.
- **Blocked Rules ($S_{rules}$):** $+10.0 \times \text{number of blocked rules}$.
- **Dependency Depth ($S_{depth}$):** $\max(0.0, 50.0 - \text{depth} \times 5.0)$ (closer to goals gets higher weight).
- **Rule Priority ($S_{priority}$):** Maximum priority among the rules requiring this fact.

---

## Safety Priority & Blocking
Safety remains the ultimate priority. If any critical safety fact is unknown AND the requested goals involve a potentially dangerous dispute-resolution context:
- The engine marks the goal as **safety-blocked**.
- Sets the session status to `SAFETY_BLOCKED`.
- Prioritizes the safety-related missing facts at the absolute top of the queue.
- Prevents the generation of any normal dispute recommendations.

---

## Rule Applicability & Filtering
Before evaluating preconditions, the engine subjects rules to strict contextual filters. A rule is marked `NOT_APPLICABLE` and blocked from firing if:
- **Geographic Scope:** The rule's `scope` (if not GLOBAL) or metadata geographic scope mismatches the context's `geographic_scope`.
- **Knowledge Version:** The rule's metadata version mismatches the context's `knowledge_version`.
- **Community:** The rule's metadata community mismatches the context's `community`.
- **Historical Period:** The rule's metadata historical period mismatches the context's `historical_period` when filtering is enabled.
- **Case Type:** The rule's metadata case type mismatches the context's `case_type`.

---

## Provenance Chain Tracing
Every derived fact records a traceable provenance chain in the `provenance` map:
```json
{
  "fact_key": "reconciliation_outcome",
  "rule_id": "DEMO-RULE-003",
  "source_reference": "SOURCE-BOOK-A",
  "knowledge_version": "1.0.0",
  "custom_id": "CUSTOM-099",
  "rule_priority": 10,
  "precondition_confidence": 0.9,
  "conclusion_confidence_multiplier": 0.95,
  "source_confidence": 0.9,
  "combined_confidence": 0.7695,
  "dependencies": ["has_agreement"]
}
```
No conclusion is allowed without a fully transparent, step-by-step audit path.

---

## Deterministic Confidence Propagation
Conclusion confidence is calculated deterministically from metadata supplied to the engine:

$$C_{derived} = C_{pre} \times C_{rule} \times C_{source}$$

1. **Precondition Confidence ($C_{pre}$):**
   - Minimum confidence of terms for `all` groups.
   - Maximum confidence of matching terms for `any` groups.
   - $1.0$ for negation `not` groups.
2. **Rule Multiplier ($C_{rule}$):** Conclusion-specific confidence field if defined, else $1.0$.
3. **Source Confidence ($C_{source}$):** Looked up from `KnowledgeContext.source_metadata` matching the rule's `source_reference`, defaulting to $1.0$.

---

## Conflict-Aware Reasoning
If multiple applicable rules assert different, incompatible values for the same fact key:
- Every candidate is preserved with its details (rule, value, explanation, scope, source, version).
- The conflicting key is excluded from `derived_facts` to prevent logic pollution.
- The session flags `CONFLICT_REQUIRES_HUMAN_REVIEW` status.
- Genuine conflicts are never silently resolved; they are surfaced for human review.

---

## Phase 2C Final Core Additions

Phase 2C introduces finalized systems for Safety, Explanations, Conflict Resolution, Recommendation Composition, and Human-Review workflows.

### 1. Safety Engine
Located in `safety.py`, the `SafetyEngine` parses input facts to evaluate real-time safety.
- **Threat Triggers:** Analyzes `weapon_present`, `immediate_threat`, `coercion_detected`, `life_threat`, `revenge_risk`, and `criminal_activity`.
- **Safety Levels:**
  - **SAFE:** No threat flags. Inference proceeds normally.
  - **RISK:** Non-critical warning indicators present (e.g., `revenge_risk`). Warning alerts are issued, but processing can proceed.
  - **CRITICAL:** High danger triggers (e.g., `weapon_present`). Halts recommendation generation immediately, producing a secured block trace and returning safety-preserving directives.
- **Forbidden Term Mitigation:** Intercepts and filters any generated recommendations to guarantee that the system **NEVER** endorses concepts of `violence`, `intimidation`, `retaliation`, `coercion`, `revenge`, or `escalation`.

### 2. Conflict Resolution Engine
Located in `conflict.py`, the `ConflictResolutionEngine` provides automated, multi-category classification for contradicting rule outcomes:
- **Classification Categories:**
  - **geographic conflict:** Mismatch in geographic scopes (e.g., Sana'a vs. Aden).
  - **historical conflict:** Mismatch in applicability periods.
  - **evidence conflict:** Mismatch in supporting source confidence or quality levels.
  - **scope conflict:** Dispute community or case type mismatches.
  - **logical conflict:** Basic structural contradiction.
- **Review Trigger:** Preserves all pairwise conflicting rules, conclusions, sources, and confidences, while raising a `HUMAN_REVIEW_REQUIRED` resolution directive.

### 3. Explanation Engine & Hierarchical Tracing
Located in `explanation.py`, the `ExplanationEngine` generates natural-language and machine-readable traces structured in a strict hierarchy:
```
INPUT FACTS
    ↓
MATCHED RULES
    ↓
DERIVED FACTS
    ↓
CONFLICT CHECK
    ↓
SAFETY CHECK
    ↓
FINAL RECOMMENDATION
```
Tracks exactly what facts were used, which rules fired, which were rejected, connected geographical/historical scopes, confidence levels, and unresolved assumptions.

### 4. Recommendation Composer
Located in `composer.py`, the `RecommendationComposer` orchestrates the complete consultation execution, generating a structured technical `Recommendation` object containing:
- `recommendation_id`: Unique trace ID.
- `recommendation_type`: Categorized outcome value.
- `confidence`: Bounded compound confidence.
- `supporting_rules` / `supporting_sources`: Fully traceable lineage.
- `blocked_by`: Reason code (e.g., `CONFLICT`, `SAFETY_ENGINE`, `INSUFFICIENT_CONFIDENCE`).
- `safety_status`: Resulting safety level.
- `review_required`: True if review is triggered.

### 5. Human Review Workflow
Triggers when confidence is insufficient, conflicts exist, or safety unconfirmed. Returns detailed human-review metadata outlining:
- Unresolved issues
- Missing facts
- Conflicting evidence
- Required documentation (e.g. source registers, safety checklists)

---

## How to Run Engine Tests
All tests are implemented in `al-sheikh/tests/expert_system/` and run offline without remote dependencies.

To execute the entire test suite including Phase 2C final tests:
```bash
PYTHONPATH=al-sheikh/backend python -m pytest al-sheikh/tests/expert_system
```
