# Expert Inference Engine (Phase 2A) Documentation

This document explains the design, components, and usage of the deterministic, offline-first expert inference engine implemented in Phase 2A.

## Table of Contents
1. [Core Design Principles](#core-design-principles)
2. [Fact Model](#fact-model)
3. [Rule Model & Operators](#rule-model--operators)
4. [Forward Chaining Chainer](#forward-chaining-chainer)
5. [Backward Chaining Foundation](#backward-chaining-foundation)
6. [Safety Interceptor](#safety-interceptor)
7. [Conflict Detection](#conflict-detection)
8. [Explanation Trace & Confidence](#explanation-trace--confidence)
9. [How to Run Engine Tests](#how-to-run-engine-tests)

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

## Forward Chaining Chainer
Forward chaining starts with the initial set of facts, iteratively fires matching active rules, and appends derived conclusions.
- **Infinite Loop Protection:** An iteration threshold (`max_iterations`, default `50`) halts execution if cyclic rules exist.
- **Deterministic Evaluation Order:** Rules are sorted descending by `priority`, and then alphabetically by `rule_id`.
- **Immutability:** The engine never mutates the original list of input facts.

---

## Backward Chaining Foundation
The backward engine searches from a targeted target goal (e.g., `resolution`) to determine:
1. Which rules are capable of generating that goal.
2. Which preconditions are already satisfied by known facts.
3. Which preconditions are missing.
4. What questions/facts need to be requested from the user.

This enables goal-directed questionnaires in the user interface.

---

## Safety Interceptor
Implemented in `backend/app/expert_system/safety.py`, the safety engine intercepts dangerous situations independently.
It triggers if any of these facts are present:
- `danger_level` (set to `LIFE_THREAT`, `CRIMINAL`, `RISK_OF_COERCION`)
- `weapon_present` (True or positive string)
- `immediate_threat` (True)
- `coercion_detected` (True)

### Actions Taken:
- Halt normal recommendation generation immediately.
- Return a safety state (`SAFETY_HALT`).
- Preserve the original facts.
- Generate a generic de-escalation/safety directive instructing the mediator to suspend reconciliation and refer parties to competent formal authorities.
- **Strict Prohibition:** The system will never recommend or offer instructions for violence, intimidation, retaliation, revenge, or armed mobilization.

---

## Conflict Detection
If multiple rules fire and generate incompatible values for the same fact key, the engine:
- Flags the conflict (`CONFLICT_DETECTED`).
- Preserves both rules, their explanations, and their source references.
- Deletes the conflicting key from the clean `derived_facts` map to prevent cascade corruption.
- Returns a structured conflict list for reviewer review.

---

## Explanation Trace & Confidence
Each fired rule constructs an `ExplanationTrace` containing:
- Snapshot of available facts.
- The rule ID and explanation.
- Specific conditions that matched.
- Generated conclusions and associated source references.
- Combined path confidence.

### Confidence Formula:
- For simple preconditions, confidence is the fact's confidence.
- For nested `all` preconditions, confidence is the minimum of sub-conds.
- For nested `any` preconditions, confidence is the maximum of matched sub-conds.
- Path confidence is `precondition_confidence * conclusion.confidence`.

---

## How to Run Engine Tests
All tests are implemented in `al-sheikh/tests/expert_system/test_engine.py` and run offline without remote dependencies.

To execute the test suite:
```bash
PYTHONPATH=al-sheikh/backend python -m pytest
```
