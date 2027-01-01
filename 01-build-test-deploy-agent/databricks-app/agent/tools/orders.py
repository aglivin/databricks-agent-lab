from langchain_core.tools import tool
from support_agent import tools as orders

get_order_status = tool(orders.get_order_status)
check_return_eligibility = tool(orders.check_return_eligibility)
