# Order Rescue

A CrewAI multi-agent project that helps a fictional print shop recover an order after a supplier cancels. Built for local development and presentation in **VS Code**.

## What is included

- Five CrewAI agents with explicit sequential task handoffs.
- A CrewAI Flow: compute candidates → run agents → validate the recommendation.
- Groq-hosted inference with no OpenAI API key and no paid-provider fallback.
- A working offline demo that makes **no AI calls**.
- Streamlit dashboard, CSV uploads, supplier cancellation controls, cost comparison, and schedule chart.
- Deterministic stock, cost, capacity, and deadline checks using Decimal for money.
- Human approval records and immutable analysis snapshots in local SQLite.
- JSON/CSV exports and tests for feasibility, persistence, agent-output validation, and UI behavior.

## Start in VS Code on Windows

Install **Python 3.12** and the VS Code Python extension. Open this `order-rescue` folder using **File → Open Folder**. Open **Terminal → New Terminal** and run:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe -m streamlit run app.py
```

These commands do not require PowerShell activation or a change to execution policy. If you already created `.env`, keep it instead of copying over it.

Open the local URL printed by Streamlit, normally `http://localhost:8501`. **Offline demo** is selected by default and works without an API key. Click **Find rescue plans**.

For a smaller offline-only installation, substitute `requirements-demo.txt` for `requirements.txt`. Install the full requirements later to enable CrewAI.

In VS Code, use **Python: Select Interpreter** and choose `.venv\Scripts\python.exe`. You can then press **F5** with the supplied Streamlit launch configuration.

## Enable live CrewAI + Groq

1. Create a Groq account and key: https://console.groq.com/keys
2. Remain on Groq's **Free Plan** for free-tier use. The application cannot enforce your account's billing plan.
3. Edit your local `.env`:

```dotenv
GROQ_API_KEY=your_actual_groq_key
GROQ_MODEL=openai/gpt-oss-20b
```

4. Restart Streamlit after changing `.env`.
5. Select **Live CrewAI + Groq**, then click **Find rescue plans**.

The model is hosted by **Groq**. `openai/gpt-oss-20b` is its model identifier; it does not require an OpenAI account or paid OpenAI API. CrewAI's native OpenAI-compatible transport sends requests only to `https://api.groq.com/openai/v1` with your Groq key. All five agents use that explicitly configured LLM; memory and extra model-based planning are disabled.

Groq availability and limits can change. Check https://console.groq.com/docs/models and your account limits. Set `GROQ_MODEL` to a compatible text/tool-calling model available to your account. The current code also asks for low reasoning effort; if choosing a model without that parameter, remove `reasoning_effort` from `order_rescue/live.py`.

Live runs are paced to three requests per minute, so expect several minutes. Agent iterations are bounded, automatic provider retries are disabled, and a rate-limit failure becomes a visible error. Retry after the limit resets or switch to Offline demo. No fallback silently spends money elsewhere. Your selected order and candidate evidence are sent to Groq in live mode; offline mode stays local.

Never commit or share `.env`. It is excluded by `.gitignore`. No key belongs in the Python source.

## Suggested demonstration

1. Keep `ORD-200` selected: 200 shirts, USD 1,300 budget, due in six calendar days.
2. `Everyday Supply` is already excluded, simulating its cancellation.
3. Run Offline demo. **City Wholesale** costs **USD 1,035**, needs **160 new units**, and finishes in **five calendar days**.
4. Compare Rapid Textile: USD 1,160, four days. It costs more but provides more deadline buffer.
5. Notice Value Warehouse is cheaper but late, and Neighbourhood Stock has insufficient stock.
6. Exclude City Wholesale too. The previous results become stale and cannot be approved. Run again to find the next option.
7. Lower the budget to USD 1 to demonstrate an honest no-feasible-plan result.
8. Restore the original inputs, run live mode with your key, and expand **Agent handoffs** to show the real multi-agent outputs.
9. Approve a feasible plan and inspect **Run history**. Approval is a local decision record only.

