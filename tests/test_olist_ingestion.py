import pandas as pd
import gzip
import hashlib
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.core.database import Base
from app.models import AnalyticsOrderFact, OlistSourceArchive
from app.services.pipeline import ingest_olist_csvs
from app.services.olist_archive import archive_olist_source_files


def test_olist_ingestion_uses_historical_source_and_upserts(tmp_path):
    tables = {
        'olist_orders_dataset.csv': pd.DataFrame([
            {'order_id':'hist-001','customer_id':'cust-1','order_status':'delivered','order_purchase_timestamp':'2017-01-02 12:00:00'},
            {'order_id':'hist-002','customer_id':'cust-2','order_status':'canceled','order_purchase_timestamp':'2017-01-03 12:00:00'},
            {'order_id':'hist-001','customer_id':'cust-1','order_status':'delivered','order_purchase_timestamp':'2017-01-02 12:00:00'},
        ]),
        'olist_order_items_dataset.csv': pd.DataFrame([
            {'order_id':'hist-001','order_item_id':1,'product_id':'prod-1','seller_id':'seller-1','price':100.0},
            {'order_id':'hist-001','order_item_id':2,'product_id':'prod-2','seller_id':'seller-2','price':50.0},
            {'order_id':'hist-002','order_item_id':1,'product_id':'prod-1','seller_id':'seller-1','price':40.0},
            {'order_id':'hist-001','order_item_id':1,'product_id':'prod-1','seller_id':'seller-1','price':100.0},
        ]),
        'olist_customers_dataset.csv': pd.DataFrame([
            {'customer_id':'cust-1','customer_unique_id':'unique-1'},
            {'customer_id':'cust-2','customer_unique_id':'unique-2'},
        ]),
        'olist_order_payments_dataset.csv': pd.DataFrame([
            {'order_id':'hist-001','payment_sequential':1,'payment_value':150.0,'payment_type':'credit_card'},
            {'order_id':'hist-002','payment_sequential':1,'payment_value':40.0,'payment_type':'boleto'},
            {'order_id':'hist-001','payment_sequential':1,'payment_value':150.0,'payment_type':'credit_card'},
        ]),
        'olist_products_dataset.csv': pd.DataFrame([
            {'product_id':'prod-1','product_category_name':'electronics'},
            {'product_id':'prod-2','product_category_name':'books'},
        ]),
        'olist_sellers_dataset.csv': pd.DataFrame([{'seller_id':'seller-1'},{'seller_id':'seller-2'}]),
        'olist_order_reviews_dataset.csv': pd.DataFrame([
            {'order_id':'hist-001','review_score':5}, {'order_id':'hist-002','review_score':3},
        ]),
        'product_category_name_translation.csv': pd.DataFrame([
            {'product_category_name':'electronics','product_category_name_english':'electronics'},
            {'product_category_name':'books','product_category_name_english':'books'},
        ]),
    }
    for filename, frame in tables.items(): frame.to_csv(tmp_path / filename, index=False)
    engine=create_engine('sqlite://',connect_args={'check_same_thread':False},poolclass=StaticPool)
    Base.metadata.create_all(engine)
    Session=sessionmaker(bind=engine,autoflush=False,expire_on_commit=False)
    with Session() as db:
        first=ingest_olist_csvs(db,tmp_path)
        assert first['records_read']==2 and first['records_loaded']==2
        assert first['duplicates_skipped']==3
        second=ingest_olist_csvs(db,tmp_path)
        assert second['records_loaded']==0 and second['records_updated']==2
        facts=db.scalars(select(AnalyticsOrderFact).where(AnalyticsOrderFact.source_id=='OLIST_HISTORICAL')).all()
        assert len(facts)==2
        delivered=next(x for x in facts if x.source_order_id=='hist-001')
        assert delivered.order_value==150
        assert delivered.review_score==5
        assert delivered.category_breakdown=={'books':50.0,'electronics':100.0}
    engine.dispose()



def test_olist_source_csvs_are_compressed_and_persisted_in_postgres_compatible_archive(tmp_path):
    source = tmp_path / "olist_orders_dataset.csv"
    source.write_bytes(b"order_id,order_status\norder-1,delivered\n")
    profile = {"tables": {"olist_orders_dataset.csv": {"rows": 1, "columns": 2}}}
    engine=create_engine('sqlite://',connect_args={'check_same_thread':False},poolclass=StaticPool)
    Base.metadata.create_all(engine)
    Session=sessionmaker(bind=engine,autoflush=False,expire_on_commit=False)
    with Session() as db:
        first=archive_olist_source_files(db,tmp_path,profile)
        assert first["files_archived"]==1
        row=db.scalar(select(OlistSourceArchive))
        assert row.sha256==hashlib.sha256(source.read_bytes()).hexdigest()
        assert gzip.decompress(row.content_gzip)==source.read_bytes()
        second=archive_olist_source_files(db,tmp_path,profile)
        assert second["files_archived"]==1
        assert db.query(OlistSourceArchive).count()==1
    engine.dispose()
