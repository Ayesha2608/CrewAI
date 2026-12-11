"""Run with: python -m streamlit run app.py"""
import hashlib
import json
import os
from datetime import date
from io import StringIO
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st
from dotenv import load_dotenv
from pydantic import ValidationError

from order_rescue.data import DATA_DIR, load_samples, read_inventory, read_orders, read_suppliers
from order_rescue.models import Order
from order_rescue.progress import run_with_progress
from order_rescue.service import ASSUMPTIONS, run_offline
from order_rescue.store import Store

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env")
st.set_page_config(page_title="Order Rescue", page_icon="🧵", layout="wide")
st.markdown("""<style>
 .block-container {max-width:1200px;padding-top:2.4rem;padding-bottom:3rem;}
 h1 {font-weight:750;letter-spacing:-.035em;}
 h2,h3 {letter-spacing:-.02em;}
 [data-testid="stMetricValue"] {font-variant-numeric:tabular-nums;}
 .stButton button {min-height:44px;}
 button:focus-visible,a:focus-visible {outline:3px solid #12644f;outline-offset:3px;}
 ::selection {background:#c8e5da;color:#172c28;}
 @media(max-width:640px) {.block-container {padding-top:1.2rem;}}
 </style>""", unsafe_allow_html=True)


def read_upload(upload, reader):
    if upload.size > 2 * 1024 * 1024:
        raise ValueError("CSV files must be 2 MB or smaller.")
    try:
        return reader(StringIO(upload.getvalue().decode("utf-8-sig")))
    except UnicodeError as exc:
        raise ValueError("Save the CSV using UTF-8 encoding.") from exc


def fingerprint(order, inventory, suppliers, excluded, day, mode, model):
    payload = {"order": order.model_dump(mode="json"), "inventory": [x.model_dump(mode="json") for x in inventory],
               "suppliers": [x.model_dump(mode="json") for x in suppliers], "excluded": sorted(excluded),
               "day": day.isoformat(), "mode": mode, "model": model}
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


def plan_frame(plans):
    return pd.DataFrame([{"Plan ID": p.plan_id, "Supplier": p.supplier_name,
                          "Buy units": p.purchase_quantity, "Total / USD": float(p.total_cost),
                          "Ready in days": p.completion_days, "Deadline buffer": p.slack_days,
                          "Status": "Feasible" if p.feasible else "Blocked",
                          "Reason": "; ".join(p.violations)} for p in plans])


st.title("Order Rescue")
st.write("A supplier cancelled. Your customer's deadline didn't. Find a workable recovery plan.")
store = Store(os.getenv("ORDER_RESCUE_DB", str(ROOT / "storage" / "rescue.sqlite3")))
orders, inventory, suppliers = load_samples()

with st.sidebar:
    st.header("Workspace")
    mode = st.radio("Run mode", ["Offline demo", "Live CrewAI + Groq"], key="mode")
    st.caption("Offline uses Python rules only. Live runs five AI agents and requires internet and a Groq key.")
    if mode.startswith("Live"):
        st.caption("Groq key: " + ("configured" if os.getenv("GROQ_API_KEY", "").strip() not in ("", "your_groq_key_here") else "not configured"))
        st.caption("Keep your Groq account on its Free Plan. Limits can pause a run; no paid fallback is configured.")
    st.divider()
    st.subheader("Your data")
    st.caption("Optional CSVs replace the corresponding sample table. All amounts are USD.")
    uploads = [(st.file_uploader("Orders CSV", type="csv"), read_orders),
               (st.file_uploader("Inventory CSV", type="csv"), read_inventory),
               (st.file_uploader("Suppliers CSV", type="csv"), read_suppliers)]
    try:
        if uploads[0][0] is not None:
            orders = read_upload(*uploads[0])
        if uploads[1][0] is not None:
            inventory = read_upload(*uploads[1])
        if uploads[2][0] is not None:
            suppliers = read_upload(*uploads[2])
    except ValueError as exc:
        st.error(str(exc))
        st.stop()
    with st.expander("Download CSV templates"):
        for filename in ("orders.csv", "inventory.csv", "suppliers.csv"):
            st.download_button(filename, (DATA_DIR / filename).read_bytes(), filename, "text/csv", key=filename)

