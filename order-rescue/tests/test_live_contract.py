import pytest

from order_rescue.data import load_samples
from order_rescue.models import Recommendation
from order_rescue.service import run_offline, validate_recommendation


def test_reviewer_cannot_invent_a_supplier_plan():
    orders, inventory, suppliers = load_samples()
    result = run_offline(orders[0], inventory, suppliers, [])
    with pytest.raises(ValueError, match="unknown or infeasible"):
        validate_recommendation(Recommendation(plan_id="PLAN-INVENTED", rationale="Cheaper"), result.plans)


def test_reviewer_cannot_recommend_a_late_plan():
    orders, inventory, suppliers = load_samples()
    result = run_offline(orders[0], inventory, suppliers, [])
    with pytest.raises(ValueError, match="unknown or infeasible"):
        validate_recommendation(Recommendation(plan_id="PLAN-S-VALUE", rationale="Cheap"), result.plans)


def test_reviewer_can_withhold_a_recommendation():
    recommendation = Recommendation(plan_id=None, rationale="Needs human clarification")
    assert validate_recommendation(recommendation, []).plan_id is None


def test_missing_groq_key_fails_before_any_network_call(monkeypatch):
    from order_rescue.live import run_live
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    orders, inventory, suppliers = load_samples()
    with pytest.raises(ValueError, match="GROQ_API_KEY"):
        run_live(orders[0], inventory, suppliers, [])
