from collections.abc import Callable
from datetime import date
from typing import NamedTuple

from support_agent.data import TODAY
from support_agent.llm import LLM
from support_agent.tools import order_status, return_eligibility

NO_DATA = "I have no data to answer that. Please give a valid order number."


class Reply(NamedTuple):
    answer: str
    tool: str | None


class Agent:
    def __init__(self, llm: LLM, today: date = TODAY, eligibility: Callable = return_eligibility):
        self.llm = llm
        self.today = today
        self.tools = {"order_status": order_status, "return_eligibility": eligibility}

    def ask(self, question: str) -> Reply:
        call = self.llm.choose_tool(question)
        if call is None or call.name not in self.tools:
            return Reply(NO_DATA, None)
        data = self.tools[call.name](call.order_id, self.today)
        if data is None:
            return Reply(NO_DATA, call.name)
        return Reply(self.llm.phrase(call.name, data), call.name)
