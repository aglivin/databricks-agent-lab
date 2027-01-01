from datetime import date, timedelta

from support_agent.data import ORDERS, TODAY, Order

RETURN_DAYS = 30

Orders = dict[str, Order]


def order_status(order_id: str, today: date, orders: Orders = ORDERS) -> dict | None:
    order = orders.get(order_id)
    if order is None:
        return None
    return {"order_id": order_id, "status": order.status, "delivered_on": order.delivered_on}


def _window(order_id: str, today: date, start: date | None) -> dict:
    last_day = start + timedelta(days=RETURN_DAYS) if start else None
    eligible = last_day is not None and today <= last_day
    return {"order_id": order_id, "eligible": eligible, "last_day": last_day}


def return_eligibility(order_id: str, today: date, orders: Orders = ORDERS) -> dict | None:
    order = orders.get(order_id)
    if order is None:
        return None
    arrived = order.status == "delivered" and order.delivered_on and order.delivered_on <= today
    return _window(order_id, today, order.delivered_on if arrived else None)


def return_eligibility_v1(order_id: str, today: date, orders: Orders = ORDERS) -> dict | None:
    order = orders.get(order_id)
    return None if order is None else _window(order_id, today, order.ordered_on)


def _plain(data: dict | None) -> dict | None:
    if data is None:
        return None
    return {k: v.isoformat() if isinstance(v, date) else v for k, v in data.items()}


def get_order_status(order_id: str) -> dict | None:
    """Return the status and delivery date of an order, for example A-1002."""
    return _plain(order_status(order_id, TODAY))


def check_return_eligibility(order_id: str) -> dict | None:
    """Return whether an order can be returned and the last day to do it."""
    return _plain(return_eligibility(order_id, TODAY))
