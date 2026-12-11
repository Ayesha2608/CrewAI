# Order Rescue

<!-- impeccable:product-schema 1 -->

## Platform

web

## Stack

Python, CrewAI Flows and agents, Groq, Streamlit, SQLite, pandas, Pydantic.
The user requested a multi-agent project, accepted Groq for free-plan use, and will use VS Code.
Implementation choice: Altair (bundled with Streamlit) for the schedule chart, avoiding an additional Plotly dependency.

## Product Purpose

Demonstrate recovery from a cancelled supplier using bounded agent handoffs and deterministic feasibility checks.

## Users

The immediate user is a student building and presenting a project.
Proposed application audience: a small print-shop operator handling one disrupted order at a time.

## Capabilities and Constraints

Sample and uploaded CSV data, supplier exclusions, verified plans, human decision records, SQLite history.
Live mode requires the user's Groq key and internet. Offline mode is a deterministic demonstration, not an agent run.
No paid API fallback, live supplier search, messages, purchases, stock reservation, or multi-order scheduling.
One SKU, exact material matching, one replacement supplier per plan, fixed calendar-day estimates, USD sample data.

## Evidence on Hand

All bundled business data is fictional and labelled as such. No claimed real customers or measured business savings.
