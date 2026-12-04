def _place_order(client, token):
    product = client.get('/api/products').json()[0]
    return client.post('/api/orders', headers={'Authorization':f'Bearer {token}'}, json={
        'items':[{'product_id':product['id'],'quantity':1}], 'simulated_payment_outcome':'success'
    })


def test_incremental_pipeline_is_idempotent(client, customer_token, admin_token):
    placed = _place_order(client, customer_token)
    assert placed.status_code == 200
    headers={'Authorization':f'Bearer {admin_token}'}
    first=client.post('/api/admin/pipeline/run',headers=headers)
    assert first.status_code == 200, first.text
    assert first.json()['records_loaded'] == 1
    second=client.post('/api/admin/pipeline/run',headers=headers)
    assert second.status_code == 200, second.text
    assert second.json()['records_read'] == 0
    assert second.json()['records_loaded'] == 0
    overview=client.get('/api/analytics/overview').json()
    synthetic=next(x for x in overview['sources'] if x['source_id']=='AUTOINSIGHT_SYNTHETIC')
    assert synthetic['order_count'] == 1
    assert synthetic['order_value'] > 0


def test_data_sources_are_separate(client, customer_token, admin_token):
    _place_order(client, customer_token)
    headers={'Authorization':f'Bearer {admin_token}'}
    client.post('/api/admin/pipeline/run',headers=headers)
    overview=client.get('/api/analytics/overview').json()
    sources={x['source_id']:x['order_count'] for x in overview['sources']}
    assert sources['AUTOINSIGHT_SYNTHETIC'] == 1
    assert 'OLIST_HISTORICAL' not in sources


def test_scenario_incidents_are_captured(client, admin_token, customer_token):
    headers={'Authorization':f'Bearer {admin_token}'}
    _place_order(client, customer_token)
    client.post('/api/admin/pipeline/run',headers=headers)
    response=client.post('/api/admin/simulator/scenario',headers=headers,json={'scenario':'duplicate_input'})
    assert response.status_code == 200
    operations=client.get('/api/admin/operations',headers=headers).json()
    assert any(x['rule_code']=='DUPLICATE_SOURCE_EVENT' for x in operations['quality_issues'])


def test_order_status_change_updates_existing_analytic_fact(client, customer_token, admin_token):
    placed = _place_order(client, customer_token)
    assert placed.status_code == 200
    headers = {'Authorization': f'Bearer {admin_token}'}
    first = client.post('/api/admin/pipeline/run', headers=headers).json()
    assert first['records_loaded'] == 1 and first['records_updated'] == 0
    advanced = client.post(f"/api/admin/orders/{placed.json()['id']}/advance?next_status=processing", headers=headers)
    assert advanced.status_code == 200
    second = client.post('/api/admin/pipeline/run', headers=headers).json()
    assert second['records_read'] == 1
    assert second['records_loaded'] == 0
    assert second['records_updated'] == 1
    third = client.post('/api/admin/pipeline/run', headers=headers).json()
    assert third['records_read'] == 0


def test_incremental_pipeline_captures_later_order_with_same_timestamp(client, customer_token, admin_token):
    from sqlalchemy.orm import Session
    from sqlalchemy import select
    from app.models import Order, Watermark

    first = _place_order(client, customer_token)
    assert first.status_code == 200
    headers = {"Authorization": f"Bearer {admin_token}"}
    initial = client.post("/api/admin/pipeline/run", headers=headers)
    assert initial.status_code == 200 and initial.json()["records_loaded"] == 1

    second = _place_order(client, customer_token)
    assert second.status_code == 200
    with Session(client.app.state.database_engine) as db:
        first_order = db.get(Order, first.json()["id"])
        second_order = db.get(Order, second.json()["id"])
        second_order.updated_at = first_order.updated_at
        db.commit()
        watermark = db.scalar(select(Watermark).where(Watermark.pipeline_name == "synthetic_orders"))
        assert watermark.last_value.endswith(f"|{first_order.id}")

    incremental = client.post("/api/admin/pipeline/run", headers=headers)
    assert incremental.status_code == 200, incremental.text
    assert incremental.json()["records_read"] == 1
    assert incremental.json()["records_loaded"] == 1

    overview = client.get("/api/analytics/overview").json()
    synthetic = next(x for x in overview["sources"] if x["source_id"] == "AUTOINSIGHT_SYNTHETIC")
    assert synthetic["order_count"] == 2


def test_failed_incremental_run_rolls_back_facts_and_watermark(client, customer_token, admin_token, monkeypatch):
    from sqlalchemy import select
    from sqlalchemy.orm import Session
    from app.models import AnalyticsOrderFact, PipelineRun, Watermark
    import app.services.pipeline as pipeline

    placed = _place_order(client, customer_token)
    assert placed.status_code == 200

    def fail_transform(_order):
        raise RuntimeError("controlled transform failure")

    monkeypatch.setattr(pipeline, "_category_summary", fail_transform)
    with Session(client.app.state.database_engine) as db:
        try:
            pipeline.run_incremental_pipeline(db)
            assert False, "Expected the controlled transform failure"
        except RuntimeError as exc:
            assert "controlled transform failure" in str(exc)

    with Session(client.app.state.database_engine) as db:
        assert db.scalar(select(AnalyticsOrderFact.id)) is None
        assert db.scalar(select(Watermark.id).where(Watermark.pipeline_name == "synthetic_orders")) is None
        failed = db.scalar(select(PipelineRun).where(PipelineRun.run_type == "incremental")
                            .order_by(PipelineRun.id.desc()))
        assert failed.status == "failed"
        assert "controlled transform failure" in failed.message

    monkeypatch.undo()
    recovered = client.post("/api/admin/pipeline/run",
                            headers={"Authorization": f"Bearer {admin_token}"})
    assert recovered.status_code == 200, recovered.text
    assert recovered.json()["records_loaded"] == 1


