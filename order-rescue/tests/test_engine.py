from datetime import date
from decimal import Decimal

import pytest

from order_rescue.models import Inventory, Order, Supplier
from order_rescue.engine import build_plans, select_plan


@pytest.fixture
def order():
    return Order(order_id="TEST-1", customer="Campus", sku="TEE", quantity=200,
                 budget=Decimal("1300"), deadline_days=6, units_per_day=100,
                 production_cost_per_unit=Decimal("1.25"), delivery_days=1)


@pytest.fixture
def inventory():
    return [Inventory(sku="TEE", available=40)]


def supplier(**changes):
    values = dict(supplier_id="FAST", name="Fast", sku="TEE", stock=500,
                  unit_cost="5", shipping_cost="25", lead_days=2)
    values.update(changes)
    return Supplier(**values)


def test_cost_accounts_for_existing_stock_and_whole_order_production(order, inventory):
    plan = build_plans(order, inventory, [supplier()], [], date(2026, 1, 1))[0]
    assert plan.purchase_quantity == 160
    assert plan.total_cost == Decimal("1075.00")
    assert plan.completion_days == 5
    assert plan.completion_date == date(2026, 1, 6)
    assert plan.feasible


@pytest.mark.parametrize("changes,reason", [
    ({"stock": 159}, "stock"),
    ({"lead_days": 4}, "deadline"),
    ({"unit_cost": "9"}, "budget"),
])
def test_infeasible_plans_report_the_failed_constraint(order, inventory, changes, reason):
    plans = build_plans(order, inventory, [supplier(**changes)], [], date(2026, 1, 1))
    assert not plans[0].feasible
    assert any(reason in violation.lower() for violation in plans[0].violations)
    assert select_plan(plans) is None


def test_cancelled_and_wrong_sku_suppliers_are_excluded(order, inventory):
    plans = build_plans(order, inventory,
                        [supplier(), supplier(supplier_id="OTHER", sku="MUG")],
                        ["FAST"], date(2026, 1, 1))
    assert plans == []


def test_inventory_only_has_no_supplier_cost_or_lead_time(order):
    plan = build_plans(order, [Inventory(sku="TEE", available=250)], [], [], date(2026, 1, 1))[0]
    assert plan.supplier_id is None
    assert plan.purchase_quantity == 0
    assert plan.total_cost == Decimal("250.00")
    assert plan.completion_days == 3
    assert plan.feasible


def test_exact_deadline_and_budget_are_allowed(order, inventory):
    order.budget = Decimal("1075")
    order.deadline_days = 5
    assert build_plans(order, inventory, [supplier()], [], date(2026, 1, 1))[0].feasible


def test_production_rounds_up_partial_days(order, inventory):
    order.quantity = 201
    assert build_plans(order, inventory, [supplier()], [], date(2026, 1, 1))[0].completion_days == 6


def test_cheapest_feasible_plan_wins_not_cheapest_late_plan(order, inventory):
    plans = build_plans(order, inventory, [supplier(), supplier(supplier_id="LATE", unit_cost="1", lead_days=8)], [], date(2026, 1, 1))
    assert select_plan(plans).supplier_id == "FAST"


def test_rejects_invalid_numeric_input():
    with pytest.raises(ValueError):
        supplier(unit_cost="NaN")
    with pytest.raises(ValueError):
        supplier(stock=-1)
