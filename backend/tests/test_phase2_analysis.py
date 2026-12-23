import io
import zipfile
from pathlib import Path

SAMPLE_ROOT = Path(__file__).resolve().parents[2] / "sample_projects"


def _setup_user_and_project(client, email="phase2@example.com"):
    reg = client.post(
        "/api/auth/register",
        json={
            "full_name": "Phase Two Dev",
            "email": email,
            "password": "StrongPassword123!",
        },
    )
    assert reg.status_code == 201, reg.text
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
    proj = client.post(
        "/api/projects",
        json={
            "name": "University Portal",
            "description": "PostgreSQL + Python + Java sample",
            "database_type": "postgresql",
            "programming_language": "mixed",
            "application_type": "backend_api",
        },
        headers=headers,
    )
    assert proj.status_code == 201, proj.text
    return headers, proj.json()


def test_schema_upload_and_sqlglot_parsing(client):
    headers, project = _setup_user_and_project(client)
    sql_bytes = (SAMPLE_ROOT / "sql_schemas" / "university_portal.sql").read_bytes()

    resp = client.post(
        f"/api/projects/{project['id']}/upload/schema",
        files={"file": ("university_portal.sql", sql_bytes, "application/sql")},
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    schema = body["schema_data"]
    assert schema["version_number"] == 1

    table_names = {t["table_name"] for t in schema["tables"]}
    assert {"departments", "students", "courses", "enrollments", "attendance"} == table_names

    students = next(t for t in schema["tables"] if t["table_name"] == "students")
    cols = {c["column_name"]: c for c in students["columns"]}
    assert cols["student_id"]["is_primary_key"] is True
    assert cols["student_name"]["is_nullable"] is False
    assert cols["email"]["is_unique"] is True
    assert cols["department_id"]["foreign_key_ref"] == "departments.department_id"
    assert any(idx["index_name"] == "idx_students_department" for idx in students["indexes"])

    # Verify foreign key relationships extracted
    rel_pairs = {(r["source_table"], r["target_table"]) for r in schema["relationships"]}
    assert ("students", "departments") in rel_pairs
    assert ("enrollments", "students") in rel_pairs
    assert ("attendance", "enrollments") in rel_pairs

    # GET /schema returns the parsed version
    get_resp = client.get(f"/api/projects/{project['id']}/schema", headers=headers)
    assert get_resp.status_code == 200
    assert len(get_resp.json()["tables"]) == 5


def test_schema_upload_rejects_invalid_extension_and_handles_unsupported_sql(client):
    headers, project = _setup_user_and_project(client, email="schema_edge@example.com")

    bad = client.post(
        f"/api/projects/{project['id']}/upload/schema",
        files={"file": ("notes.txt", b"SELECT 1;", "text/plain")},
        headers=headers,
    )
    assert bad.status_code == 400

    mixed_sql = b"""
    CREATE TABLE items (
        id INT PRIMARY KEY,
        title VARCHAR(100) NOT NULL
    );
    VACUUM FULL items;
    """
    ok = client.post(
        f"/api/projects/{project['id']}/upload/schema",
        files={"file": ("mixed.sql", mixed_sql, "application/sql")},
        headers=headers,
    )
    assert ok.status_code == 201, ok.text
    assert len(ok.json()["schema_data"]["tables"]) == 1
    assert len(ok.json()["warnings"]) >= 1


def test_source_upload_python_and_java_and_dynamic_sql_detection(client):
    headers, project = _setup_user_and_project(client, email="source@example.com")

    py_bytes = (SAMPLE_ROOT / "python_sample" / "student_service.py").read_bytes()
    java_bytes = (SAMPLE_ROOT / "java_sample" / "EnrollmentRepository.java").read_bytes()

    py_resp = client.post(
        f"/api/projects/{project['id']}/upload/source",
        files={"file": ("student_service.py", py_bytes, "text/x-python")},
        headers=headers,
    )
    assert py_resp.status_code == 201, py_resp.text
    assert py_resp.json()["extracted_components_count"] >= 4
    assert py_resp.json()["extracted_queries_count"] >= 4

    java_resp = client.post(
        f"/api/projects/{project['id']}/upload/source",
        files={"file": ("EnrollmentRepository.java", java_bytes, "text/x-java-source")},
        headers=headers,
    )
    assert java_resp.status_code == 201, java_resp.text
    assert java_resp.json()["extracted_components_count"] >= 2
    assert java_resp.json()["extracted_queries_count"] >= 2

    src = client.get(f"/api/projects/{project['id']}/source", headers=headers)
    assert src.status_code == 200
    data = src.json()
    queries = data["queries"]

    # Dynamic f-string query must be flagged uncertain
    dynamic_queries = [q for q in queries if q["is_dynamic"] and q["confidence_level"] == "uncertain"]
    assert len(dynamic_queries) >= 1

    # Static Python query linked to method & references students.student_name
    assert any(
        q["function_name"] == "StudentRepository.update_student_name"
        and "students" in q["referenced_tables"]
        and "students.student_name" in q["referenced_columns"]
        for q in queries
    )

    # Java query linked to method & references attendance
    assert any(
        q["function_name"] == "EnrollmentRepository.recordAttendance"
        and q["operation_type"] == "INSERT"
        and "attendance" in q["referenced_tables"]
        for q in queries
    )

    # Source file content viewer endpoint works
    file_id = data["files"][0]["id"]
    content_resp = client.get(
        f"/api/projects/{project['id']}/source/files/{file_id}/content",
        headers=headers,
    )
    assert content_resp.status_code == 200
    assert len(content_resp.json()["content"]) > 20


def test_zip_upload_and_path_traversal_protection(client):
    headers, project = _setup_user_and_project(client, email="zip@example.com")

    # Safe ZIP with supported + unsupported files
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("app/repo.py", "def get_users(conn):\n    q = 'SELECT id, email FROM users'\n    return conn.execute(q)\n")
        zf.writestr("app/readme.md", "# ignore me")
    resp = client.post(
        f"/api/projects/{project['id']}/upload/source",
        files={"file": ("bundle.zip", buf.getvalue(), "application/zip")},
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    assert len(resp.json()["uploaded_files"]) == 1
    assert any("readme.md" in note for note in resp.json()["skipped_files"])

    # Malicious zip-slip archive MUST be rejected
    evil_buf = io.BytesIO()
    with zipfile.ZipFile(evil_buf, "w") as zf:
        zf.writestr("../../evil.py", "print('escape')")
    evil_resp = client.post(
        f"/api/projects/{project['id']}/upload/source",
        files={"file": ("evil.zip", evil_buf.getvalue(), "application/zip")},
        headers=headers,
    )
    assert evil_resp.status_code == 400


def test_project_duplicate_and_cross_user_isolation(client):
    headers_a, project_a = _setup_user_and_project(client, email="owner_a@example.com")
    reg_b = client.post(
        "/api/auth/register",
        json={"full_name": "Other User", "email": "owner_b@example.com", "password": "StrongPassword123!"},
    )
    headers_b = {"Authorization": f"Bearer {reg_b.json()['access_token']}"}

    dup = client.post(f"/api/projects/{project_a['id']}/duplicate", headers=headers_a)
    assert dup.status_code == 201
    assert "(Copy)" in dup.json()["name"]
    assert dup.json()["programming_language"] == "mixed"

    # Cross-user access denied
    assert client.get(f"/api/projects/{project_a['id']}/schema", headers=headers_b).status_code == 404
    assert client.get(f"/api/projects/{project_a['id']}/source", headers=headers_b).status_code == 404
