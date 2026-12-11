from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True, str_strip_whitespace=True)


class Order(Record):
    order_id: str = Field(min_length=1, max_length=60)
    customer: str = Field(min_length=1, max_length=100)
    sku: str = Field(min_length=1, max_length=60)
    quantity: int = Field(gt=0, le=100000)
    budget: Decimal = Field(gt=0, le=100000000, max_digits=12, decimal_places=2)
    deadline_days: int = Field(ge=0, le=365)
    units_per_day: int = Field(gt=0, le=100000)
    production_cost_per_unit: Decimal = Field(ge=0, le=100000, max_digits=10, decimal_places=2)
    delivery_days: int = Field(ge=0, le=60)


class Inventory(Record):
    sku: str = Field(min_length=1, max_length=60)
    available: int = Field(ge=0, le=1000000)


class Supplier(Record):
    supplier_id: str = Field(min_length=1, max_length=60)
    name: str = Field(min_length=1, max_length=100)
    sku: str = Field(min_length=1, max_length=60)
    stock: int = Field(ge=0, le=1000000)
    unit_cost: Decimal = Field(ge=0, le=100000, max_digits=10, decimal_places=2)
    shipping_cost: Decimal = Field(ge=0, le=100000, max_digits=10, decimal_places=2)
    lead_days: int = Field(ge=0, le=365)


class Plan(Record):
    plan_id: str
    supplier_id: str | None
    supplier_name: str
    stock_used: int
    purchase_quantity: int
    material_cost: Decimal
    production_cost: Decimal
    shipping_cost: Decimal
    total_cost: Decimal
    lead_days: int
    production_days: int
    delivery_days: int
    completion_days: int
    completion_date: date
    slack_days: int
    feasible: bool
    violations: list[str] = Field(default_factory=list)


class AgentNote(Record):
    role: str
    content: str


class Recommendation(Record):
    plan_id: str | None = None
    rationale: str = Field(min_length=1, max_length=3000)
    caveats: list[str] = Field(default_factory=list, max_length=10)


class RunResult(Record):
    run_id: str = Field(default_factory=lambda: str(uuid4()))
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    mode: Literal["offline", "live"]
    order: Order
    planning_date: date
    excluded_supplier_ids: list[str]
    plans: list[Plan]
    recommended_plan_id: str | None
    rationale: str
    caveats: list[str] = Field(default_factory=list)
    trace: list[AgentNote] = Field(default_factory=list)
    elapsed_seconds: float = 0
