from pathlib import Path

SAMPLE_ROOT = Path(__file__).resolve().parents[2] / "sample_projects"


def _seed_full_project(client, email="phase7@example.com"):
    reg = client.post(
        "/api/auth/register",
        json={"full_name": "QA Lead", "email": email, "password": "StrongPassword123!"},
    )
    assert reg.status_code == 201
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
    proj = client.post(
        "/api/projects",
        json={"name": "Full Pipeline App", "database_type": "postgresql", "programming_language": "mixed"},
        headers=headers,
    )
    assert proj.status_code == 201
    pid = proj.json()["id"]

    sql_bytes = (SAMPLE_ROOT / "sql_schemas" / "university_portal.sql").read_bytes()
    py_bytes = (SAMPLE_ROOT / "python_sample" / "student_service.py").read_bytes()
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


def test_regression_test_recommendations_checklist_and_execution(client):
    headers, pid, _aid = _seed_full_project(client)

    rec = client.post(f"/api/projects/{pid}/tests/recommend", headers=headers)
    assert rec.status_code == 200, rec.text
    items = rec.json()["items"]
    assert len(items) >= 3

    # Manual checklist update is clearly marked manual_*
    test_id = items[0]["id"]
    upd = client.put(
        f"/api/projects/{pid}/tests/recommendations/{test_id}",
        json={"status": "manual_passed"},
        headers=headers,
    )
    assert upd.status_code == 200
    assert upd.json()["source_status"] == "manual_passed"

    # Execute safe isolated tests
    exec_resp = client.post(f"/api/projects/{pid}/tests/execute", json={}, headers=headers)
    assert exec_resp.status_code == 200, exec_resp.text
    assert len(exec_resp.json()["results"]) >= 3

    # Persisted GET /tests/results
    res_list = client.get(f"/api/projects/{pid}/tests/results", headers=headers)
    assert res_list.status_code == 200
    assert len(res_list.json()["results"]) >= 3


def test_report_generation_json_and_pdf_downloads(client):
    headers, pid, aid = _seed_full_project(client, email="reports@example.com")

    # Run AI recommendations + tests first so report includes everything
    assert client.post(f"/api/projects/{pid}/recommendations", json={"analysis_id": aid}, headers=headers).status_code == 200
    assert client.post(f"/api/projects/{pid}/tests/execute", json={}, headers=headers).status_code == 200

    gen = client.post(
        f"/api/projects/{pid}/reports/generate",
        json={"analysis_id": aid},
        headers=headers,
    )
    assert gen.status_code == 200, gen.text
    report = gen.json()
    assert report["has_pdf"] is True

    # JSON download
    j_resp = client.get(f"/api/projects/{pid}/reports/{report['id']}/json", headers=headers)
    assert j_resp.status_code == 200
    j_data = j_resp.json()
    assert j_data["project"]["name"] == "Full Pipeline App"
    assert len(j_data["analysis_limitations"]) >= 2

    # Real ReportLab PDF download
    p_resp = client.get(f"/api/projects/{pid}/reports/{report['id']}/pdf", headers=headers)
    assert p_resp.status_code == 200
    assert p_resp.headers["content-type"] == "application/pdf"
    assert p_resp.content.startswith(b"%PDF-")

    # Cross-user download blocked
    reg_b = client.post(
        "/api/auth/register",
        json={"full_name": "Other", "email": "other_rep@example.com", "password": "StrongPassword123!"},
    )
    hb = {"Authorization": f"Bearer {reg_b.json()['access_token']}"}
    assert client.get(f"/api/projects/{pid}/reports/{report['id']}/pdf", headers=hb).status_code == 404
