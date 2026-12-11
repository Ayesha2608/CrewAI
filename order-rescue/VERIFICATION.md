# Verification record

Verified on Python 3.12.10 with CrewAI 1.15.41 and Streamlit 1.66.1.

- **25 tests passed** in the complete test suite.
- Core tests cover shortage arithmetic, exact budget/deadline boundaries, insufficient stock, cancelled suppliers, inventory-only fulfilment, production rounding, and cheapest-feasible selection.
- CSV tests cover missing columns, duplicate inventory, and invalid order values.
- SQLite tests cover snapshot storage, local approvals, and invalid/infeasible approval rejection.
- Streamlit AppTest exercises an offline run, approval, stale-input protection, and no-feasible-plan UI behavior.
- Real CrewAI Flow integration uses a scripted local LLM, checks prior-task handoffs, and verifies rejection of an invented plan ID. It does not call Groq or measure model quality.
- Progress tests verify that worker messages reach the UI on the caller's thread and that worker exceptions propagate.
- Native provider configuration was inspected: the resolved model ID is `openai/gpt-oss-20b`, and the API base is `https://api.groq.com/openai/v1`.

The test environment redirected CrewAI's configuration and temporary files into a writable workspace. The final successful full-suite run used normal local sockets and Streamlit AppTest, not the temporary socket-free diagnostic runner.

CrewAI emitted upstream deprecation warnings and a callback/checkpoint warning. This application stores completed runs in SQLite and does not offer CrewAI checkpoint restoration.

Not verified: real Groq responses/authentication/quota, installation into a completely fresh virtual environment, and visual browser rendering. The browser inspection attempt was unavailable; UI behavior was verified using Streamlit's test runner and source review. A source reviewer identified a background-thread progress callback issue; it was fixed using a queue and covered by tests.
