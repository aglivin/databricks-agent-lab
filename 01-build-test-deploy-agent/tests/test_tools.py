import inspect
from datetime import date, timedelta

import pytest
from support_agent.data import TODAY, Order
from support_agent.tools import (
    check_return_eligibility,
    get_order_status,
    order_status,
    return_eligibility,
    return_eligibility_v1,
)


def delivered(days_ago: int) -> dict[str, Order]:
    day = TODAY - timedelta(days=days_ago)
    return {"A-1": Order("delivered", day - timedelta(days=5), day)}


@pytest.mark.parametrize(("days_ago", "eligible"), [(0, True), (29, True), (30, True), (31, False)])
def test_return_window_boundaries(days_ago, eligible):
    result = return_eligibility("A-1", TODAY, delivered(days_ago))
    assert result["eligible"] is eligible
    assert result["last_day"] == TODAY + timedelta(days=30 - days_ago)


def test_order_not_delivered_cannot_be_returned():
    result = return_eligibility("A-1001", TODAY)
    assert result == {"order_id": "A-1001", "eligible": False, "last_day": None}


def test_first_version_counts_from_the_order_date():
    orders = delivered(30)
    assert return_eligibility_v1("A-1", TODAY, orders)["eligible"] is False


def test_order_status():
    assert order_status("A-1002", TODAY) == {
        "order_id": "A-1002",
        "status": "delivered",
        "delivered_on": date(2027, 1, 5),
    }


@pytest.mark.parametrize("tool", [order_status, return_eligibility, return_eligibility_v1])
def test_unknown_order_gives_no_data(tool):
    assert tool("A-9999", TODAY) is None


@pytest.mark.parametrize(("status", "days_ago"), [("shipped", 1), ("delivered", -1)])
def test_return_needs_a_delivery_that_has_happened(status, days_ago):
    day = TODAY - timedelta(days=days_ago)
    result = return_eligibility("A-1", TODAY, {"A-1": Order(status, day, day)})
    assert (result["eligible"], result["last_day"]) == (False, None)


@pytest.mark.parametrize("tool", [get_order_status, check_return_eligibility])
def test_model_facing_tools_take_only_the_order_id(tool):
    assert list(inspect.signature(tool).parameters) == ["order_id"]
    assert tool.__doc__ and "\n" not in tool.__doc__
    assert tool("A-9999") is None


def test_model_facing_tools_return_plain_text_dates():
    assert get_order_status("A-1002")["delivered_on"] == "2027-01-05"
    assert check_return_eligibility("A-1002")["last_day"] == "2027-02-04"
