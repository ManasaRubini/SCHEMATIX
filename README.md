# SchemaTix

**Intelligent Database Migration Impact Analysis Platform**  
*Predict the Impact. Protect the Code.*

SchemaTix helps developers identify potential application failures before implementing database schema changes by combining deterministic SQLGlot, Python AST, and Tree-sitter analysis, interactive dependency graphs, rule-based risk assessment, RAG-grounded AI recommendations, and isolated regression testing.

> **Safety Notice:** SchemaTix never modifies production databases and never executes untrusted uploaded application code on the host system.

## Tech Stack
- **Frontend:** Flutter (Web & Windows), Material 3 (Dark mode default — Electric Blue, Purple, Cyan), `dio`, `provider`, `file_picker`, `shared_preferences`, `google_fonts`
- **Backend:** Python 3.13, FastAPI, Uvicorn, Pydantic v2, SQLAlchemy 2.0, Alembic, Argon2id, PyJWT, SlowAPI
- **Database:** PostgreSQL (+ `pgvector` ready for Phase 5)
- **Analyzers:** SQLGlot, Python AST, Tree-sitter (Python & Java)

## Status
- **Phase 1 (Complete):** Project structure, FastAPI backend foundation, PostgreSQL relational schema & Alembic migrations, JWT + Argon2id auth with server-side logout revocation, project CRUD & ownership isolation, live dashboard summary, and Flutter Material 3 UI.
- **Phase 2 (Complete):** Landing Page with interactive sample migration demo, PostgreSQL SQLGlot schema parser, Python AST & Tree-sitter Python/Java source analyzer, safe ZIP extraction (zip-slip/size/count protection), dynamic SQL `Needs Manual Review` detection, Schema Explorer UI, Source Code Analyzer UI, project metadata extensions (`programming_language`, `application_type`, `health_status`, duplicate config), and realistic sample fixtures under `sample_projects/`.
- **Phases 3–8 (Next):** NetworkX + interactive Flutter Dependency Graph, Migration Impact Analyzer (What-If Simulator) & Risk Assessment Center, pgvector RAG & LangGraph agents (`Ask SchemaTix`), Automated Regression Testing in isolated Docker PostgreSQL, ReportLab PDF/JSON reports, and full Analysis History comparison.

## Quick Start

### 1. Backend (PostgreSQL via Docker Compose or Local)
```powershell
copy .env.example .env
# Option A: Start PostgreSQL (+ pgvector) and FastAPI with Docker Compose
docker compose up --build

# Option B: Run FastAPI locally
cd backend
.\.venv\Scripts\uvicorn.exe app.main:app --reload --host 127.0.0.1 --port 8000
```
API Docs: http://127.0.0.1:8000/docs

### 2. Frontend (Flutter)
```powershell
cd flutter_app
flutter pub get
flutter run -d chrome
# Or run as a native Windows desktop app:
# flutter run -d windows
```
Override the backend URL if needed:
```powershell
flutter run -d chrome --dart-define=API_URL=http://127.0.0.1:8000/api
```

## Sample Fixtures
- `sample_projects/sql_schemas/university_portal.sql` — PostgreSQL schema (`departments`, `students`, `courses`, `enrollments`, `attendance`)
- `sample_projects/python_sample/student_service.py` — Static + dynamic Python SQL repository
- `sample_projects/java_sample/EnrollmentRepository.java` — Java JDBC repository with concatenated SQL

## Testing
```powershell
# Backend (Pytest + HTTPX)
cd backend
.\.venv\Scripts\pytest.exe -v

# Frontend (Flutter)
cd flutter_app
flutter analyze
flutter test
flutter build web
```