plan_tab, data_tab, history_tab, guide_tab = st.tabs(["Rescue workspace", "Source data", "Run history", "How it works"])
with plan_tab:
    left, right = st.columns([3, 2], gap="large")
    with left:
        st.subheader("The order")
        selected = st.selectbox("Choose an order", range(len(orders)),
                                format_func=lambda i: f"{orders[i].order_id} · {orders[i].customer}")
        source = orders[selected]
        source_signature = source.model_dump_json()
        if st.session_state.get("source_signature") != source_signature:
            for field in ("quantity", "budget", "deadline_days", "units_per_day", "production_cost_per_unit", "delivery_days"):
                value = getattr(source, field)
                st.session_state[field] = float(value) if field in ("budget", "production_cost_per_unit") else value
            st.session_state["source_signature"] = source_signature
        a, b, c = st.columns(3)
        quantity = a.number_input("Units ordered", min_value=1, max_value=100000, step=10, key="quantity")
        budget = b.number_input("Budget / USD", min_value=0.01, max_value=100000000.0, step=50.0, key="budget")
        deadline = c.number_input("Due in calendar days", min_value=0, max_value=365, step=1, key="deadline_days")
        st.caption(f"Exact SKU: {source.sku}. Budget covers new materials, supplier shipping, and production.")
        with st.expander("Production assumptions"):
            capacity = st.number_input("Production capacity / units per day", min_value=1, max_value=100000, key="units_per_day")
            production_cost = st.number_input("Production cost / USD per unit", min_value=0.0, max_value=100000.0, step=0.25, key="production_cost_per_unit")
            delivery = st.number_input("Customer delivery / calendar days", min_value=0, max_value=60, key="delivery_days")
            day = st.date_input("Planning date", value=date.today())
    with right:
        st.subheader("The disruption")
        eligible = [s for s in suppliers if s.sku == source.sku]
        names = {s.supplier_id: s.name for s in eligible}
        # SKU-specific state prevents exclusions leaking into a different product.
        excluded = st.multiselect("Unavailable or rejected suppliers", list(names),
                                  default=["S-PRIMARY"] if "S-PRIMARY" in names else [],
                                  format_func=lambda sid: names[sid], key=f"excluded-{source.sku}")
        st.write("Exclude a supplier to simulate a cancellation, or reject an option and run the plan again.")
        available = next((row.available for row in inventory if row.sku == source.sku), 0)
        st.caption(f"On hand: {available} units · To source: {max(0, quantity - available)} units")
    try:
        order = Order(**{**source.model_dump(), "quantity": quantity, "budget": str(budget),
                         "deadline_days": deadline, "units_per_day": capacity,
                         "production_cost_per_unit": str(production_cost), "delivery_days": delivery})
    except ValidationError as exc:
        st.error(f"Check order inputs: {exc.errors()[0]['msg']}")
        st.stop()
    model = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")
    current_fingerprint = fingerprint(order, inventory, suppliers, excluded, day, mode, model)
    if st.button("Find rescue plans", type="primary", key="run"):
        # Never let a failed new run leave an earlier plan available for approval.
        st.session_state.pop("result", None)
        st.session_state.pop("result_fingerprint", None)
        st.session_state.pop("approval", None)
        try:
            with st.status("Evaluating recovery options…", expanded=True) as status:
                if mode == "Offline demo":
                    result = run_offline(order, inventory, suppliers, excluded, day)
                    st.write("Python checked stock, cost, and the complete delivery schedule.")
                else:
                    from order_rescue.live import run_live
                    result = run_with_progress(
                        lambda report: run_live(order, inventory, suppliers, excluded, day, on_progress=report),
                        st.write,
                    )
                store.save(result)
                st.session_state["result"] = result
                st.session_state["result_fingerprint"] = current_fingerprint
                status.update(label="Recovery analysis saved", state="complete", expanded=False)
        except Exception as exc:
            # Provider errors can include request headers. Never display their raw text.
            if isinstance(exc, ValueError) and "GROQ_API_KEY" in str(exc):
                message = "Add GROQ_API_KEY to .env, then restart Streamlit. Offline demo works without a key."
            elif "429" in str(exc) or "rate_limit" in str(exc).lower():
                message = "Groq's free-plan limit was reached. Wait for your account limit to reset, then retry, or use Offline demo."
            elif isinstance(exc, ImportError):
                message = "A required package is missing. Run python -m pip install -r requirements.txt in your VS Code terminal."
            else:
                message = (f"The run could not finish ({type(exc).__name__}). Check your connection, Groq key and model availability, "
                           "or try Offline demo. No new plan was approved.")
            st.error(message)

    result = st.session_state.get("result")
    if result is None:
        st.info("Start with the sample order. Everyday Supply is already marked unavailable. Choose Find rescue plans to compare replacements.")
    else:
        stale = st.session_state.get("result_fingerprint") != current_fingerprint
        if stale:
            st.warning("Inputs changed. These results belong to the previous run. Run again before approving a plan.")
        st.divider()
        st.subheader("Recovery options")
        st.caption(("OFFLINE DEMO · Deterministic rules; no AI calls were made." if result.mode == "offline" else
                    "LIVE RUN · Five CrewAI agents using Groq.") + f" Analysis time: {result.elapsed_seconds:.1f}s.")
        feasible = [p for p in result.plans if p.feasible]
        recommendation = next((p for p in result.plans if p.plan_id == result.recommended_plan_id), None)
        if recommendation:
            st.success(f"Recommended: {recommendation.supplier_name} · USD {recommendation.total_cost:,.2f} · ready {recommendation.completion_date:%d %b %Y}")
        elif feasible:
            st.warning("The reviewer withheld a recommendation. Feasible candidates remain available for human review.")
        else:
            st.warning("No feasible recovery plan under these constraints.")
        st.write(result.rationale)
        if result.plans:
            frame = plan_frame(result.plans)
            st.dataframe(frame, hide_index=True, width="stretch")
            st.download_button("Download plan comparison / CSV", frame.to_csv(index=False), "rescue-plans.csv", "text/csv")
        else:
            st.info("No matching suppliers remain. Include a supplier, upload more offers, or check the SKU in your inventory and supplier files.")
        if feasible:
            ids = [p.plan_id for p in feasible]
            chosen_id = st.selectbox("Review a feasible plan", ids,
                                     index=ids.index(recommendation.plan_id) if recommendation else 0,
                                     format_func=lambda pid: next(p.supplier_name for p in feasible if p.plan_id == pid),
                                     key=f"chosen-{result.run_id}")
            chosen = next(p for p in feasible if p.plan_id == chosen_id)
            a, b, c = st.columns(3)
            a.metric("New materials + supplier shipping", f"USD {chosen.material_cost + chosen.shipping_cost:,.2f}")
            b.metric("Production", f"USD {chosen.production_cost:,.2f}")
            c.metric("Budget remaining", f"USD {result.order.budget - chosen.total_cost:,.2f}")
            stages = []
            cursor = 0
            for label, duration in [("Procurement", chosen.lead_days), ("Production", chosen.production_days), ("Customer delivery", chosen.delivery_days)]:
                stages.append({"Stage": label, "Start": cursor, "End": cursor + duration, "Duration": duration})
                cursor += duration
            chart = alt.Chart(pd.DataFrame(stages)).mark_bar(cornerRadiusEnd=3, color="#12644F").encode(
                x=alt.X("Start:Q", title="Calendar days from planning date", scale=alt.Scale(domain=[0, max(1, result.order.deadline_days, cursor)])),
                x2="End:Q", y=alt.Y("Stage:N", sort=[s["Stage"] for s in stages], title=None),
                tooltip=["Stage", "Start", "End", "Duration"],
            ).properties(height=160)
            st.altair_chart(chart, width="stretch")
            st.caption("Production begins when all materials arrive. Zero-day stages have no visible bar.")
            if st.button("Approve this plan", disabled=stale, key="approve"):
                store.approve(result.run_id, chosen_id)
                st.session_state["approval"] = (result.run_id, chosen_id)
            if st.session_state.get("approval") == (result.run_id, chosen_id):
                st.success("Approval recorded locally. No supplier was contacted and no purchase was placed.")
        with st.expander("Agent handoffs" if result.mode == "live" else "Offline workflow walkthrough"):
            for note in result.trace:
                st.markdown(f"**{note.role}**")
                st.text(note.content)
        with st.expander("Assumptions and review notes"):
            for caveat in result.caveats:
                st.write("• " + caveat)
        st.download_button("Download full run / JSON", result.model_dump_json(indent=2), "rescue-run.json", "application/json")

