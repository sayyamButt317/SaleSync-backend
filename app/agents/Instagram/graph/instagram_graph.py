from langgraph.graph import END, START, StateGraph

from app.agents.Instagram.nodes.ecommerce.availability import availability
from app.agents.Instagram.nodes.ecommerce.faq import faq
from app.agents.Instagram.nodes.ecommerce.generate_response import generate_response
from app.agents.Instagram.nodes.ecommerce.human_handoff import human_handoff
from app.agents.Instagram.nodes.ecommerce.intent_classifier import intent_classifier
from app.agents.Instagram.nodes.ecommerce.load_context import load_context
from app.agents.Instagram.nodes.ecommerce.order_flow import order_flow
from app.agents.Instagram.nodes.ecommerce.product_details import product_details
from app.agents.Instagram.nodes.ecommerce.product_recommendation import (
    product_recommendation,
)
from app.agents.Instagram.nodes.ecommerce.product_search import product_search
from app.agents.Instagram.nodes.ecommerce.sales_router import sales_router
from app.agents.Instagram.nodes.ecommerce.save_message import save_outbound
from app.agents.Instagram.nodes.ecommerce.send_reply import send_reply
from app.schema.instagram.sales_state import InstagramSalesState

graph = StateGraph(InstagramSalesState)

graph.add_node("load_context", load_context)
graph.add_node("intent_classifier", intent_classifier)
graph.add_node("sales_router", sales_router)
graph.add_node("product_search", product_search)
graph.add_node("product_details", product_details)
graph.add_node("product_recommendation", product_recommendation)
graph.add_node("availability", availability)
graph.add_node("order_flow", order_flow)
graph.add_node("human_handoff", human_handoff)
graph.add_node("faq", faq)
graph.add_node("generate_response", generate_response)
graph.add_node("save_outbound", save_outbound)
graph.add_node("send_reply", send_reply)

# Command.goto owns routing between tool nodes.
graph.add_edge(START, "load_context")
graph.add_edge("send_reply", END)

instagram_graph = graph.compile()
