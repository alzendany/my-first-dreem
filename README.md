<<<<<<< HEAD
# my-first-dreem
=======
# AL-SHEIKH (الشيخ)

AL-SHEIKH (الشيخ) is an offline-first, Arabic-first (RTL) Expert Decision Support System (EDSS) designed for dispute mediation, reconciliation, and community dispute-resolution preparation.

## Important Disclaimer

- **NOT a Replacement**: AL-SHEIKH is **NOT** a replacement for a Sheikh, judge, lawyer, religious authority, arbitrator, or human mediator.
- **No Guarantee of Success**: The system is designed solely to support and prepare parties for mediation; it does **not** guarantee mediation success.
- **Local Expert Assistance Only**: The system operates as an expert assistant tool, and must clearly communicate to users that it has no real judicial, arbitral, or religious authority.

## Core Design & Principles

1. **Offline-First & Local Operation**: Designed to operate entirely locally within a secure environment, without requiring remote internet connections, APIs, cloud databases, or remote authentication.
2. **Arabic-First Responsive Layout**: Features a premium Arabic-first responsive RTL layout to ensure accessibility and cultural relevance.
3. **Safety Engine**: Includes a deterministic Safety Engine to detect immediate danger (violence, weapons, coercion, revenge) and prevent recommendations that escalate conflict.
4. **Deterministic Reasoning Layer**: The core reasoning is fully traceable and deterministic, implemented in Python (FastAPI, SQLite, SQLAlchemy, Pydantic). No business rules or authorities reside in the LLM or React front-end.
5. **Rigorous Knowledge Attribution**: The system uses versioned knowledge structures (e.g. KB-1.0.0) with detailed metadata on sources, verification status, and geographical scopes. Conflicting opinions are exposed openly, rather than resolved silently.
6. **No Fabricated Tribal Customs**: The system enforces a strict policy against fictional or fabricated customs, citations, historical claims, or scholarly sources.

## Getting Started

See the [Development Documentation](al-sheikh/docs/development.md) for instructions on setting up and running the system.
>>>>>>> origin/jules-13414418200772981832-4ca31bfd
