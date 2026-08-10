# AGENTS.md

Instructions and guidelines for AI developers/agents working on the AL-SHEIKH (الشيخ) codebase.

## Core Rules & Conventions

1. **Deterministic Business Logic**:
   - The core decision-making and logic MUST reside entirely in Python backend services, not in React or an LLM.
   - Do NOT use `eval()`, `exec()`, or allow arbitrary code execution from database or knowledge files.
   - Database queries must always use parameterized SQL or SQLAlchemy ORM to prevent SQL injection.

2. **Offline-First Constraints**:
   - The application must operate completely locally (VS Code sandbox/environment).
   - No external APIs, remote databases, cloud authentication, or remote LLM calls are permitted.

3. **Arabic-First Responsive Layout**:
   - The frontend uses React, TypeScript, Vite, Tailwind CSS, and Radix UI.
   - Always implement RTL layouts, proper fonts (e.g., Cairo), and Arabic phrasing first.

4. **Safety Enforcement**:
   - Every recommendation or input flow must be analyzed by a local, deterministic Safety Engine.
   - Any trace of immediate danger, violence, weapons, coercion, or revenge must trigger immediate escalation mitigation or prevention of conflict-escalating suggestions.

5. **Disclaimers & Role Limits**:
   - The system must explicitly and clearly show disclaimers that it is an expert assistant and NOT a real sheikh, judge, arbitrator, lawyer, or religious authority.

6. **Knowledge Base Integrity**:
   - No fabricated Yemeni tribal customs, fake scholars, fake books, or fake citations.
   - Any conflicting source information must be exposed to the user instead of being silently resolved.