with data_tab:
    st.subheader("Evidence behind the plans")
    st.caption("Bundled examples are fictional. Upload your CSVs in the sidebar to replace them.")
    for label, records in [("Orders", orders), ("Inventory", inventory), ("Supplier offers", suppliers)]:
        st.markdown(f"**{label}**")
        st.dataframe(pd.DataFrame([x.model_dump(mode="json") for x in records]), hide_index=True, width="stretch")
with history_tab:
    st.subheader("Saved runs and approvals")
    history = store.history()
    if history:
        st.dataframe(pd.DataFrame(history), hide_index=True, width="stretch")
        history_id = st.selectbox("Export a saved run", [row["run_id"] for row in history])
        st.download_button("Download saved snapshot", store.get(history_id).model_dump_json(indent=2), "saved-rescue-run.json", "application/json")
    else:
        st.info("Completed analyses will appear here. Approval records are stored locally in SQLite.")
with guide_tab:
    st.subheader("Five specialists, one checked decision")
    st.markdown("""
1. **Order Analyst** identifies the order's hard requirements.
2. **Inventory Analyst** determines what stock can cover and what is missing.
3. **Supplier Researcher** compares the provided replacement offers.
4. **Production Planner** proposes a schedule and explains the trade-offs.
5. **Plan Reviewer** challenges the proposal before you decide.

In live mode, a CrewAI Flow first calculates candidates, then runs a sequential crew with explicit task handoffs, then validates the final recommendation. Python rejects unknown or infeasible plan IDs. You control the final approval.

In offline mode, ordinary Python rules calculate and explain the results. It is a working demonstration of the business logic, **not an AI-agent execution**.
""")
    for assumption in ASSUMPTIONS:
        st.write("• " + assumption)
    st.caption("Approvals record a decision only. This prototype does not reserve stock, send messages, or place orders.")
