from pathlib import Path

SAMPLE_ROOT = Path(__file__).resolve().parents[2] / "sample_projects"


def _seed_analyzed_project(client, email="phase5@example.com"):
    reg = client.post(
        "/api/auth/register",
        json={"full_name": "AI Tester", "email": email, "password": "StrongPassword123!"},
    )
    assert reg.status_code == 201
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
    proj = client.post(
        "/api/projects",
        json={"name": "AI Portal", "database_type": "postgresql", "programming_language": "mixed"},
        headers=headers,
    )
    assert proj.status_code == 201
    pid = proj.json()["id"]

    sql_bytes = (SAMPLE_ROOT / "sql_schemas" / "university_portal.sql").read_bytes()
    py_bytes = (SAMPLE_ROOT / "python_sample" / "student_service.py").read_bytes()
    java_bytes = (SAMPLE_ROOT / "java_sample" / "EnrollmentRepository.java").read_bytes()

    assert client.post(
        f"/api/projects/{pid}/upload/schema",
        files={"file": ("university_portal.sql", sql_bytes, "application/sql")},
        headers=headers,
    ).status_code == 201
    assert client.post(
        f"/api/projects/{pid}/upload/source",
        files={"file": ("student_service.py", py_bytes, "text/x-python")},
        headers=headers,
    ).status_code == 201
    assert client.post(
        f"/api/projects/{pid}/upload/source",
        files={"file": ("EnrollmentRepository.java", java_bytes, "text/x-java-source")},
        headers=headers,
    ).status_code == 201

    analysis = client.post(
        f"/api/projects/{pid}/migration/analyze",
        json={
            "change_type": "rename_column",
            "target_table": "students",
            "target_column": "student_name",
            "proposed_spec": {"new_column_name": "full_name"},
        },
        headers=headers,
    )
    assert analysis.status_code == 201
    return headers, pid, analysis.json()["id"]


def test_rag_indexing_and_langgraph_5_agent_workflow(client):
    headers, pid, aid = _seed_analyzed_project(client)

    idx = client.post(f"/api/projects/{pid}/rag/index", headers=headers)
    assert idx.status_code == 200, idx.text
    assert idx.json()["total_chunks"] >= 10

    status_resp = client.get(f"/api/projects/{pid}/rag/status", headers=headers)
    assert status_resp.status_code == 200
    assert status_resp.json()["indexed_chunks"] == idx.json()["total_chunks"]
    assert status_resp.json()["llm_status"]["external_ai_enabled"] is False

    # Execute 5-agent LangGraph workflow
    rec_resp = client.post(
        f"/api/projects/{pid}/recommendations",
        json={"analysis_id": aid},
        headers=headers,
    )
    assert rec_resp.status_code == 200, rec_resp.text
    body = rec_resp.json()
    assert body["agent_trace"] == [
        "Schema Analysis Agent",
        "Dependency Analysis Agent",
        "Risk Assessment Agent",
        "Recommendation Agent",
        "Regression Test Agent",
    ]
    assert len(body["verified_findings"]) >= 2
    assert len(body["uncertain_findings"]) >= 1
    assert len(body["recommendations"]) >= 2
    assert len(body["regression_tests"]) >= 2
    assert len(body["retrieved_sources"]) >= 1

    # Persisted GET /recommendations returns saved records
    listed = client.get(f"/api/projects/{pid}/recommendations", headers=headers)
    assert listed.status_code == 200
    assert len(listed.json()["recommendations"]) == len(body["recommendations"])
    assert len(listed.json()["regression_tests"]) == len(body["regression_tests"])


def test_ask_schematix_grounded_and_insufficient_context(client):
    headers, pid, _aid = _seed_analyzed_project(client, email="ask@example.com")

    ask = client.post(
        f"/api/projects/{pid}/ai/ask",
        json={"question": "Why is renaming student_name high risk and suggest a safer approach?"},
        headers=headers,
    )
    assert ask.status_code == 200, ask.text
    body = ask.json()
    assert body["grounded"] is True
    assert len(body["sources"]) >= 1
    assert "student_name" in body["answer"].lower() or "students" in body["answer"].lower()

    # Empty project honestly states insufficient context
    empty_proj = client.post("/api/projects", json={"name": "Empty Project"}, headers=headers).json()
    empty_ask = client.post(
        f"/api/projects/{empty_proj['id']}/ai/ask",
        json={"question": "Which functions depend on orders?"},
        headers=headers,
    )
    assert empty_ask.status_code == 200
    assert empty_ask.json()["grounded"] is False
    assert "insufficient" in empty_ask.json()["answer"].lower()
