from __future__ import annotations

import random
import uuid
import logging
import time
import psutil
from datetime import date, timedelta
from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.responses import FileResponse, Response
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy import create_engine, select, func
from sqlalchemy.orm import Session, sessionmaker, joinedload
from app.core.config import ROOT_DIR, settings
from app.core.database import Base, engine as default_engine, get_db, upgrade_database
from app.core.qstash import verify_qstash_signature
from app.core.security import (create_access_token, get_current_customer, hash_password,
                               require_admin, verify_password)
from app.models import (Category, Customer, DataQualityIssue, FulfillmentEvent, Inventory, Order,
                        OrderItem, OrderStatusHistory, Payment, PipelineRun, Product,
                        RawSourceRecord, Seller, ScheduledTransactionRun, SimulatedRestockEvent,
                        OlistSourceArchive, utcnow)
from app.schemas import (CheckoutRequest, InventoryUpdate, LoginRequest, ProductCreate,
                         RegisterRequest, ScenarioRequest, SimulationBatchRequest, SimulationConfigRequest,
                         ProductUpdate, SellerCreate, SellerUpdate, CustomerStatusUpdate,
                         ScheduledTransactionConfigRequest)
from app.services.analytics import (analyst_briefing, category_performance, marketplace_admin_summary,
                                   operations, overview, profile_operational_data,
                                   public_workflow_summary, trends)
from app.services.marketplace import (advance_order_lifecycle, cancel_order, create_order,
                                      make_simulated_order)
from app.services.order_lifecycle import process_due_order_lifecycle
from app.services.pipeline import ingest_olist_csvs, run_incremental_pipeline
from app.services.olist_archive import archive_olist_source_files
from app.services.runtime import PipelineScheduler, runtime
from app.services.reporting import build_business_report, business_report_csv
from app.services.scheduled_transactions import (config_payload as scheduled_config_payload,
    get_or_create_config, run_scheduled_transactions,
    save_config as save_scheduled_config)
from app.services.seed import seed_database

STATIC_DIR = Path(__file__).resolve().parent / "static"
logger = logging.getLogger("autoinsight.request")


def _product_dict(p: Product) -> dict:
    return {"id": p.id, "sku": p.sku, "name": p.name, "description": p.description,
            "price": float(p.price), "image_key": p.image_key,
            "category": p.category.name if p.category else "Other",
            "category_slug": p.category.slug if p.category else "other",
            "seller": p.seller.seller_name if p.seller else "Marketplace seller",
            "fulfillment_profile": p.fulfillment_profile,
            "stock": p.inventory.quantity_available if p.inventory else 0,
            "reorder_level": p.inventory.reorder_level if p.inventory else 0,
            "low_stock": bool(p.inventory and p.inventory.quantity_available <= p.inventory.reorder_level),
            "is_active": bool(p.is_active)}


def _order_dict(order: Order) -> dict:
    return {"id": order.id, "order_code": order.order_code, "status": order.status,
            "total_amount": float(order.total_amount), "created_at": order.created_at.isoformat(),
            "lifecycle_due_at": order.lifecycle_due_at.isoformat() if order.lifecycle_due_at else None,
            "items": [{"product_id": x.product_id, "product_name": x.product.name if x.product else "Product",
                       "quantity": x.quantity, "unit_price": float(x.unit_price), "line_total": float(x.line_total)}
                      for x in order.items],
            "payments": [{"method": x.method, "status": x.status, "amount": float(x.amount)} for x in order.payments]}


