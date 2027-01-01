from datetime import date
from typing import NamedTuple


class Order(NamedTuple):
    status: str
    ordered_on: date
    delivered_on: date | None


TODAY = date(2027, 1, 15)

ORDERS = {
    "A-1001": Order("shipped", date(2027, 1, 10), None),
    "A-1002": Order("delivered", date(2027, 1, 2), date(2027, 1, 5)),
    "A-1003": Order("delivered", date(2026, 12, 10), date(2026, 12, 16)),
    "A-1004": Order("delivered", date(2026, 12, 10), date(2026, 12, 15)),
    "A-1005": Order("delivered", date(2026, 12, 12), date(2026, 12, 28)),
    "A-1006": Order("processing", date(2027, 1, 14), None),
}
