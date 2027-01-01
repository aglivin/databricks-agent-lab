import re
from typing import NamedTuple, Protocol


class ToolCall(NamedTuple):
    name: str
    order_id: str


class LLM(Protocol):
    def choose_tool(self, question: str) -> ToolCall | None: ...

    def phrase(self, tool: str, data: dict) -> str: ...


class FakeLLM:
    keywords = {
        "return_eligibility": ("return", "refund", "send back"),
        "order_status": ("status", "where", "arrive", "delivered"),
    }

    def choose_tool(self, question: str) -> ToolCall | None:
        order_id = re.search(r"\bA-\d+\b", question, re.IGNORECASE)
        if order_id is None:
            return None
        text = question.lower()
        for name, words in self.keywords.items():
            if any(word in text for word in words):
                return ToolCall(name, order_id.group().upper())
        return None

    def phrase(self, tool: str, data: dict) -> str:
        order = f"Order {data['order_id']}"
        if tool == "order_status":
            on = f" on {data['delivered_on']}" if data["delivered_on"] else ""
            return f"{order} is {data['status']}{on}."
        if data["last_day"] is None:
            return f"{order} is not eligible for return: it is not delivered yet."
        if data["eligible"]:
            return f"{order} is eligible for return until {data['last_day']}."
        return f"{order} is not eligible for return: the window closed on {data['last_day']}."