def create_app(database_engine=None, enable_background: bool = True) -> FastAPI:
    app_engine = database_engine or default_engine
    app_sessions = sessionmaker(bind=app_engine, autoflush=False, expire_on_commit=False)
    scheduler: PipelineScheduler | None = None

    def app_db():
        db = app_sessions()
        try:
            yield db
        finally:
            db.close()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        nonlocal scheduler
        if settings.app_env.lower() == "production":
            if settings.app_secret == "local-development-secret-change-before-use" or len(settings.app_secret) < 32:
                raise RuntimeError("Production requires APP_SECRET to be a unique value of at least 32 characters")
            if settings.admin_password == "ChangeThisAdminPassword!2026":
                raise RuntimeError("Production requires ADMIN_PASSWORD to be changed before initialisation")
        if database_engine is None:
            upgrade_database()
        else:
            Base.metadata.create_all(bind=app_engine)
        with app_sessions() as db:
            seed_database(db)
            if settings.app_env.lower() == "production":
                admin = db.scalar(select(Customer).where(Customer.email == "admin@autoinsight.local"))
                if admin and verify_password("ChangeThisAdminPassword!2026", admin.password_hash):
                    raise RuntimeError("The stored administrator password is still the built-in development default; run scripts/set_admin_password.py")
        if enable_background and database_engine is None and settings.enable_in_process_scheduler:
            scheduler = PipelineScheduler(settings.pipeline_interval_seconds)
            scheduler.start()
        try:
            yield
        finally:
            runtime.shutdown()
            if scheduler:
                scheduler.shutdown()

    app = FastAPI(title="AutoInsight Market & Intelligence", version=(ROOT_DIR / "VERSION").read_text(encoding="utf-8").strip(),
                  description="A synthetic marketplace with a single-source analytics workflow.",
                  lifespan=lifespan)
    app.state.database_engine = app_engine
    # Compress larger JSON/HTML responses to reduce outbound transfer.
    app.add_middleware(GZipMiddleware, minimum_size=500, compresslevel=6)
    process_monitor = psutil.Process()

    @app.middleware("http")
    async def add_security_headers(request, call_next):
        started = time.perf_counter()
        try:
            response = await call_next(request)
            elapsed_ms = round((time.perf_counter() - started) * 1000, 1)
            try:
                rss_mb = round(process_monitor.memory_info().rss / (1024 * 1024), 1)
            except Exception:
                rss_mb = None
            logger.info("request_complete method=%s path=%s status=%s duration_ms=%s response_bytes=%s content_encoding=%s process_rss_mb=%s",
                        request.method, request.url.path, response.status_code,
                        response.headers.get("content-length", "streamed_or_unknown"),
                        response.headers.get("content-encoding", "identity"), elapsed_ms, rss_mb)
        except Exception:
            logger.exception("request_failed method=%s path=%s", request.method, request.url.path)
            raise
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        return response

    app.dependency_overrides[get_db] = app_db

    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

    @app.get("/", include_in_schema=False)
    def storefront():
        return FileResponse(STATIC_DIR / "index.html")

    @app.get("/dashboard", include_in_schema=False)
    def public_dashboard():
        return FileResponse(STATIC_DIR / "public-dashboard.html")

    @app.get("/admin", include_in_schema=False)
    def admin_dashboard():
        return FileResponse(STATIC_DIR / "dashboard.html")

    @app.get("/products/{product_id}", include_in_schema=False)
    def product_page(product_id: int):
        return FileResponse(STATIC_DIR / "product.html")

    @app.get("/health")
    def health():
        return {"status": "ok", "service": "autoinsight", "version": (ROOT_DIR / "VERSION").read_text(encoding="utf-8").strip()}

    @app.get("/ready")
    def readiness(db: Session = Depends(get_db)):
        from sqlalchemy import text
        db.execute(text("SELECT 1"))
        return {"status": "ready", "database": "reachable"}

    @app.get("/api/categories")
    def list_categories(db: Session = Depends(get_db)):
        return [{"id": x.id, "slug": x.slug, "name": x.name, "description": x.description}
                for x in db.scalars(select(Category).order_by(Category.name)).all()]

    @app.get("/api/products")
    def list_products(search: str = Query(default="", max_length=100),
                      category: str | None = None, sort: str = "featured",
                      db: Session = Depends(get_db)):
        query = select(Product).options(joinedload(Product.category), joinedload(Product.seller), joinedload(Product.inventory)).where(Product.is_active.is_(True))
        if search.strip():
            query = query.where(Product.name.ilike(f"%{search.strip()}%"))
        if category:
            query = query.join(Category).where(Category.slug == category)
        products = db.scalars(query).unique().all()
        if sort == "price-low": products.sort(key=lambda p: float(p.price))
        elif sort == "price-high": products.sort(key=lambda p: float(p.price), reverse=True)
        elif sort == "name": products.sort(key=lambda p: p.name.lower())
        return [_product_dict(p) for p in products]

    @app.get("/api/products/{product_id}")
    def product_detail(product_id: int, db: Session = Depends(get_db)):
        product = db.scalar(select(Product).options(joinedload(Product.category), joinedload(Product.seller), joinedload(Product.inventory)).where(Product.id == product_id, Product.is_active.is_(True)))
        if not product: raise HTTPException(status_code=404, detail="Product not found")
        return _product_dict(product)

    @app.post("/api/auth/register")
    def register(payload: RegisterRequest, db: Session = Depends(get_db)):
        if db.scalar(select(Customer.id).where(Customer.email == payload.email)):
            raise HTTPException(status_code=409, detail="An account with this email already exists")
        customer = Customer(customer_code=f"CUS-{uuid.uuid4().hex[:10].upper()}",
                            full_name=payload.full_name.strip(), email=payload.email,
                            password_hash=hash_password(payload.password), city=payload.city,
                            state=payload.state)
        db.add(customer)
        db.commit()
        db.refresh(customer)
        return {"access_token": create_access_token(customer), "token_type": "bearer",
                "user": {"id": customer.id, "full_name": customer.full_name,
                         "email": customer.email, "is_admin": customer.is_admin}}

    @app.post("/api/auth/login")
    def login(payload: LoginRequest, db: Session = Depends(get_db)):
        customer = db.scalar(select(Customer).where(Customer.email == payload.email))
        if not customer or not customer.is_active or not verify_password(payload.password, customer.password_hash):
            raise HTTPException(status_code=401, detail="Email or password is incorrect")
        return {"access_token": create_access_token(customer), "token_type": "bearer",
                "user": {"id": customer.id, "full_name": customer.full_name,
                         "email": customer.email, "is_admin": customer.is_admin}}

    @app.get("/api/auth/me")
    def me(customer: Customer = Depends(get_current_customer)):
        return {"id": customer.id, "full_name": customer.full_name,
                "email": customer.email, "is_admin": customer.is_admin}

    @app.post("/api/orders")
    def checkout(payload: CheckoutRequest, idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
                 customer: Customer = Depends(get_current_customer), db: Session = Depends(get_db)):
        order = create_order(db, customer, [x.model_dump() for x in payload.items],
                             payload.payment_method, payload.simulated_payment_outcome,
                             idempotency_key=idempotency_key)
        return _order_dict(order)

    @app.get("/api/orders/me")
    def my_orders(customer: Customer = Depends(get_current_customer), db: Session = Depends(get_db)):
        orders = db.scalars(select(Order).options(joinedload(Order.items).joinedload(OrderItem.product),
                                                   joinedload(Order.payments)).where(Order.customer_id == customer.id).order_by(Order.created_at.desc())).unique().all()
        return [_order_dict(x) for x in orders]

    @app.get("/api/orders/{order_id}/tracking")
    def order_tracking(order_id: int, customer: Customer = Depends(get_current_customer), db: Session = Depends(get_db)):
        order = db.scalar(select(Order).options(joinedload(Order.items).joinedload(OrderItem.product)).where(Order.id == order_id))
        if not order or (order.customer_id != customer.id and not customer.is_admin):
            raise HTTPException(status_code=404, detail="Order not found")
        history = db.scalars(select(OrderStatusHistory).where(OrderStatusHistory.order_id == order_id).order_by(OrderStatusHistory.occurred_at)).all()
        events = db.scalars(select(FulfillmentEvent).where(FulfillmentEvent.order_id == order_id).order_by(FulfillmentEvent.occurred_at)).all()
        return {"order": _order_dict(order),
                "history": [{"from_status": h.from_status, "to_status": h.to_status,
                             "note": h.note, "occurred_at": h.occurred_at.isoformat()} for h in history],
                "events": [{"event_type": e.event_type, "location": e.location,
                            "occurred_at": e.occurred_at.isoformat()} for e in events]}

    @app.post("/api/orders/{order_id}/cancel")
    def cancel(order_id: int, customer: Customer = Depends(get_current_customer), db: Session = Depends(get_db)):
        order = db.scalar(select(Order).options(joinedload(Order.items)).where(Order.id == order_id))
        if not order or order.customer_id != customer.id:
            raise HTTPException(status_code=404, detail="Order not found")
        return _order_dict(cancel_order(db, order))

    @app.get("/api/analytics/dashboard")
    def analytics_dashboard(source_id: str = Query("AUTOINSIGHT_SYNTHETIC"),
                            response: Response = None, db: Session = Depends(get_db)):
        """Single compact public-dashboard payload with a short HTTP cache lifetime."""
        if source_id != "AUTOINSIGHT_SYNTHETIC":
            raise HTTPException(status_code=422, detail="Unknown data source")
        payload = overview(db)
        payload["trends"] = trends(db, source_id)
        payload["categories"] = category_performance(db, source_id)
        payload["workflow"] = public_workflow_summary(db, source_id)
        if response is not None:
            response.headers["Cache-Control"] = "public, max-age=90, stale-while-revalidate=60"
            response.headers["Vary"] = "Accept-Encoding"
        return payload

    @app.get("/api/analytics/reports/business")
    def public_business_report(source_id: str = Query("AUTOINSIGHT_SYNTHETIC"),
                               start_date: date | None = Query(None),
                               end_date: date | None = Query(None),
                               db: Session = Depends(get_db)):
        report_end = end_date or date.today()
        report_start = start_date or (report_end - timedelta(days=365))
        if (report_end - report_start).days > 365:
            raise HTTPException(status_code=422, detail="Report range cannot exceed 366 days.")
        try:
            return build_business_report(db, source_id, report_start, report_end)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.get("/api/analytics/reports/business.csv")
    def public_business_report_csv(source_id: str = Query("AUTOINSIGHT_SYNTHETIC"),
                                   start_date: date | None = Query(None),
                                   end_date: date | None = Query(None),
                                   db: Session = Depends(get_db)):
        report_end = end_date or date.today()
        report_start = start_date or (report_end - timedelta(days=365))
        if (report_end - report_start).days > 365:
            raise HTTPException(status_code=422, detail="Report range cannot exceed 366 days.")
        try:
            report = build_business_report(db, source_id, report_start, report_end)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        filename = f"autoinsight_business_report_{source_id.lower()}_{report_start}_{report_end}.csv"
        return Response(content=business_report_csv(report), media_type="text/csv; charset=utf-8",
                        headers={"Content-Disposition": f'attachment; filename="{filename}"',
                                 "Cache-Control": "no-store"})

    @app.get("/api/analytics/overview")
    def analytics_overview(db: Session = Depends(get_db)):
        return overview(db)

    @app.get("/api/analytics/trends")
    def analytics_trends(source_id: str = "AUTOINSIGHT_SYNTHETIC", db: Session = Depends(get_db)):
        if source_id != "AUTOINSIGHT_SYNTHETIC":
            raise HTTPException(status_code=422, detail="Unknown data source")
        return trends(db, source_id)

    @app.get("/api/analytics/categories")
    def analytics_categories(source_id: str = "AUTOINSIGHT_SYNTHETIC", db: Session = Depends(get_db)):
        if source_id != "AUTOINSIGHT_SYNTHETIC":
            raise HTTPException(status_code=422, detail="Unknown data source")
        return category_performance(db, source_id)

    @app.get("/api/pipeline/runs")
    def pipeline_runs(limit: int = Query(default=20, ge=1, le=100),
                      _: Customer = Depends(require_admin), db: Session = Depends(get_db)):
        rows = db.scalars(select(PipelineRun).order_by(PipelineRun.started_at.desc()).limit(min(limit, 100))).all()
        return [{"id": x.id, "run_type": x.run_type, "status": x.status,
                 "records_read": x.records_read, "records_loaded": x.records_loaded,
                 "records_updated": x.records_updated, "records_rejected": x.records_rejected, "duplicates_skipped": x.duplicates_skipped,
                 "duration_seconds": x.duration_seconds, "started_at": x.started_at.isoformat(),
                 "finished_at": x.finished_at.isoformat() if x.finished_at else None,
                 "message": x.message} for x in rows]

    @app.post("/api/admin/pipeline/run")
    def run_pipeline(_: Customer = Depends(require_admin), db: Session = Depends(get_db)):
        return run_incremental_pipeline(db)

    @app.post("/api/admin/olist/ingest")
    def ingest_olist(_: Customer = Depends(require_admin), db: Session = Depends(get_db)):
        if settings.app_env.lower() == "production":
            raise HTTPException(status_code=409, detail="Hosted Render filesystems are ephemeral. Run scripts/acquire_profile_ingest_olist.py locally with DATABASE_URL pointing to persistent Neon PostgreSQL.")
        try:
            from scripts.profile_olist_dataset import profile_dataset
            profile = profile_dataset(ROOT_DIR / "data" / "raw")
            result = ingest_olist_csvs(db)
            archive = archive_olist_source_files(db, ROOT_DIR / "data" / "raw", profile)
            return {"ingestion": result, "source_archive": archive}
        except FileNotFoundError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.get("/api/admin/olist/source-files")
    def admin_olist_source_files(_: Customer = Depends(require_admin), db: Session = Depends(get_db)):
        rows = db.scalars(select(OlistSourceArchive).where(
            OlistSourceArchive.source_id == "OLIST_HISTORICAL").order_by(OlistSourceArchive.file_name)).all()
        return [{"file_name": row.file_name, "sha256": row.sha256,
                 "row_count": row.row_count, "column_count": row.column_count,
                 "original_size_bytes": row.original_size_bytes,
                 "compressed_size_bytes": row.compressed_size_bytes,
                 "compression": row.compression, "acquired_at": row.acquired_at.isoformat()}
                for row in rows]

    @app.get("/api/admin/reports/business")
    def admin_business_report(source_id: str = Query("AUTOINSIGHT_SYNTHETIC"),
                              start_date: date | None = Query(None),
                              end_date: date | None = Query(None),
                              _: Customer = Depends(require_admin), db: Session = Depends(get_db)):
        report_end = end_date or date.today()
        report_start = start_date or (report_end - timedelta(days=29))
        try:
            return build_business_report(db, source_id, report_start, report_end)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.get("/api/admin/reports/business.csv")
    def admin_business_report_csv(source_id: str = Query("AUTOINSIGHT_SYNTHETIC"),
                                  start_date: date | None = Query(None),
                                  end_date: date | None = Query(None),
                                  _: Customer = Depends(require_admin), db: Session = Depends(get_db)):
        report_end = end_date or date.today()
        report_start = start_date or (report_end - timedelta(days=29))
        try:
            report = build_business_report(db, source_id, report_start, report_end)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        filename = f"autoinsight_business_report_{source_id.lower()}_{report_start}_{report_end}.csv"
        return Response(content=business_report_csv(report), media_type="text/csv; charset=utf-8",
                        headers={"Content-Disposition": f'attachment; filename="{filename}"'})

    @app.get("/api/admin/scheduler/config")
    def get_scheduled_transaction_config(_: Customer = Depends(require_admin), db: Session = Depends(get_db)):
        data = scheduled_config_payload(get_or_create_config(db))
        data["qstash_keys_configured"] = bool(settings.qstash_current_signing_key and settings.qstash_next_signing_key)
        data["qstash_destination_url"] = settings.qstash_destination_url or None
        return data

    @app.put("/api/admin/scheduler/config")
    def update_scheduled_transaction_config(payload: ScheduledTransactionConfigRequest,
                                             _: Customer = Depends(require_admin), db: Session = Depends(get_db)):
        try:
            config = save_scheduled_config(db, payload.model_dump())
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        data = scheduled_config_payload(config)
        data["qstash_keys_configured"] = bool(settings.qstash_current_signing_key and settings.qstash_next_signing_key)
        data["qstash_destination_url"] = settings.qstash_destination_url or None
        return data

    @app.get("/api/admin/scheduler/runs")
    def scheduled_transaction_runs(limit: int = Query(default=20, ge=1, le=100),
                                   _: Customer = Depends(require_admin), db: Session = Depends(get_db)):
        rows = db.scalars(select(ScheduledTransactionRun).order_by(ScheduledTransactionRun.started_at.desc()).limit(limit)).all()
        return [{"id": row.id, "period": row.scheduled_period, "frequency": row.schedule_frequency,
                 "status": row.status, "requested": row.requested_count, "created": row.created_count,
                 "payment_failed": row.payment_failed_count, "cancelled": row.cancelled_count,
                 "started_at": row.started_at.isoformat(),
                 "finished_at": row.finished_at.isoformat() if row.finished_at else None,
                 "message": row.message} for row in rows]

    @app.post("/api/scheduler/order-lifecycle")
    async def external_order_lifecycle(request: Request, db: Session = Depends(get_db)):
        if not settings.order_lifecycle_enabled:
            raise HTTPException(status_code=404, detail="Automatic order lifecycle is disabled.")
        destination = settings.order_lifecycle_destination_url.strip()
        signature = request.headers.get("Upstash-Signature")
        body = await request.body()
        if not destination or not verify_qstash_signature(signature, body, destination,
                settings.qstash_current_signing_key, settings.qstash_next_signing_key):
            raise HTTPException(status_code=401, detail="Invalid scheduler signature.")
        continuous_result = {"status": "disabled", "message": "Continuous synthetic orders are disabled."}
        if getattr(settings, "continuous_orders_enabled", False):
            from app.services.continuous_marketplace import generate_continuous_order
            continuous_result = generate_continuous_order(
                db, interval_minutes=getattr(settings, "continuous_order_interval_minutes", 30))
        lifecycle_result = process_due_order_lifecycle(
            db, settings.order_lifecycle_min_order_id, limit=40)
        # The same low-frequency signed callback also collects visitor checkouts
        # into analytics. This avoids a resident Render worker or public polling.
        pipeline_result = run_incremental_pipeline(db)
        return {"status": "success", "continuous_orders": continuous_result,
                "lifecycle": lifecycle_result,
                "pipeline": pipeline_result}

    @app.post("/api/scheduler/transactions")
    async def external_scheduled_transactions():
        raise HTTPException(status_code=410, detail="Recurring synthetic transaction schedules have been retired. Trigger a bounded batch manually from the administrator console.")

    @app.get("/api/admin/operations")
    def admin_operations(_: Customer = Depends(require_admin), db: Session = Depends(get_db)):
        data = operations(db)
        data["simulator"] = runtime.status()
        return data

    @app.get("/api/admin/marketplace/summary")
    def admin_marketplace_summary(_: Customer = Depends(require_admin), db: Session = Depends(get_db)):
        return marketplace_admin_summary(db)

    @app.get("/api/admin/inventory/restocks")
    def simulated_restock_history(limit: int = Query(default=20, ge=1, le=100),
                                  _: Customer = Depends(require_admin), db: Session = Depends(get_db)):
        rows = db.execute(select(Inventory, Product, SimulatedRestockEvent)
            .join(Product, Product.id == Inventory.product_id)
            .join(SimulatedRestockEvent, SimulatedRestockEvent.product_id == Product.id)
            .order_by(SimulatedRestockEvent.created_at.desc())
            .limit(limit)).all()
        return [{"sku": product.sku, "product": product.name, "quantity_added": event.quantity_added,
                 "quantity_before": event.quantity_before, "quantity_after": event.quantity_after,
                 "simulated": True, "created_at": event.created_at.isoformat()}
                for inventory, product, event in rows]

    @app.get("/api/admin/dashboard")
    def admin_dashboard_payload(source_id: str = Query("AUTOINSIGHT_SYNTHETIC"),
                                _: Customer = Depends(require_admin), db: Session = Depends(get_db)):
        if source_id != "AUTOINSIGHT_SYNTHETIC":
            raise HTTPException(status_code=422, detail="Unknown data source")
        result = overview(db)
        result["trends"] = trends(db, source_id)
        result["categories"] = category_performance(db, source_id)
        result["operations"] = operations(db)
        result["data_profile"] = profile_operational_data(db)
        selected = next((row for row in result["sources"] if row["source_id"] == source_id), {})
        result["analyst_briefing"] = analyst_briefing(selected, result["categories"], result["operations"])
        return result

    @app.get("/api/admin/simulator/status")
    def simulator_status(_: Customer = Depends(require_admin)):
        return runtime.status()

    @app.post("/api/admin/simulator/start")
    def simulator_start(payload: SimulationConfigRequest, _: Customer = Depends(require_admin)):
        raise HTTPException(status_code=410, detail="Continuous synthetic transaction generation has been retired. Use the administrator-only bounded batch control.")

    @app.post("/api/admin/simulator/stop")
    def simulator_stop(_: Customer = Depends(require_admin)):
        runtime.stop()
        return {"running": False, "message": "Continuous simulation is retired."}

    @app.post("/api/admin/simulator/batch")
    def simulator_batch(payload: SimulationBatchRequest, _: Customer = Depends(require_admin), db: Session = Depends(get_db)):
        rng = random.Random(payload.seed)
        customers = db.scalars(select(Customer).where(Customer.customer_code.like("CUS-SYN-%"),
            Customer.is_admin.is_(False), Customer.is_active.is_(True)).order_by(Customer.id).limit(500)).all()
        if not customers: raise HTTPException(status_code=409, detail="Synthetic customer profiles are missing. Reinitialise marketplace reference data first.")
        # Load the small catalogue once for the bounded request.
        catalog = db.scalars(select(Product).options(joinedload(Product.inventory)).where(Product.is_active.is_(True))).unique().all()
        if not catalog: raise HTTPException(status_code=409, detail="No active products are available.")
        created = failed = cancelled = 0
        quality_cases: list[tuple[str, str, str]] = []
        quality_rules = (
            ("SIMULATED_DUPLICATE_SOURCE_EVENT", "A duplicate source event was intentionally represented for quality-monitoring demonstration; the marketplace order remains unchanged."),
            ("SIMULATED_OPTIONAL_FIELD_GAP", "An optional source attribute gap was intentionally represented for quality-monitoring demonstration; the marketplace order remains unchanged."),
            ("SIMULATED_PAYMENT_REFERENCE_REVIEW", "A payment-reference review case was intentionally represented for quality-monitoring demonstration; the simulated payment remains unchanged."),
        )
        for _ in range(payload.count):
            customer = rng.choice(customers)
            try:
                order = make_simulated_order(db, customer, rng, payload.payment_failure_rate, catalog=catalog)
            except RuntimeError:
                db.rollback()
                break
            except HTTPException as exc:
                db.rollback()
                if exc.status_code == 409:
                    continue
                raise
            created += 1
            if order.status == "payment_failed":
                failed += 1
            elif rng.random() < payload.cancellation_rate:
                cancel_order(db, order)
                cancelled += 1
            if rng.random() < payload.quality_scenario_rate:
                rule, details = rng.choice(quality_rules)
                quality_cases.append((order.order_code, rule, details))
        if not created:
            raise HTTPException(status_code=409, detail="No orders were generated. Check that active products have inventory.")
        try:
            pipeline_result = run_incremental_pipeline(db)
        except Exception as exc:
            logger.exception("Post-batch analytics processing failed")
            pipeline_result = {"status": "failed", "message": f"{type(exc).__name__}: {str(exc)[:300]}"}
        if pipeline_result.get("status") == "success" and quality_cases:
            for record_key, rule, details in quality_cases:
                db.add(DataQualityIssue(pipeline_run_id=pipeline_result.get("run_id"),
                    source_id="AUTOINSIGHT_SYNTHETIC", severity="warning", rule_code=rule,
                    details=details, record_key=record_key))
            db.commit()
        return {"requested": payload.count, "created": created, "payment_failed": failed,
                "cancelled": cancelled, "quality_scenarios": len(quality_cases),
                "source_id": "AUTOINSIGHT_SYNTHETIC", "pipeline": pipeline_result,
                "note": "Admin-triggered live-dated synthetic batch. Orders remain valid; optional quality cases are explicitly marked training scenarios. No recurring order generation runs."}
    @app.post("/api/admin/simulator/scenario")
    def run_scenario(payload: ScenarioRequest, _: Customer = Depends(require_admin), db: Session = Depends(get_db)):
        scenario = payload.scenario
        if scenario in {"demand_spike", "payment_failure_spike", "cancellation_spike"}:
            rng = random.Random(payload.seed)
            customers = db.scalars(select(Customer).where(Customer.is_admin.is_(False), Customer.is_active.is_(True))).all()
            if not customers:
                raise HTTPException(status_code=409, detail="No active customer accounts exist; register a customer before running transaction scenarios")
            created = failed = cancelled = 0
            failure_rate = 0.45 if scenario == "payment_failure_spike" else 0.06
            cancel_rate = 0.35 if scenario == "cancellation_spike" else 0.04
            count = payload.volume if scenario != "demand_spike" else min(payload.volume * 2, 1000)
            for _ in range(count):
                try:
                    order = make_simulated_order(db, rng.choice(customers), rng, failure_rate)
                    created += 1
                    if order.status == "payment_failed": failed += 1
                    elif rng.random() < cancel_rate:
                        cancel_order(db, order); cancelled += 1
                except RuntimeError:
                    db.rollback(); break
            return {"scenario": scenario, "created": created, "payment_failed": failed,
                    "cancelled": cancelled, "note": "Synthetic scenario; outcomes are not real commercial activity."}
        if scenario == "stock_depletion":
            inventory = db.scalar(select(Inventory).order_by(Inventory.quantity_available.desc()).limit(1))
            if inventory is None: raise HTTPException(status_code=409, detail="No inventory records exist")
            product = db.get(Product, inventory.product_id)
            previous = inventory.quantity_available
            inventory.quantity_available = 0
            inventory.updated_at = utcnow()
            db.add(DataQualityIssue(source_id="AUTOINSIGHT_SYNTHETIC", severity="warning",
                                    rule_code="SIMULATED_STOCK_DEPLETION",
                                    details=f"Scenario depleted {product.name} stock from {previous} to zero.",
                                    record_key=product.sku))
            db.commit()
            return {"scenario": scenario, "product": product.name, "previous_stock": previous, "current_stock": 0}
        if scenario == "duplicate_input":
            existing = db.scalar(select(RawSourceRecord).where(RawSourceRecord.source_id == "AUTOINSIGHT_SYNTHETIC").limit(1))
            if existing is None: raise HTTPException(status_code=409, detail="Run the ETL pipeline once before the duplicate scenario")
            db.add(DataQualityIssue(source_id="AUTOINSIGHT_SYNTHETIC", severity="warning",
                                    rule_code="DUPLICATE_SOURCE_EVENT",
                                    details="The duplicate-detection scenario reused an existing source key; the original fact remains unique and no second fact was created.",
                                    record_key=existing.source_key))
            db.commit()
            return {"scenario": scenario, "detected": True, "action": "duplicate rejected; original retained"}
        if scenario == "missing_data":
            db.add(DataQualityIssue(source_id="AUTOINSIGHT_SYNTHETIC", severity="error",
                                    rule_code="MISSING_CUSTOMER_KEY",
                                    details="A controlled scenario omitted the required customer identifier; validation rejected it before an analytics fact could be created.",
                                    record_key=f"SCENARIO-{uuid.uuid4().hex[:8]}"))
            db.commit()
            return {"scenario": scenario, "detected": True, "action": "incomplete record rejected; no analytics fact created"}
        if scenario == "invalid_data":
            db.add(DataQualityIssue(source_id="AUTOINSIGHT_SYNTHETIC", severity="error",
                                    rule_code="INVALID_NEGATIVE_AMOUNT",
                                    details="A controlled scenario supplied a negative monetary amount; validation rejected it before an analytics fact could be created.",
                                    record_key=f"SCENARIO-{uuid.uuid4().hex[:8]}"))
            db.commit()
            return {"scenario": scenario, "detected": True, "action": "invalid record rejected; analytics facts unchanged"}
        if scenario == "delayed_processing":
            order = db.scalar(select(Order).where(Order.status.in_(["paid", "processing"])).order_by(Order.created_at).limit(1))
            if order is None: raise HTTPException(status_code=409, detail="No paid or processing order is available for the delay scenario")
            db.add(FulfillmentEvent(order_id=order.id, event_type="processing_delay_simulated",
                                    location="Scenario test environment"))
            db.add(DataQualityIssue(source_id="AUTOINSIGHT_SYNTHETIC", severity="warning",
                                    rule_code="SIMULATED_PROCESSING_DELAY",
                                    details="A controlled processing-delay event was attached to this order.",
                                    record_key=order.order_code))
            db.commit()
            return {"scenario": scenario, "order_code": order.order_code, "status": order.status}
        raise HTTPException(status_code=422, detail="Unsupported scenario")

    @app.get("/api/admin/customers")
    def admin_customers(_: Customer = Depends(require_admin), db: Session = Depends(get_db)):
        rows = db.scalars(select(Customer).order_by(Customer.created_at.desc()).limit(500)).all()
        return [{"id": x.id, "customer_code": x.customer_code, "full_name": x.full_name,
                 "email": x.email, "city": x.city, "state": x.state, "is_active": x.is_active,
                 "is_admin": x.is_admin,
                 "created_at": x.created_at.isoformat()} for x in rows]

    @app.get("/api/admin/sellers")
    def admin_sellers(_: Customer = Depends(require_admin), db: Session = Depends(get_db)):
        rows = db.scalars(select(Seller).order_by(Seller.seller_name)).all()
        return [{"id": x.id, "seller_code": x.seller_code, "seller_name": x.seller_name,
                 "city": x.city, "state": x.state, "is_active": x.is_active,
                 "fulfillment_profile": x.fulfillment_profile} for x in rows]

    @app.get("/api/admin/orders")
    def admin_orders(_: Customer = Depends(require_admin), db: Session = Depends(get_db)):
        rows = db.scalars(select(Order).options(joinedload(Order.items).joinedload(OrderItem.product),
                                                 joinedload(Order.payments)).order_by(Order.created_at.desc()).limit(300)).unique().all()
        return [{**_order_dict(x), "customer_name": x.customer.full_name if x.customer else "Unknown customer",
                 "customer_email": x.customer.email if x.customer else "",
                 "created_at": x.created_at.isoformat()} for x in rows]

    @app.post("/api/admin/orders/{order_id}/advance")
    def admin_advance_order(order_id: int, next_status: str = Query(...),
                            _: Customer = Depends(require_admin), db: Session = Depends(get_db)):
        order = db.get(Order, order_id)
        if not order: raise HTTPException(status_code=404, detail="Order not found")
        return _order_dict(advance_order_lifecycle(db, order, next_status))

    @app.get("/api/admin/products")
    def admin_products(_: Customer = Depends(require_admin), db: Session = Depends(get_db)):
        rows = db.scalars(select(Product).options(joinedload(Product.category), joinedload(Product.seller), joinedload(Product.inventory))).unique().all()
        return [_product_dict(x) for x in rows]


    @app.patch("/api/admin/products/{product_id}")
    def update_product(product_id: int, payload: ProductUpdate,
                       _: Customer = Depends(require_admin), db: Session = Depends(get_db)):
        product = db.get(Product, product_id)
        if product is None:
            raise HTTPException(status_code=404, detail="Product not found")
        changes = payload.model_dump(exclude_unset=True, exclude_none=True)
        if "sku" in changes and db.scalar(select(Product.id).where(Product.sku == changes["sku"], Product.id != product_id)):
            raise HTTPException(status_code=409, detail="SKU already exists")
        if "category_id" in changes and db.get(Category, changes["category_id"]) is None:
            raise HTTPException(status_code=422, detail="Category does not exist")
        if "seller_id" in changes:
            seller = db.get(Seller, changes["seller_id"])
            if seller is None or not seller.is_active:
                raise HTTPException(status_code=422, detail="An active seller is required")
        for key, value in changes.items():
            setattr(product, key, value)
        db.commit()
        db.refresh(product)
        return {"id": product.id, "sku": product.sku, "name": product.name, "is_active": product.is_active}

    @app.post("/api/admin/sellers")
    def create_seller(payload: SellerCreate, _: Customer = Depends(require_admin), db: Session = Depends(get_db)):
        if db.scalar(select(Seller.id).where(Seller.seller_code == payload.seller_code)):
            raise HTTPException(status_code=409, detail="Seller code already exists")
        seller = Seller(**payload.model_dump())
        db.add(seller)
        db.commit()
        db.refresh(seller)
        return {"id": seller.id, "seller_code": seller.seller_code, "seller_name": seller.seller_name}

    @app.patch("/api/admin/sellers/{seller_id}")
    def update_seller(seller_id: int, payload: SellerUpdate,
                      _: Customer = Depends(require_admin), db: Session = Depends(get_db)):
        seller = db.get(Seller, seller_id)
        if seller is None:
            raise HTTPException(status_code=404, detail="Seller not found")
        changes = payload.model_dump(exclude_unset=True, exclude_none=True)
        if changes.get("is_active") is False:
            active_products = db.scalar(select(func.count(Product.id)).where(
                Product.seller_id == seller_id, Product.is_active.is_(True))) or 0
            if active_products:
                raise HTTPException(status_code=409, detail="Deactivate the seller's active products before deactivating the seller")
        for key, value in changes.items():
            setattr(seller, key, value)
        db.commit()
        return {"id": seller.id, "seller_code": seller.seller_code, "seller_name": seller.seller_name,
                "is_active": seller.is_active, "fulfillment_profile": seller.fulfillment_profile}

    @app.patch("/api/admin/customers/{customer_id}/status")
    def update_customer_status(customer_id: int, payload: CustomerStatusUpdate,
                               administrator: Customer = Depends(require_admin), db: Session = Depends(get_db)):
        customer = db.get(Customer, customer_id)
        if customer is None:
            raise HTTPException(status_code=404, detail="Customer not found")
        if customer.id == administrator.id and not payload.is_active:
            raise HTTPException(status_code=409, detail="The active administrator cannot deactivate their own account")
        if customer.is_admin and not payload.is_active:
            active_admins = db.scalar(select(func.count(Customer.id)).where(
                Customer.is_admin.is_(True), Customer.is_active.is_(True))) or 0
            if active_admins <= 1:
                raise HTTPException(status_code=409, detail="At least one active administrator must remain")
        customer.is_active = payload.is_active
        db.commit()
        return {"id": customer.id, "email": customer.email, "is_active": customer.is_active}

    @app.get("/api/admin/payments")
    def admin_payments(_: Customer = Depends(require_admin), db: Session = Depends(get_db)):
        rows = db.scalars(select(Payment).options(joinedload(Payment.order)).order_by(Payment.created_at.desc()).limit(500)).all()
        return [{"payment_reference": x.payment_reference, "order_code": x.order.order_code if x.order else None,
                 "method": x.method, "amount": float(x.amount), "status": x.status,
                 "created_at": x.created_at.isoformat()} for x in rows]

    @app.post("/api/admin/products")
    def add_product(payload: ProductCreate, _: Customer = Depends(require_admin), db: Session = Depends(get_db)):
        if db.scalar(select(Product.id).where(Product.sku == payload.sku)):
            raise HTTPException(status_code=409, detail="SKU already exists")
        if not db.get(Category, payload.category_id) or not db.get(Seller, payload.seller_id):
            raise HTTPException(status_code=422, detail="A valid category and seller are required")
        product = Product(sku=payload.sku, name=payload.name, description=payload.description,
                          price=payload.price, image_key=payload.image_key,
                          category_id=payload.category_id, seller_id=payload.seller_id,
                          fulfillment_profile=payload.fulfillment_profile)
        db.add(product); db.flush()
        db.add(Inventory(product_id=product.id, quantity_available=payload.stock))
        db.commit(); db.refresh(product)
        return {"id": product.id, "sku": product.sku, "name": product.name}

    @app.patch("/api/admin/inventory/{product_id}")
    def update_inventory(product_id: int, payload: InventoryUpdate,
                         _: Customer = Depends(require_admin), db: Session = Depends(get_db)):
        inventory = db.scalar(select(Inventory).where(Inventory.product_id == product_id))
        if not inventory: raise HTTPException(status_code=404, detail="Inventory record not found")
        inventory.quantity_available = payload.quantity_available
        inventory.reorder_level = payload.reorder_level
        inventory.updated_at = utcnow()
        db.commit()
        return {"product_id": product_id, "quantity_available": inventory.quantity_available,
                "reorder_level": inventory.reorder_level}

    return app


app = create_app()
