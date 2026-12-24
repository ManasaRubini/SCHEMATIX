from pathlib import Path

SAMPLE_ROOT = Path(__file__).resolve().parents[2] / "sample_projects"


def _seed_sample_project(client, email="graph@example.com"):
    reg = client.post(
        "/api/auth/register",
        json={"full_name": "Graph Tester", "email": email, "password": "StrongPassword123!"},
    )
    assert reg.status_code == 201
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
    proj = client.post(
        "/api/projects",
        json={"name": "University Graph", "database_type": "postgresql", "programming_language": "mixed"},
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


def test_build_dependency_graph_and_persists_counts(client):
    headers, pid = _seed_sample_project(client)

    build_resp = client.post(f"/api/projects/{pid}/dependencies/build", headers=headers)
    assert build_resp.status_code == 200, build_resp.text
    graph = build_resp.json()
    stats = graph["stats"]

    assert stats["tables"] == 5
    assert stats["files"] == 2
    assert stats["functions"] >= 5
    assert stats["queries"] >= 5
    assert stats["confirmed_edges"] > 0
    assert stats["uncertain_edges"] > 0  # dynamic f-string query edges

    # Project detail reflects persisted dependency_count
    proj_resp = client.get(f"/api/projects/{pid}", headers=headers)
    assert proj_resp.status_code == 200
    assert proj_resp.json()["dependency_count"] == stats["total_edges"]


def test_bfs_and_dfs_dependency_trace_for_column_and_table(client):
    headers, pid = _seed_sample_project(client, email="trace@example.com")
    client.post(f"/api/projects/{pid}/dependencies/build", headers=headers)

    # Trace students.student_name using BFS
    bfs_resp = client.get(
        f"/api/projects/{pid}/dependencies/trace",
        params={"node_id": "col:students.student_name", "algorithm": "bfs"},
        headers=headers,
    )
    assert bfs_resp.status_code == 200, bfs_resp.text
    bfs = bfs_resp.json()
    assert bfs["algorithm"] == "bfs"
    assert len(bfs["direct_dependents"]) >= 1
    assert len(bfs["indirect_dependents"]) >= 1

    all_labels = {item["label"] for item in bfs["direct_dependents"] + bfs["indirect_dependents"]}
    assert "StudentRepository.update_student_name" in all_labels
    assert "student_service.py" in all_labels

    # Trace attendance table using DFS
    dfs_resp = client.get(
        f"/api/projects/{pid}/dependencies/trace",
        params={"node_id": "table:attendance", "algorithm": "dfs"},
        headers=headers,
    )
    assert dfs_resp.status_code == 200, dfs_resp.text
    dfs = dfs_resp.json()
    assert dfs["algorithm"] == "dfs"
    assert len(dfs["paths"]) >= 1
    dfs_labels = {item["label"] for item in dfs["direct_dependents"] + dfs["indirect_dependents"]}
    assert "EnrollmentRepository.recordAttendance" in dfs_labels
    assert "StudentRepository.delete_attendance_record" in dfs_labels

    # Missing node returns 404
    missing = client.get(
        f"/api/projects/{pid}/dependencies/trace",
        params={"node_id": "table:does_not_exist"},
        headers=headers,
    )
    assert missing.status_code == 404


def test_dependency_graph_cross_user_isolation(client):
    headers_a, pid = _seed_sample_project(client, email="graph_a@example.com")
    reg_b = client.post(
        "/api/auth/register",
        json={"full_name": "Other User", "email": "graph_b@example.com", "password": "StrongPassword123!"},
    )
    headers_b = {"Authorization": f"Bearer {reg_b.json()['access_token']}"}

    assert client.post(f"/api/projects/{pid}/dependencies/build", headers=headers_b).status_code == 404
    assert client.get(f"/api/projects/{pid}/dependencies", headers=headers_b).status_code == 404
    assert client.get(
        f"/api/projects/{pid}/dependencies/trace",
        params={"node_id": "table:students"},
        headers=headers_b,
    ).status_code == 404
    assert client.get(f"/api/projects/{pid}/dependencies", headers=headers_a).status_code == 200
