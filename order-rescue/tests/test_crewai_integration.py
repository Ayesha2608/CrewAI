"""Real CrewAI orchestration with deterministic LLM responses; no API calls."""
import json

import pytest

from order_rescue.data import load_samples
from order_rescue.live import run_live


@pytest.mark.parametrize("final_id", ["PLAN-S-CITY", "PLAN-INVENTED"])
def test_real_flow_handoffs_and_final_validation(final_id, monkeypatch):
    pytest.importorskip("crewai")
    from crewai import BaseLLM
    from pydantic import Field

    class ScriptedLLM(BaseLLM):
        model: str = "scripted-local-test"
        seen: list[str] = Field(default_factory=list)

        def call(self, messages, tools=None, callbacks=None, available_functions=None, **kwargs):
            text = json.dumps(messages)
            if len(self.seen) == 1:
                assert "ORDER_HANDOFF_200" in text
            if len(self.seen) == 2:
                assert "INVENTORY_HANDOFF_160" in text
            if len(self.seen) == 3:
                assert "SUPPLIER_HANDOFF_CITY" in text
            if len(self.seen) == 4:
                assert "PLANNER_HANDOFF_CITY" in text
            responses = [
                "ORDER_HANDOFF_200: 200 shirts, USD 1300, six-day deadline.",
                "INVENTORY_HANDOFF_160: 40 on hand, buy 160.",
                "SUPPLIER_HANDOFF_CITY: City Wholesale is feasible at USD 1035.",
                "PLANNER_HANDOFF_CITY: choose PLAN-S-CITY, completes in five days.",
                json.dumps({"plan_id": final_id, "rationale": "City is feasible and cheapest.", "caveats": []}),
            ]
            response = responses[len(self.seen)]
            self.seen.append(text)
            return "Final Answer: " + response

    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    orders, inventory, suppliers = load_samples()
    llm = ScriptedLLM(model="scripted-local-test")
    if final_id == "PLAN-INVENTED":
        with pytest.raises(ValueError, match="unknown or infeasible"):
            run_live(orders[0], inventory, suppliers, ["S-PRIMARY"], llm=llm, max_rpm=1000)
    else:
        result = run_live(orders[0], inventory, suppliers, ["S-PRIMARY"], llm=llm, max_rpm=1000)
        assert result.recommended_plan_id == "PLAN-S-CITY"
        assert len(result.trace) == 5
        assert result.plans[0].total_cost == 1035
    assert len(llm.seen) == 5
