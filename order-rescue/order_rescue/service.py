from datetime import date
from time import perf_counter

from .engine import build_plans, select_plan
from .models import AgentNote, Recommendation, RunResult

ROLES = ["Order Analyst", "Inventory Analyst", "Supplier Researcher", "Production Planner", "Plan Reviewer"]
ASSUMPTIONS = [
    "One exact SKU and one replacement supplier per plan; no substitutions or split sourcing.",
    "Production starts after the entire material order arrives; capacity is reserved for this order.",
    "Calendar days, fixed lead times, USD; taxes and previously purchased stock costs are excluded.",
    "Supplier offers are dataset entries, not live quotes. Confirm availability before purchasing.",
]


def validate_recommendation(recommendation: Recommendation, plans):
    feasible = {p.plan_id for p in plans if p.feasible}
    if recommendation.plan_id is not None and recommendation.plan_id not in feasible:
        raise ValueError("The AI selected an unknown or infeasible plan. No recommendation was approved.")
    return recommendation


def run_offline(order, inventory, suppliers, excluded, planning_date=None):
    started = perf_counter()
    planning_date = planning_date or date.today()
    plans = build_plans(order, inventory, suppliers, excluded, planning_date)
    best = select_plan(plans)
    stock = next((row.available for row in inventory if row.sku == order.sku), 0)
    shortage = max(0, order.quantity - stock)
    rationale = (f"{best.supplier_name} is the lowest-cost feasible option at USD {best.total_cost:,.2f}, "
                 f"with {best.slack_days} calendar day(s) of deadline buffer." if best else
                 "No feasible plan exists in this dataset under the current constraints. Review the violations or change the inputs.")
    notes = [
        f"Order {order.order_id}: {order.quantity} units of {order.sku}, USD {order.budget:,.2f} budget, due in {order.deadline_days} calendar days.",
        f"Available: {stock}; allocated to this plan: {min(stock, order.quantity)}; purchase required: {shortage}.",
        f"Compared {len(plans)} candidate(s). Excluded supplier IDs: {', '.join(excluded) or 'none'}.",
        "Schedules include procurement, full-order production, and final delivery. All constraints are checked by Python.",
        rationale,
    ]
    return RunResult(mode="offline", order=order, planning_date=planning_date,
                     excluded_supplier_ids=excluded, plans=plans,
                     recommended_plan_id=best.plan_id if best else None, rationale=rationale,
                     caveats=ASSUMPTIONS, trace=[AgentNote(role=role, content=note) for role, note in zip(ROLES, notes)],
                     elapsed_seconds=round(perf_counter() - started, 3))
