# SchemaTix

**Intelligent Database Migration Impact Analysis Platform**  
*Predict the Impact. Protect the Code.*

SchemaTix helps developers identify potential application failures before implementing database schema changes by combining deterministic SQLGlot, Python AST, and Tree-sitter analysis, interactive dependency graphs, rule-based risk assessment, RAG-grounded AI recommendations, and isolated regression testing.

> **Safety Notice:** SchemaTix never modifies production databases and never executes untrusted uploaded application code on the host system.

## Status

- **Phase 1 (Complete):** Project structure, FastAPI backend foundation, PostgreSQL relational schema & Alembic migrations, JWT + Argon2id auth with server-side logout revocation, project CRUD & ownership isolation, live dashboard summary, and React + Tailwind dark-mode-default UI (Electric Blue / Purple / Cyan).
- **Phase 2 (Complete):** Landing Page with interactive sample migration demo, PostgreSQL SQLGlot schema parser, Python AST & Tree-sitter Python/Java source analyzer, safe ZIP extraction (zip-slip/size/count protection), dynamic SQL `Needs Manual Review` detection, Schema Explorer UI, Source Code Analyzer UI (VS Code-inspired viewer + dependency highlighting), project metadata extensions (`programming_language`, `application_type`, `health_status`, duplicate config), and realistic sample fixtures under `sample_projects/`.
- **Phases 3–8 (Next):** NetworkX + React Flow Interactive Dependency Graph, Migration Impact Analyzer (What-If Simulator) & Risk Assessment Center, pgvector RAG & LangGraph agents (`Ask SchemaTix`), Automated Regression Testing in isolated Docker PostgreSQL, ReportLab PDF/JSON reports, and full Analysis History comparison.

## Quick Start

### Docker Compose
```bash
cp .env.example .env
docker compose up --build
```
- Frontend: http://localhost:5173
- Backend API & Swagger Docs: http://localhost:8000/docs

### Local Development
Backend:
```powershell
cd backend
.\.venv\Scripts\Activate.ps1
alembic upgrade head
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Frontend:
```powershell
cd frontend
npm install
npm run dev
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

# Frontend (Vitest + production build)
cd frontend
npm test
npm run build
```
