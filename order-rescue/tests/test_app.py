from pathlib import Path

from streamlit.testing.v1 import AppTest


def test_offline_run_approval_and_changed_inputs(tmp_path, monkeypatch):
    monkeypatch.setenv("ORDER_RESCUE_DB", str(tmp_path / "ui.sqlite3"))
    app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=20).run()
    assert not app.exception
    app.button(key="run").click().run()
    assert not app.exception
    assert app.session_state["result"].recommended_plan_id == "PLAN-S-CITY"
    app.button(key="approve").click().run()
    assert any("Approval recorded" in message.value for message in app.success)
    app.number_input(key="quantity").set_value(250).run()
    assert app.button(key="approve").disabled


def test_no_feasible_plans_has_no_approval_button(tmp_path, monkeypatch):
    monkeypatch.setenv("ORDER_RESCUE_DB", str(tmp_path / "ui.sqlite3"))
    app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=20).run()
    app.number_input(key="budget").set_value(1.0)
    app.button(key="run").click().run()
    assert not app.exception
    assert app.session_state["result"].recommended_plan_id is None
    assert not any(button.key == "approve" for button in app.button)
