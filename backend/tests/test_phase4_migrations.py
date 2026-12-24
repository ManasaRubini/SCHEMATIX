from pathlib import Path

SAMPLE_ROOT = Path(__file__).resolve().parents[2] / "sample_projects"


def _seed_project(client, email="phase4@example.com"):
    reg = client.post(
        "/api/auth/register",
        json={"full_name": "Risk Analyst", "email": email, "password": "StrongPassword123!"},
    )
    assert reg.status_code == 201
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
    proj = client.post(
        "/api/projects",
        json={"name": "Portal Migration", "database_type": "postgresql", "programming_language": "mixed"},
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
    return headers, pid


def test_rename_column_detects_confirmed_and_uncertain_findings(client):
    headers, pid = _seed_project(client)

    resp = client.post(
        f"/api/projects/{pid}/migration/analyze",
        json={
            "change_type": "rename_column",
            "target_table": "students",
            "target_column": "student_name",
            "proposed_spec": {"new_column_name": "full_name"},
        },
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["overall_risk_level"] in ("HIGH", "CRITICAL")
    assert body["confirmed_findings_count"] >= 2
    assert body["uncertain_findings_count"] >= 1
    assert "ALTER TABLE students RENAME COLUMN student_name TO full_name;" in body["proposed_ddl"]

    # Dashboard summary updates with real DB analysis counts!
    dash = client.get("/api/dashboard/summary", headers=headers).json()
    assert dash["total_schema_analyses"] == 1
    assert dash["high_risk_changes"] + dash["critical_risk_changes"] == 1

    # Risk Assessment Center reflects findings
    risks = client.get(f"/api/projects/{pid}/risks", headers=headers).json()
    assert risks["total_findings"] >= 2

    # History & delete work
    hist = client.get(f"/api/projects/{pid}/migration/history", headers=headers).json()
    assert len(hist) == 1
    assert client.delete(f"/api/projects/{pid}/migration/{body['id']}", headers=headers).status_code == 200


def test_delete_table_is_critical_and_add_nullable_column_is_low(client):
    headers, pid = _seed_project(client, email="crit_low@example.com")

    drop_resp = client.post(
        f"/api/projects/{pid}/migration/analyze",
        json={"change_type": "delete_table", "target_table": "attendance"},
        headers=headers,
    )
    assert drop_resp.status_code == 201
    assert drop_resp.json()["overall_risk_level"] == "CRITICAL"
    assert drop_resp.json()["readiness_status"] == "Blocked by Critical Findings"

    add_resp = client.post(
        f"/api/projects/{pid}/migration/analyze",
        json={
            "change_type": "add_column",
            "target_table": "courses",
            "proposed_spec": {"new_column_name": "syllabus_url", "data_type": "TEXT", "is_nullable": True},
        },
        headers=headers,
    )
    assert add_resp.status_code == 201
    assert add_resp.json()["overall_risk_level"] == "LOW"


def test_what_if_simulation_and_validation(client):
    headers, pid = _seed_project(client, email="whatif@example.com")

    sim = client.post(
        f"/api/projects/{pid}/migration/simulate",
        json={
            "scenarios": [
                {
                    "change_type": "rename_column",
                    "target_table": "students",
                    "target_column": "student_name",
                    "proposed_spec": {"new_column_name": "full_name"},
                },
                {
                    "change_type": "delete_table",
                    "target_table": "attendance",
                },
                {
                    "change_type": "add_column",
                    "target_table": "students",
                    "proposed_spec": {"new_column_name": "phone_number", "data_type": "VARCHAR(20)", "is_nullable": True},
                },
            ]
        },
        headers=headers,
    )
    assert sim.status_code == 200, sim.text
    results = sim.json()["results"]
    assert len(results) == 3
    assert results[1]["overall_risk_level"] == "CRITICAL"

    # Validation rejects missing column
    invalid = client.post(
        f"/api/projects/{pid}/migration/analyze",
        json={
            "change_type": "delete_column",
            "target_table": "students",
            "target_column": "nonexistent_col",
        },
        headers=headers,
    )
    assert invalid.status_code == 400
