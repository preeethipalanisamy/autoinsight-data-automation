from __future__ import annotations
from pydantic import BaseModel, Field, field_validator


class RegisterRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    email: str
    password: str = Field(min_length=10, max_length=128)
    city: str = Field(default="Bengaluru", max_length=100)
    state: str = Field(default="Karnataka", max_length=80)

    @field_validator("email")
    @classmethod
    def valid_email(cls, value: str) -> str:
        value = value.strip().lower()
        if "@" not in value or "." not in value.rsplit("@", 1)[-1]:
            raise ValueError("A valid email address is required")
        return value


class LoginRequest(BaseModel):
    email: str
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def valid_email(cls, value: str) -> str:
        value = value.strip().lower()
        if "@" not in value or "." not in value.rsplit("@", 1)[-1]:
            raise ValueError("A valid email address is required")
        return value


class CartLine(BaseModel):
    product_id: int = Field(gt=0)
    quantity: int = Field(gt=0, le=25)


class CheckoutRequest(BaseModel):
    items: list[CartLine] = Field(min_length=1, max_length=30)
    payment_method: str = Field(default="simulated_card", pattern="^(simulated_card|upi_simulation|cash_simulation)$")
    simulated_payment_outcome: str = Field(default="success", pattern="^(success|failure)$")


class ProductCreate(BaseModel):
    sku: str = Field(min_length=3, max_length=40)
    name: str = Field(min_length=2, max_length=160)
    description: str = ""
    price: float = Field(gt=0)
    category_id: int = Field(gt=0)
    seller_id: int = Field(gt=0)
    stock: int = Field(ge=0)
    image_key: str = "box"
    fulfillment_profile: str = Field(default="standard", pattern="^(standard|fragile|bulky|made_to_order)$")


class SimulationBatchRequest(BaseModel):
    count: int = Field(default=50, ge=1, le=250)
    period: str = Field(default="daily", pattern="^(daily|weekly|monthly)$")
    period_start: str | None = Field(default=None, pattern="^\\d{4}-\\d{2}-\\d{2}$")
    payment_failure_rate: float = Field(default=0.06, ge=0, le=1)
    cancellation_rate: float = Field(default=0.04, ge=0, le=1)
    seed: int | None = None


class SimulationConfigRequest(BaseModel):
    interval_seconds: int = Field(default=10, ge=2, le=3600)
    orders_per_tick: int = Field(default=1, ge=1, le=100)


class InventoryUpdate(BaseModel):
    quantity_available: int = Field(ge=0)
    reorder_level: int = Field(default=5, ge=0)


class ScenarioRequest(BaseModel):
    scenario: str = Field(pattern="^(demand_spike|payment_failure_spike|cancellation_spike|stock_depletion|duplicate_input|missing_data|invalid_data|delayed_processing)$")
    volume: int = Field(default=25, ge=1, le=250)
    seed: int | None = None


class ProductUpdate(BaseModel):
    sku: str | None = Field(default=None, min_length=3, max_length=40)
    name: str | None = Field(default=None, min_length=2, max_length=160)
    description: str | None = None
    price: float | None = Field(default=None, gt=0)
    category_id: int | None = Field(default=None, gt=0)
    seller_id: int | None = Field(default=None, gt=0)
    is_active: bool | None = None
    fulfillment_profile: str | None = Field(default=None, pattern="^(standard|fragile|bulky|made_to_order)$")


class SellerCreate(BaseModel):
    seller_code: str = Field(min_length=3, max_length=36)
    seller_name: str = Field(min_length=2, max_length=120)
    city: str = Field(min_length=2, max_length=100)
    state: str = Field(min_length=2, max_length=80)
    fulfillment_profile: str = Field(default="standard", pattern="^(express|standard|economy)$")


class SellerUpdate(BaseModel):
    seller_name: str | None = Field(default=None, min_length=2, max_length=120)
    city: str | None = Field(default=None, min_length=2, max_length=100)
    state: str | None = Field(default=None, min_length=2, max_length=80)
    is_active: bool | None = None
    fulfillment_profile: str | None = Field(default=None, pattern="^(express|standard|economy)$")


class CustomerStatusUpdate(BaseModel):
    is_active: bool


class ScheduledTransactionConfigRequest(BaseModel):
    enabled: bool = False
    frequency: str = Field(default="daily", pattern="^(daily|weekly)$")
    timezone: str = Field(default="Asia/Kolkata", min_length=1, max_length=64)
    run_at: str = Field(default="09:00", pattern="^(?:[01]\\d|2[0-3]):[0-5]\\d$")
    weekday: int = Field(default=0, ge=0, le=6)
    batch_size: int = Field(default=10, ge=1, le=25)
    payment_failure_rate: float = Field(default=0.06, ge=0, le=0.5)
    cancellation_rate: float = Field(default=0.04, ge=0, le=0.5)
