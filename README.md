# SchemaTix

**Intelligent Database Migration Impact Analysis Platform**  
*Predict the Impact. Protect the Code.*

SchemaTix helps developers identify potential application failures before implementing database schema changes by combining deterministic SQLGlot, Python AST, and Tree-sitter analysis, NetworkX dependency graphs, explainable rule-based risk assessment, RAG + 5-agent LangGraph recommendations, isolated Docker regression testing, and ReportLab PDF/JSON reporting.

> **Safety Notice:** SchemaTix never modifies production databases and never executes untrusted uploaded application code on the host system.

## Tech Stack
- **Frontend:** Flutter (Web & Windows), Material 3 (Dark mode default — Electric Blue, Purple, Cyan), `dio`, `provider`, `file_picker`, `shared_preferences`, `google_fonts`
- **Backend:** Python 3.13, FastAPI, Uvicorn, Pydantic v2, SQLAlchemy 2.0, Alembic, Argon2id, PyJWT, SlowAPI
- **Database:** PostgreSQL (+ `pgvector` ready for semantic embeddings)
- **Analyzers & Graph:** SQLGlot, Python AST, Tree-sitter (Python & Java), NetworkX (BFS/DFS)
- **RAG & Agentic AI:** Local 384-d hashed embedder (optional `sentence-transformers`), `langgraph` 5-agent StateGraph, privacy-gated optional LLM (`ALLOW_EXTERNAL_AI=false` default)
- **Testing & Reporting:** Ephemeral Docker PostgreSQL runner (with honest static fallback if Docker daemon is stopped), ReportLab PDF & JSON export

## All 12 Functional Modules (Phases 1–8 Complete)
1. **Landing Page** with interactive sample migration demo
2. **Authentication** (Register, Login, server-side JWT Logout revocation, Argon2id)
3. **Dashboard** (live DB KPIs, risk distribution bars, recent projects, quick actions)
4. **My Projects** (CRUD, search, sort, duplicate config, health status)
5. **Schema Explorer** (PostgreSQL `.sql` upload, SQLGlot parser, PK/FK/indexes, FK highlight, raw SQL)
6. **Source Analyzer** (`.py`/`.java`/`.sql`/`.zip` upload, zip-slip protection, line viewer, column highlighting, dynamic SQL flags)
7. **Dependency Graph** (NetworkX BFS/DFS traversal, draggable Flutter canvas, zoom/pan, confirmed vs. uncertain edges, Impact Path Explorer)
8. **Migration Analyzer & What-If Simulator** (10 schema change types, DDL preview, multi-scenario comparison)
9. **Risk Assessment Center** (explainable rule-based severity cards, filters, expandable evidence panels)
10. **AI Assistant & `Ask SchemaTix`** (RAG indexing/retrieval, 5-agent LangGraph pipeline, grounded Q&A with citations, Copy buttons)
11. **Regression Tests** (generated candidates, manual checklist clearly separated from automated runs, isolated Docker PG runner)
12. **Impact Reports & Analysis History** (ReportLab PDF + JSON export, searchable history, side-by-side comparison, delete)

## Quick Start

### 1. Backend
Copy `.env.example` to `.env`, configure PostgreSQL credentials (or run with local SQLite for quick testing), then:
```powershell
cd backend
.\.venv\Scripts\alembic.exe upgrade head
.\.venv\Scripts\uvicorn.exe app.main:app --reload --host 127.0.0.1 --port 8000
```
API Docs: http://127.0.0.1:8000/docs

### 2. Frontend (Flutter)
```powershell
cd flutter_app
flutter pub get
flutter run -d chrome
# Or native Windows desktop:
# flutter run -d windows
```

## Sample Fixtures
- `sample_projects/sql_schemas/university_portal.sql`
- `sample_projects/python_sample/student_service.py`
- `sample_projects/java_sample/EnrollmentRepository.java`

## Automated Tests
```powershell
# Backend (21 Pytest tests across Phases 1–8)
cd backend
.\.venv\Scripts\pytest.exe -v

# Frontend (Flutter analyze, test & web build)
cd flutter_app
flutter analyze
flutter test
flutter build web
```
