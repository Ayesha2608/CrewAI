from io import StringIO

import pytest

from order_rescue.data import read_inventory, read_suppliers, read_orders, load_samples
from order_rescue.service import run_offline
from order_rescue.store import Store


def test_duplicate_inventory_is_rejected_instead_of_double_counted():
    with pytest.raises(ValueError, match="Duplicate"):
        read_inventory(StringIO("sku,available\nTEE,40\nTEE,30\n"))


def test_missing_columns_are_actionable():
    with pytest.raises(ValueError, match="stock"):
        read_suppliers(StringIO("supplier_id,name,sku\nA,Acme,TEE\n"))


def test_invalid_order_csv_is_rejected():
    with pytest.raises(ValueError):
        read_orders(StringIO("order_id,customer,sku,quantity,budget,deadline_days,units_per_day,production_cost_per_unit,delivery_days\nA,B,TEE,-1,100,2,10,1,1\n"))


def test_offline_result_is_labelled_and_persisted_with_decision(tmp_path):
    orders, inventory, suppliers = load_samples()
    result = run_offline(orders[0], inventory, suppliers, ["S-PRIMARY"])
    assert result.mode == "offline"
    assert result.recommended_plan_id is not None
    assert len(result.trace) == 5
    store = Store(tmp_path / "history.sqlite3")
    store.save(result)
    store.approve(result.run_id, result.recommended_plan_id)
    saved = store.history()[0]
    assert saved["approved_plan_id"] == result.recommended_plan_id
    assert store.get(result.run_id).order.order_id == orders[0].order_id


def test_cannot_approve_a_nonexistent_or_infeasible_plan(tmp_path):
    orders, inventory, suppliers = load_samples()
    orders[0].budget = 1
    result = run_offline(orders[0], inventory, suppliers, [])
    store = Store(tmp_path / "history.sqlite3")
    store.save(result)
    with pytest.raises(ValueError):
        store.approve(result.run_id, result.plans[0].plan_id)
    with pytest.raises(ValueError):
        store.approve(result.run_id, "invented")
