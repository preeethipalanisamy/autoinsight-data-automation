def test_catalog_and_category_filter(client):
    products = client.get('/api/products').json()
    assert len(products) >= 50
    assert all(p['stock'] >= 0 for p in products)
    categories = client.get('/api/categories').json()
    assert len(categories) >= 6
    filtered = client.get('/api/products', params={'category':'electronics'}).json()
    assert filtered and all(p['category_slug'] == 'electronics' for p in filtered)


def test_customer_registration_and_authentication(client):
    response = client.post('/api/auth/register', json={
        'full_name':'Test Buyer', 'email':'test.buyer@example.com', 'password':'A-Strong-Password-2026'
    })
    assert response.status_code == 200, response.text
    token = response.json()['access_token']
    me = client.get('/api/auth/me', headers={'Authorization':f'Bearer {token}'})
    assert me.status_code == 200
    assert me.json()['email'] == 'test.buyer@example.com'


def test_checkout_persists_order_and_reduces_inventory(client, customer_token):
    products = client.get('/api/products').json()
    product = next(p for p in products if p['stock'] >= 3)
    before = product['stock']
    response = client.post('/api/orders', headers={'Authorization':f'Bearer {customer_token}'}, json={
        'items':[{'product_id':product['id'], 'quantity':2}],
        'payment_method':'simulated_card', 'simulated_payment_outcome':'success'
    })
    assert response.status_code == 200, response.text
    order = response.json()
    assert order['status'] == 'paid'
    assert order['total_amount'] > 0
    after = client.get(f"/api/products/{product['id']}").json()['stock']
    assert after == before - 2
    assert client.get('/api/orders/me', headers={'Authorization':f'Bearer {customer_token}'}).json()[0]['order_code'] == order['order_code']


def test_failed_payment_does_not_reduce_inventory(client, customer_token):
    product = client.get('/api/products').json()[0]
    before = product['stock']
    response = client.post('/api/orders', headers={'Authorization':f'Bearer {customer_token}'}, json={
        'items':[{'product_id':product['id'], 'quantity':1}],
        'simulated_payment_outcome':'failure'
    })
    assert response.status_code == 200
    assert response.json()['status'] == 'payment_failed'
    assert client.get(f"/api/products/{product['id']}").json()['stock'] == before


def test_idempotency_key_prevents_duplicate_checkout(client, customer_token):
    product = client.get('/api/products').json()[1]
    headers={'Authorization':f'Bearer {customer_token}', 'Idempotency-Key':'order-submit-once-001'}
    payload={'items':[{'product_id':product['id'],'quantity':1}]}
    first=client.post('/api/orders',headers=headers,json=payload)
    second=client.post('/api/orders',headers=headers,json=payload)
    assert first.status_code == second.status_code == 200
    assert first.json()['order_code'] == second.json()['order_code']
    assert len(client.get('/api/orders/me',headers={'Authorization':f'Bearer {customer_token}'}).json()) == 1


def test_insufficient_stock_rejected(client, customer_token, admin_token):
    product = client.get('/api/products').json()[0]
    patch = client.patch(f"/api/admin/inventory/{product['id']}", headers={'Authorization':f'Bearer {admin_token}'},
                         json={'quantity_available':0,'reorder_level':5})
    assert patch.status_code == 200
    response=client.post('/api/orders',headers={'Authorization':f'Bearer {customer_token}'},json={'items':[{'product_id':product['id'],'quantity':1}]})
    assert response.status_code == 409


def test_idempotency_key_cannot_reveal_another_customers_order(client, customer_token):
    first_product = client.get('/api/products').json()[2]
    headers={'Authorization':f'Bearer {customer_token}','Idempotency-Key':'private-order-key-1'}
    response=client.post('/api/orders',headers=headers,json={'items':[{'product_id':first_product['id'],'quantity':1}]})
    assert response.status_code==200
    second=client.post('/api/auth/register',json={'full_name':'Another Buyer','email':'another@example.com','password':'Second-Strong-Password-2026'})
    other_token=second.json()['access_token']
    replay=client.post('/api/orders',headers={'Authorization':f'Bearer {other_token}','Idempotency-Key':'private-order-key-1'},json={'items':[{'product_id':first_product['id'],'quantity':1}]})
    assert replay.status_code==409


