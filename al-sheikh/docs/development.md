# Development Documentation - AL-SHEIKH (الشيخ)

This document contains guidelines for setting up and running the AL-SHEIKH system.

## Project Structure

- `al-sheikh/backend/`: FastAPI application code.
- `al-sheikh/frontend/`: React + TypeScript frontend code.
- `al-sheikh/knowledge/`: Versioned JSON schemas and knowledge-base sources.
- `al-sheikh/data/`: Backups and local sqlite database storage.
- `al-sheikh/scripts/`: Utility scripts for database migration, schema validation, and deployment.
- `al-sheikh/tests/`: Integration, frontend, and backend unit tests.

## Backend Setup & Run

### Prerequisites
- Python 3.8+

### Installation
1. Navigate to the backend directory:
   ```bash
   cd al-sheikh/backend
   ```
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

### Running the application
Run the FastAPI development server:
```bash
uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

### Health Check
Once running, verify the backend is up by calling:
```bash
curl http://127.0.0.1:8000/api/v1/health
```
Expected response:
```json
{
  "status": "ok",
  "application": "AL-SHEIKH"
}
```
