"""Money and feasibility are computed here, never delegated to an LLM."""
from datetime import date, timedelta
from decimal import Decimal
from math import ceil

from .models import Inventory, Order, Plan, Supplier


def build_plans(order: Order, inventory: list[Inventory], suppliers: list[Supplier],
                excluded: list[str], planning_date: date) -> list[Plan]:
    stock = next((item.available for item in inventory if item.sku == order.sku), 0)
    stock_used = min(order.quantity, stock)
    shortage = order.quantity - stock_used
    production_days = ceil(order.quantity / order.units_per_day)
    production_cost = order.production_cost_per_unit * order.quantity
    candidates = [s for s in suppliers if s.sku == order.sku and s.supplier_id not in excluded]
    if shortage == 0:
        candidates = [None]
    plans = []
    for source in candidates:
        material = source.unit_cost * shortage if source else Decimal(0)
        shipping = source.shipping_cost if source else Decimal(0)
        lead = source.lead_days if source else 0
        total = (material + shipping + production_cost).quantize(Decimal("0.01"))
        days = lead + production_days + order.delivery_days
        violations = []
        if source and source.stock < shortage:
            violations.append(f"Supplier stock is {source.stock}; {shortage} units are needed.")
        if total > order.budget:
            violations.append(f"Budget exceeded by USD {total - order.budget:,.2f}.")
        if days > order.deadline_days:
            violations.append(f"Deadline missed by {days - order.deadline_days} calendar day(s).")
        plans.append(Plan(
            plan_id=f"PLAN-{source.supplier_id}" if source else "PLAN-INVENTORY",
            supplier_id=source.supplier_id if source else None,
            supplier_name=source.name if source else "Existing inventory",
            stock_used=stock_used, purchase_quantity=shortage, material_cost=material,
            production_cost=production_cost, shipping_cost=shipping, total_cost=total,
            lead_days=lead, production_days=production_days, delivery_days=order.delivery_days,
            completion_days=days, completion_date=planning_date + timedelta(days=days),
            slack_days=order.deadline_days - days, feasible=not violations, violations=violations,
        ))
    return sorted(plans, key=lambda p: (not p.feasible, p.total_cost, p.completion_days, p.plan_id))


def select_plan(plans: list[Plan]) -> Plan | None:
    feasible = [plan for plan in plans if plan.feasible]
    return min(feasible, key=lambda p: (p.total_cost, p.completion_days, p.plan_id)) if feasible else None
