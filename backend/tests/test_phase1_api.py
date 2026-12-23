def _register_user(client, name="Alice Dev", email="alice@example.com", password="StrongPassword123!"):
    resp = client.post(
        "/api/auth/register",
        json={"full_name": name, "email": email, "password": password},
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def _auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_health_check(client):
    resp = client.get("/api/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["database"] == "connected"
    assert body["app"] == "SchemaTix"


def test_auth_register_login_me_and_duplicate_email(client):
    registered = _register_user(client, name="Alice Dev", email="Alice@Example.com")
    assert registered["user"]["email"] == "alice@example.com"
    assert registered["user"]["full_name"] == "Alice Dev"
    assert "password_hash" not in registered["user"]

    # Duplicate registration rejected
    dup = client.post(
        "/api/auth/register",
        json={
            "full_name": "Alice Clone",
            "email": "alice@example.com",
            "password": "AnotherStrongPassword1!",
        },
    )
    assert dup.status_code == 409

    # Wrong password rejected
    bad_login = client.post(
        "/api/auth/login",
        json={"email": "alice@example.com", "password": "WrongPassword!"},
    )
    assert bad_login.status_code == 401

    # Valid login succeeds
    login_resp = client.post(
        "/api/auth/login",
        json={"email": "alice@example.com", "password": "StrongPassword123!"},
    )
    assert login_resp.status_code == 200
    token = login_resp.json()["access_token"]

    # /me returns user profile
    me_resp = client.get("/api/auth/me", headers=_auth_header(token))
    assert me_resp.status_code == 200
    assert me_resp.json()["email"] == "alice@example.com"


def test_auth_profile_update_and_password_change(client):
    reg = _register_user(client)
    token = reg["access_token"]

    # Update name
    upd = client.put(
        "/api/auth/me",
        json={"full_name": "Alice Updated"},
        headers=_auth_header(token),
    )
    assert upd.status_code == 200
    assert upd.json()["full_name"] == "Alice Updated"

    # Change password with wrong current password fails
    bad_pw = client.put(
        "/api/auth/me",
        json={"current_password": "Nope!", "new_password": "NewStrongPassword456!"},
        headers=_auth_header(token),
    )
    assert bad_pw.status_code == 400

    # Valid password change succeeds
    good_pw = client.put(
        "/api/auth/me",
        json={
            "current_password": "StrongPassword123!",
            "new_password": "NewStrongPassword456!",
        },
        headers=_auth_header(token),
    )
    assert good_pw.status_code == 200

    # Old password no longer works, new password works
    old_login = client.post(
        "/api/auth/login",
        json={"email": "alice@example.com", "password": "StrongPassword123!"},
    )
    assert old_login.status_code == 401

    new_login = client.post(
        "/api/auth/login",
        json={"email": "alice@example.com", "password": "NewStrongPassword456!"},
    )
    assert new_login.status_code == 200


def test_logout_revokes_token_server_side(client):
    reg = _register_user(client)
    token = reg["access_token"]

    ok_before = client.get("/api/auth/me", headers=_auth_header(token))
    assert ok_before.status_code == 200

    logout_resp = client.post("/api/auth/logout", headers=_auth_header(token))
    assert logout_resp.status_code == 200

    rejected_after = client.get("/api/auth/me", headers=_auth_header(token))
    assert rejected_after.status_code == 401


def test_protected_endpoints_require_auth(client):
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/projects").status_code == 401
    assert client.get("/api/dashboard/summary").status_code == 401


def test_project_crud_and_cross_user_isolation(client):
    alice = _register_user(client, name="Alice", email="alice@example.com")
    bob = _register_user(client, name="Bob", email="bob@example.com")
    alice_headers = _auth_header(alice["access_token"])
    bob_headers = _auth_header(bob["access_token"])

    # Alice creates two projects
    create_1 = client.post(
        "/api/projects",
        json={
            "name": "Billing Core",
            "description": "Payments PostgreSQL service",
            "database_type": "postgresql",
        },
        headers=alice_headers,
    )
    assert create_1.status_code == 201
    proj_1 = create_1.json()
    assert proj_1["name"] == "Billing Core"
    assert proj_1["owner_id"] == alice["user"]["id"]
    assert proj_1["file_count"] == 0

    create_2 = client.post(
        "/api/projects",
        json={"name": "Inventory API", "database_type": "postgresql"},
        headers=alice_headers,
    )
    assert create_2.status_code == 201

    # Alice lists and searches her projects
    all_alice = client.get("/api/projects", headers=alice_headers)
    assert all_alice.status_code == 200
    assert all_alice.json()["total"] == 2

    search_alice = client.get("/api/projects?search=billing", headers=alice_headers)
    assert search_alice.status_code == 200
    assert search_alice.json()["total"] == 1
    assert search_alice.json()["items"][0]["name"] == "Billing Core"

    # Bob cannot see, update, or delete Alice's project
    bob_list = client.get("/api/projects", headers=bob_headers)
    assert bob_list.status_code == 200
    assert bob_list.json()["total"] == 0

    assert client.get(f"/api/projects/{proj_1['id']}", headers=bob_headers).status_code == 404
    assert (
        client.put(
            f"/api/projects/{proj_1['id']}",
            json={"name": "Hijacked"},
            headers=bob_headers,
        ).status_code
        == 404
    )
    assert client.delete(f"/api/projects/{proj_1['id']}", headers=bob_headers).status_code == 404

    # Alice updates her project
    updated = client.put(
        f"/api/projects/{proj_1['id']}",
        json={"name": "Billing Core v2", "description": "Updated description"},
        headers=alice_headers,
    )
    assert updated.status_code == 200
    assert updated.json()["name"] == "Billing Core v2"
    assert updated.json()["description"] == "Updated description"

    # Dashboard summary reflects real DB records for Alice and 0 for Bob
    alice_dash = client.get("/api/dashboard/summary", headers=alice_headers)
    assert alice_dash.status_code == 200
    dash_body = alice_dash.json()
    assert dash_body["total_projects"] == 2
    assert dash_body["total_schema_analyses"] == 0
    assert dash_body["high_risk_changes"] == 0
    assert dash_body["critical_risk_changes"] == 0
    assert dash_body["total_affected_components"] == 0
    assert len(dash_body["recent_projects"]) == 2

    bob_dash = client.get("/api/dashboard/summary", headers=bob_headers)
    assert bob_dash.status_code == 200
    assert bob_dash.json()["total_projects"] == 0

    # Alice deletes her project
    deleted = client.delete(f"/api/projects/{proj_1['id']}", headers=alice_headers)
    assert deleted.status_code == 200
    assert client.get(f"/api/projects/{proj_1['id']}", headers=alice_headers).status_code == 404
    assert client.get("/api/projects", headers=alice_headers).json()["total"] == 1