def test_legacy_timestamp_only_watermark_remains_compatible(client, customer_token, admin_token):
    from sqlalchemy.orm import Session
    from app.models import Order, Watermark
    from sqlalchemy import select

    first = _place_order(client, customer_token)
    assert first.status_code == 200
    headers = {"Authorization": f"Bearer {admin_token}"}
    assert client.post("/api/admin/pipeline/run", headers=headers).status_code == 200

    second = _place_order(client, customer_token)
    assert second.status_code == 200
    with Session(client.app.state.database_engine) as db:
        first_order = db.get(Order, first.json()["id"])
        second_order = db.get(Order, second.json()["id"])
        second_order.updated_at = first_order.updated_at
        watermark = db.scalar(select(Watermark).where(Watermark.pipeline_name == "synthetic_orders"))
        watermark.last_value = first_order.updated_at.isoformat()
        db.commit()

    result = client.post("/api/admin/pipeline/run", headers=headers)
    assert result.status_code == 200, result.text
    assert result.json()["records_read"] == 2
    assert result.json()["records_loaded"] == 1
    assert result.json()["records_updated"] == 1


def test_average_order_value_uses_eligible_order_denominator(client, customer_token, admin_token):
    products = client.get('/api/products').json()
    headers = {'Authorization': f'Bearer {customer_token}'}
    success = client.post('/api/orders', headers=headers, json={
        'items': [{'product_id': products[0]['id'], 'quantity': 1}],
        'simulated_payment_outcome': 'success'
    })
    failed = client.post('/api/orders', headers=headers, json={
        'items': [{'product_id': products[1]['id'], 'quantity': 1}],
        'simulated_payment_outcome': 'failure'
    })
    assert success.status_code == failed.status_code == 200
    client.post('/api/admin/pipeline/run', headers={'Authorization': f'Bearer {admin_token}'})
    stats = next(x for x in client.get('/api/analytics/overview').json()['sources']
                 if x['source_id'] == 'AUTOINSIGHT_SYNTHETIC')
    assert stats['order_count'] == 2
    assert stats['eligible_order_count'] == 1
    assert stats['order_value'] == success.json()['total_amount']
    assert stats['average_order_value'] == success.json()['total_amount']


def test_missing_data_scenario_is_logged_without_creating_analytics_fact(client, admin_token):
    headers = {'Authorization': f'Bearer {admin_token}'}
    response = client.post('/api/admin/simulator/scenario', headers=headers,
                           json={'scenario': 'missing_data'})
    assert response.status_code == 200
    issues = client.get('/api/admin/operations', headers=headers).json()['quality_issues']
    assert any(x['rule_code'] == 'MISSING_CUSTOMER_KEY' for x in issues)
    synthetic = next(x for x in client.get('/api/analytics/overview').json()['sources']
                     if x['source_id'] == 'AUTOINSIGHT_SYNTHETIC')
    assert synthetic['order_count'] == 0


def test_incremental_pipeline_recovers_late_arriving_record_behind_watermark(client, customer_token, admin_token):
    """A late business event must be ingested even when its event/update time is behind the cursor."""
    from sqlalchemy.orm import Session
    from app.models import Order, AnalyticsOrderFact, RawSourceRecord, Watermark
    from sqlalchemy import select

    headers = {"Authorization": f"Bearer {admin_token}"}
    first = _place_order(client, customer_token)
    assert first.status_code == 200
    assert client.post('/api/admin/pipeline/run', headers=headers).json()['records_loaded'] == 1

    late = _place_order(client, customer_token)
    assert late.status_code == 200
    with Session(client.app.state.database_engine) as db:
        first_order = db.get(Order, first.json()['id'])
        late_order = db.get(Order, late.json()['id'])
        # Simulate V18 batch behaviour: a later-arriving row carries an older
        # updated_at value than the already-advanced cursor.
        late_order.updated_at = first_order.updated_at
        db.commit()
        watermark = db.scalar(select(Watermark).where(Watermark.pipeline_name == 'synthetic_orders'))
        assert watermark is not None

    result = client.post('/api/admin/pipeline/run', headers=headers)
    assert result.status_code == 200, result.text
    assert result.json()['records_read'] == 1
    assert result.json()['records_loaded'] == 1
    with Session(client.app.state.database_engine) as db:
        assert db.scalar(select(AnalyticsOrderFact.id).where(
            AnalyticsOrderFact.source_order_id == late.json()['order_code'])) is not None
        assert db.scalar(select(RawSourceRecord.id).where(
            RawSourceRecord.source_key == late.json()['order_code'])) is not None


def test_pipeline_reconciles_missing_raw_snapshot_for_existing_fact(client, customer_token, admin_token):
    from sqlalchemy.orm import Session
    from sqlalchemy import select, delete
    from app.models import RawSourceRecord

    placed = _place_order(client, customer_token)
    headers = {"Authorization": f"Bearer {admin_token}"}
    assert client.post('/api/admin/pipeline/run', headers=headers).json()['records_loaded'] == 1
    with Session(client.app.state.database_engine) as db:
        db.execute(delete(RawSourceRecord).where(RawSourceRecord.source_key == placed.json()['order_code']))
        db.commit()
    result = client.post('/api/admin/pipeline/run', headers=headers)
    assert result.status_code == 200
    assert result.json()['records_read'] == 1
    assert result.json()['records_loaded'] == 0
    assert result.json()['records_updated'] == 1
