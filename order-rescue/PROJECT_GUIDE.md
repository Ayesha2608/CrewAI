# Project guide and presentation notes

## Title

**Order Rescue: A Multi-Agent Decision Support System for Small-Business Supply Disruptions**

## Problem statement

A small print shop must fulfil a customer order even when its usual supplier cancels. Staff need to compare replacement offers against stock, budget, production capacity, and the remaining delivery window. Cheap options may arrive late; fast options may exceed the budget. This project produces checked alternatives with an explanation and human decision record.

## Architecture

```mermaid
flowchart TD
    UI[Streamlit: order + CSVs + exclusions] --> V[Pydantic validation]
    V --> E[Python engine: compute candidate costs and schedules]
    E --> MODE{Mode}
    MODE -->|Offline| RULE[Cheapest feasible rule + labelled walkthrough]
    MODE -->|Live| O[Order Analyst]
    O --> I[Inventory Analyst]
    I --> S[Supplier Researcher]
    S --> P[Production Planner]
    P --> R[Plan Reviewer]
    E --> T[Read-only check_candidate tool]
    P -.-> T
    R -.-> T
    R --> CHECK[Validate recommendation against feasible IDs]
    RULE --> DB[SQLite run snapshot]
    CHECK --> DB
    DB --> HUMAN[User reviews and records approval]
```

The live path is wrapped in a CrewAI Flow with three event-driven stages: candidate computation, sequential crew execution, and final validation. Each agent has a distinct role, goal, constrained input, and task. Handoffs are explicit through task context. Agent delegation is disabled to keep execution bounded and understandable. This is cooperative sequential orchestration, not autonomous negotiation among independent services.

## Algorithms

Let Q be order quantity, I available inventory, C daily production capacity, U supplier unit cost, S supplier shipping, P production cost per unit, L supplier lead days, and D customer delivery days.

```text
Stock used          = min(Q, I)
Purchase quantity   = max(0, Q - I)
Production days     = ceil(Q / C)
Total cost          = purchase quantity * U + S + Q * P
Completion days     = L + production days + D
Feasible            = enough supplier stock AND within budget AND within deadline
```

If no purchasing is needed, supplier cost, shipping, and lead time are zero. Production still applies to the full order. Dates are relative to a selectable planning date, preventing stale demo dates. The offline rule selects the cheapest feasible option and breaks ties by completion time, then plan ID.

## Why multiple agents?

The educational value is separated responsibilities and reviewable handoffs: a procurement comparison can be checked against inventory analysis, and the reviewer can challenge the planner's choice. The architecture also exposes individual outputs for inspection. A single well-prompted model may perform as well or better on some cases; improved quality is a hypothesis to evaluate, not a proven result.

## Suggested evaluation

Create 20–30 labelled scenarios covering supplier cancellation, insufficient stock, late delivery, a tight budget, inventory-only fulfilment, and no feasible option. Record:

| Metric | Measurement |
|---|---|
| Feasibility | Is the proposed ID in the independently verified feasible set? |
| Recommendation quality | Does it reflect the stated cost/deadline preference? |
| Evidence accuracy | Are explanation claims supported by the candidate snapshot? |
| Abstention | Does the system avoid making up a solution when none exists? |
| Latency | Wall-clock seconds per run |
| Usage | Actual provider-reported tokens/requests, collected during real runs |

Compare three approaches with the same inputs: deterministic baseline, one LLM analyst, and this five-agent crew. The offline baseline and crew are implemented; the separate single-agent benchmark is a proposed extension. Do not report estimated improvements or token counts as measured results.

## Questions you may be asked

**What makes this a multi-agent system?** Five distinct CrewAI Agent instances perform separate tasks and consume earlier agents' outputs. A final reviewer provides a structured decision. The planner and reviewer have an evidence-checking tool.

**What prevents hallucinated suppliers?** The final plan ID must exist in the computed feasible set. Narratives can still contain errors and should be checked against the table; validating the ID does not prove every sentence is accurate.

**Why use Python for arithmetic?** Deterministic functions are easier to test, reproduce, and audit. Decimal avoids binary floating-point surprises in money calculations.

**Why Groq?** It offers hosted inference and a free plan with quotas, making a student demo possible without a paid API subscription. It still needs internet, an API key, and available quota.

**Why does the model name include OpenAI?** GPT-OSS is an open-weight model hosted by Groq. Requests use Groq's endpoint and key. The native transport happens to use the OpenAI-compatible protocol.

**Can it actually buy inventory?** No. It records human approval locally. Real purchasing and inventory reservation are outside scope.

**What are the main limitations?** Fixed lead times, single-order planning, one exact SKU, single supplier per plan, fictional/uploaded offers, no reservation, limited model evidence shortlist, and free-plan latency/quotas.

## Future work

Split sourcing, multi-order inventory reservations, uncertainty-aware delivery estimates, substitute materials requiring customer approval, authenticated multi-user access, a real supplier connector, and a controlled single-agent comparison study.
