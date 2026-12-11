# Dashboard design

Mode: Operate. A local business-workflow dashboard intended for laptop use in VS Code demos.

Use the familiar Streamlit structure: a workspace sidebar; an order-and-disruption input area; a full-width comparison table; a selected-plan schedule; an explicit approval action. Secondary tabs hold source evidence, history, and the explanation of agent roles.

Tokens: canvas #F8F7F3, secondary surface #EEEDE7, text #172C28, action #12644F. System sans-serif via Streamlit for a functional local tool, tabular numbers for money. Headings use restrained negative letter spacing. Interactive buttons have a minimum height of 44 px. Columns stack on narrow screens. Built-in status colors distinguish feasible, blocked, stale, and error states with words as well as color.

Loading: status messages identify each completed agent. Empty: explain how to run the sample. Errors: actionable recovery without raw provider exceptions. Stale results: visible warning and disabled approval. Offline/live distinction stays visible beside results.
