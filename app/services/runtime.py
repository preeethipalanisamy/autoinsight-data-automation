from __future__ import annotations

import random
import threading
import time
from sqlalchemy import select
from app.core.config import settings
from app.core.database import SessionLocal
from app.models import Customer, Order, utcnow
from app.services.marketplace import advance_order_lifecycle, make_simulated_order
from app.services.pipeline import run_incremental_pipeline


class RuntimeController:
    def __init__(self):
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._wake = threading.Event()
        self._thread: threading.Thread | None = None
        self._enabled = False
        self._interval = settings.simulator_interval_seconds
        self._orders_per_tick = settings.simulator_orders_per_tick
        self._last_tick: str | None = None
        self._last_error: str | None = None

    def start(self, interval_seconds: int | None = None, orders_per_tick: int | None = None):
        with self._lock:
            if interval_seconds is not None: self._interval = interval_seconds
            if orders_per_tick is not None: self._orders_per_tick = orders_per_tick
            self._enabled = True
            self._last_error = None
            self._wake.set()
            if self._thread is None or not self._thread.is_alive():
                self._stop.clear()
                self._thread = threading.Thread(target=self._loop, daemon=True, name="autoinsight-simulator")
                self._thread.start()

    def stop(self):
        with self._lock:
            self._enabled = False
            self._wake.set()

    def shutdown(self):
        self._stop.set()
        self._wake.set()
        with self._lock:
            self._enabled = False

    def status(self):
        with self._lock:
            return {"running": self._enabled, "interval_seconds": self._interval,
                    "orders_per_tick": self._orders_per_tick, "last_tick": self._last_tick,
                    "last_error": self._last_error}

    def _loop(self):
        rng = random.Random()
        while not self._stop.is_set():
            with self._lock:
                enabled, interval, batch = self._enabled, self._interval, self._orders_per_tick
            if enabled:
                db = SessionLocal()
                try:
                    customers = db.scalars(select(Customer).where(Customer.is_admin.is_(False), Customer.is_active.is_(True))).all()
                    for _ in range(batch):
                        if not customers: break
                        make_simulated_order(db, rng.choice(customers), rng)
                    # Advance at most one stage for older open orders per scheduler tick.
                    open_orders = db.scalars(select(Order).where(Order.status.in_(["paid", "processing", "shipped"])).order_by(Order.created_at).limit(20)).all()
                    for order in open_orders:
                        try: advance_order_lifecycle(db, order)
                        except Exception: db.rollback()
                    self._last_tick = utcnow().isoformat()
                    self._last_error = None
                except Exception as exc:
                    db.rollback()
                    self._last_error = f"{type(exc).__name__}: {str(exc)[:300]}"
                finally:
                    db.close()
                self._wake.wait(interval)
                self._wake.clear()
            else:
                self._wake.wait(0.5)
                self._wake.clear()


class PipelineScheduler:
    def __init__(self, interval_seconds: int):
        self.interval_seconds = max(15, interval_seconds)
        self.stop_event = threading.Event()
        self.thread: threading.Thread | None = None
        self.last_error: str | None = None

    def start(self):
        if self.thread and self.thread.is_alive(): return
        self.stop_event.clear()
        self.thread = threading.Thread(target=self._loop, daemon=True, name="autoinsight-pipeline-scheduler")
        self.thread.start()

    def shutdown(self):
        self.stop_event.set()

    def _loop(self):
        while not self.stop_event.wait(self.interval_seconds):
            db = SessionLocal()
            try:
                run_incremental_pipeline(db)
                self.last_error = None
            except Exception as exc:
                self.last_error = f"{type(exc).__name__}: {str(exc)[:300]}"
            finally:
                db.close()


runtime = RuntimeController()
