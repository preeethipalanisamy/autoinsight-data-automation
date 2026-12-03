from tests.conftest import *  # noqa: F401,F403


def auth(token):
    return {"Authorization": f"Bearer {token}"}


def test_public_dashboard_is_single_cached_payload(client):
    response = client.get('/api/analytics/dashboard?source_id=AUTOINSIGHT_HISTORICAL')
    assert response.status_code == 200, response.text
    payload = response.json()
    assert {'sources', 'trends', 'categories', 'last_successful_refresh'} <= payload.keys()
    assert payload['trends']['source_id'] == 'AUTOINSIGHT_HISTORICAL'
    assert response.headers.get('cache-control', '').startswith('public, max-age=45')


def test_admin_dashboard_is_combined_and_protected(client, admin_token, customer_token):
    assert client.get('/api/admin/dashboard').status_code == 401
    assert client.get('/api/admin/dashboard', headers=auth(customer_token)).status_code == 403
    response = client.get('/api/admin/dashboard?source_id=AUTOINSIGHT_SYNTHETIC', headers=auth(admin_token))
    assert response.status_code == 200, response.text
    payload = response.json()
    assert {'sources', 'trends', 'categories', 'operations'} <= payload.keys()
    assert payload['trends']['source_id'] == 'AUTOINSIGHT_SYNTHETIC'


def test_dashboard_rejects_unknown_source(client):
    assert client.get('/api/analytics/dashboard?source_id=not-a-source').status_code == 422
    assert client.get('/api/admin/dashboard?source_id=not-a-source', headers=auth('invalid')).status_code == 401


def test_response_compression_is_negotiated(client):
    response = client.get('/api/analytics/dashboard', headers={'Accept-Encoding': 'gzip'})
    assert response.status_code == 200
    assert response.headers.get('content-encoding') == 'gzip'