## How the agents collaborate

| Agent | Responsibility | Handoff |
|---|---|---|
| Order Analyst | Identify customer requirements and disruption | Requirements summary |
| Inventory Analyst | Explain allocation and shortage | Procurement requirement |
| Supplier Researcher | Compare offers from the supplied dataset | Ranked alternatives and exclusions |
| Production Planner | Propose an executable candidate | Candidate ID and trade-offs |
| Plan Reviewer | Challenge the proposal | Validated recommendation JSON |

Tasks receive the previous one or two task outputs plus a compact common evidence snapshot. Planner and Reviewer can call the read-only `check_candidate` tool. The final plan ID must belong to the feasible candidate set. The reviewer may withhold a recommendation. Humans can approve any feasible candidate shown in the dashboard.

This is a **hybrid system**: Python enumerates and verifies plans; agents interpret, compare, and review them. The agents do not invent prices or perform authoritative scheduling arithmetic. Offline mode uses the same engine and a cheapest-feasible rule; its displayed walkthrough is not AI output.

## Scope and assumptions

- One order and exact SKU at a time; no material substitutions or split sourcing.
- One supplier offer per supplier ID; one inventory entry per SKU.
- Full production begins after all purchased material arrives. Production capacity is reserved for this order.
- Calendar days, fixed lead times, no weekends/holidays or uncertainty model.
- Incremental budget = new materials + supplier shipping + production for the full order. Existing stock's sunk cost, tax, and a separate final-delivery charge are not included.
- All amounts are **USD**, consistently across UI and datasets.
- Supplier data is fictional or user-uploaded, not a live quote. At most 100 rows per CSV; AI receives the first eight ranked candidates to bound prompt size. All candidates remain visible in the UI.
- Approving does not reserve stock, modify source tables, contact suppliers, or place purchases. Repeated orders must not be treated as a shared inventory reservation system.
- The app is a single-user local prototype, not an authenticated production service.

## Project layout

```text
app.py                    Streamlit interface
order_rescue/
  models.py               Pydantic contracts
  data.py                 CSV validation
  engine.py               Decimal cost and feasibility logic
  service.py              Offline workflow and output validation
  live.py                 CrewAI Flow, agents, tasks, Groq and tool
  progress.py             Thread-safe progress delivery to Streamlit
  store.py                SQLite snapshots and approvals
data/                     Fictional CSV templates
tests/                    Core, UI and agent integration tests
.vscode/                  Interpreter/debug settings
PROJECT_GUIDE.md           Architecture, viva notes, and evaluation plan
storage/                  Created at runtime; ignored by Git
```

## Tests

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

Tests do not require a real API key or consume Groq quota. The CrewAI integration test uses a scripted local LLM to check orchestration, not real model quality. A real Groq run must still be tried with your own key.

## Troubleshooting

- **Module not found:** install requirements using the same `.venv\Scripts\python.exe` used to launch Streamlit.
- **Missing key:** edit `.env`, save, and restart Streamlit. Do not paste your key into chat.
- **429 / rate limit:** wait for the relevant minute/day limit to reset or use Offline demo.
- **Unavailable model / authentication:** check the Groq console and model ID. The app deliberately avoids printing raw API errors because they may contain sensitive request data.
- **CSV rejected:** use the downloadable templates, exact headers, unique IDs, non-negative stock/costs, and UTF-8 encoding. Money accepts at most two decimal places.
- **No feasible plans:** inspect the table's Reason column; increase budget/deadline, include suppliers, or provide sufficient stock.
- **Port busy:** append `--server.port 8502` to the launch command.

## References

- CrewAI Flows: https://docs.crewai.com/en/concepts/flows
- Groq integration: https://console.groq.com/docs/crewai
- Groq limits: https://console.groq.com/docs/rate-limits
- Groq model catalogue: https://console.groq.com/docs/models