def test_cancellation_restores_reserved_stock(client, customer_token):
    product=client.get('/api/products').json()[3]
    before=product['stock']
    placed=client.post('/api/orders',headers={'Authorization':f'Bearer {customer_token}'},json={'items':[{'product_id':product['id'],'quantity':2}]})
    order=placed.json()
    after=client.get(f"/api/products/{product['id']}").json()['stock']
    assert after==before-2
    cancelled=client.post(f"/api/orders/{order['id']}/cancel",headers={'Authorization':f'Bearer {customer_token}'})
    assert cancelled.status_code==200 and cancelled.json()['status']=='cancelled'
    assert client.get(f"/api/products/{product['id']}").json()['stock']==before


def test_product_detail_route_serves_storefront(client):
    response = client.get('/products/1')
    assert response.status_code == 200
    assert 'product.js' in response.text


def test_admin_management_endpoints_enforce_role_and_manage_records(client, admin_token, customer_token):
    assert client.get('/api/admin/sellers').status_code == 401
    assert client.get('/api/admin/sellers', headers={'Authorization': f'Bearer {customer_token}'}).status_code == 403
    headers = {'Authorization': f'Bearer {admin_token}'}

    seller = client.post('/api/admin/sellers', headers=headers, json={
        'seller_code': 'SEL-TEST-01', 'seller_name': 'Test Studio', 'city': 'Chennai', 'state': 'Tamil Nadu'
    })
    assert seller.status_code == 200, seller.text
    seller_id = seller.json()['id']
    categories = client.get('/api/categories').json()
    product = client.post('/api/admin/products', headers=headers, json={
        'sku': 'AUTO-TEST-001', 'name': 'Test Product', 'description': 'Admin-created test item',
        'price': 1250, 'category_id': categories[0]['id'], 'seller_id': seller_id, 'stock': 12
    })
    assert product.status_code == 200, product.text
    product_id = product.json()['id']
    updated = client.patch(f'/api/admin/products/{product_id}', headers=headers,
                           json={'price': 1325, 'is_active': False})
    assert updated.status_code == 200 and updated.json()['is_active'] is False
    deactivated = client.patch(f'/api/admin/sellers/{seller_id}', headers=headers, json={'is_active': False})
    assert deactivated.status_code == 200 and deactivated.json()['is_active'] is False

    # Customer access can be disabled, and subsequent login must fail.
    customer_login = client.post('/api/auth/login', json={
        'email': 'demo.customer1@autoinsight.local', 'password': 'CustomerDemo!2026'
    }).json()
    customer_id = customer_login['user']['id']
    status_update = client.patch(f'/api/admin/customers/{customer_id}/status', headers=headers,
                                 json={'is_active': False})
    assert status_update.status_code == 200 and status_update.json()['is_active'] is False
    assert client.post('/api/auth/login', json={
        'email': 'demo.customer1@autoinsight.local', 'password': 'CustomerDemo!2026'
    }).status_code == 401


def test_admin_cannot_deactivate_last_admin(client, admin_token):
    headers = {'Authorization': f'Bearer {admin_token}'}
    admin = client.get('/api/auth/me', headers=headers).json()
    response = client.patch(f"/api/admin/customers/{admin['id']}/status", headers=headers,
                            json={'is_active': False})
    assert response.status_code == 409



def test_readiness_endpoint_checks_database(client):
    response = client.get("/ready")
    assert response.status_code == 200
    assert response.json()["database"] == "reachable"


def test_hosted_simulator_start_is_rejected_when_in_process_mode_disabled(client, admin_token, monkeypatch):
    import app.main as main_module
    from dataclasses import replace
    monkeypatch.setattr(main_module, "settings", replace(main_module.settings, enable_in_process_simulator=False))
    response = client.post(
        "/api/admin/simulator/start",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"interval_seconds": 10, "orders_per_tick": 1},
    )
    assert response.status_code == 409
    assert "disabled" in response.json()["detail"].lower()



def test_scenario_without_active_customers_returns_controlled_conflict(client, admin_token):
    headers = {"Authorization": f"Bearer {admin_token}"}
    customers = client.get("/api/admin/customers", headers=headers).json()
    for customer in customers:
        if not customer["is_admin"] and customer["is_active"]:
            response = client.patch(
                f"/api/admin/customers/{customer['id']}/status",
                headers=headers,
                json={"is_active": False},
            )
            assert response.status_code == 200
    scenario = client.post(
        "/api/admin/simulator/scenario",
        headers=headers,
        json={"scenario": "demand_spike", "volume": 2, "seed": 17},
    )
    assert scenario.status_code == 409
    assert "no active customer" in scenario.json()["detail"].lower()
