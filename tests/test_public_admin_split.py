from fastapi import status


def auth(token):
    return {"Authorization": f"Bearer {token}"}


def test_public_dashboard_is_read_only_and_admin_has_separate_route(client):
    public_page = client.get("/dashboard")
    admin_page = client.get("/admin")
    assert public_page.status_code == status.HTTP_200_OK
    assert "Data to Decisions" in public_page.text
    assert "Data workflow" in public_page.text
    assert "Reports & findings" in public_page.text
    assert "public-dashboard.js" in public_page.text
    assert "admin-login-form" not in public_page.text
    assert admin_page.status_code == status.HTTP_200_OK
    assert "admin-login-form" in admin_page.text
    assert "Marketplace Admin" in admin_page.text
    assert "Data to Decisions" in admin_page.text


def test_public_dashboard_apis_need_no_credentials_but_admin_apis_still_do(client):
    assert client.get("/api/analytics/overview").status_code == status.HTTP_200_OK
    assert client.get("/api/analytics/trends?source_id=AUTOINSIGHT_SYNTHETIC").status_code == status.HTTP_200_OK
    assert client.get("/api/analytics/categories?source_id=AUTOINSIGHT_SYNTHETIC").status_code == status.HTTP_200_OK
    assert client.get("/api/admin/operations").status_code == status.HTTP_401_UNAUTHORIZED
    assert client.get("/api/admin/scheduler/config").status_code == status.HTTP_401_UNAUTHORIZED



def test_olist_archive_metadata_is_admin_only(client, admin_token, customer_token):
    assert client.get("/api/admin/olist/source-files").status_code == status.HTTP_401_UNAUTHORIZED
    assert client.get("/api/admin/olist/source-files", headers=auth(customer_token)).status_code == status.HTTP_403_FORBIDDEN
    response = client.get("/api/admin/olist/source-files", headers=auth(admin_token))
    assert response.status_code == status.HTTP_200_OK
    assert response.json() == []


def test_hosted_olist_ingest_refuses_ephemeral_render_filesystem(client, admin_token, monkeypatch):
    from dataclasses import replace
    import app.main as main_module
    from app.core.config import settings
    monkeypatch.setattr(main_module, "settings", replace(settings, app_env="production"))
    response = client.post("/api/admin/olist/ingest", headers=auth(admin_token))
    assert response.status_code == status.HTTP_409_CONFLICT
    assert "persistent Neon PostgreSQL" in response.json()["detail"]
