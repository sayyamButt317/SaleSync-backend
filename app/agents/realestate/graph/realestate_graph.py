from langgraph.graph import START, StateGraph
from app.agents.realestate.state.agentstate import RealEstateState
from app.agents.realestate.Nodes.languagedetector import LanguageDetectorNode
from app.agents.realestate.Nodes.leadQualifier import LeadQualifierNode
from app.agents.realestate.Nodes.greet_user import GreetUserNode
from app.agents.realestate.Nodes.Budget_node import AskBudgetNode
from app.agents.realestate.Nodes.Investor_enduser_Node import AskInvestorTypeNode
from app.agents.realestate.Nodes.Bedrooms_Node import AskBedroomsNode
from app.agents.realestate.Nodes.Area_Node import AskAreaNode
from app.agents.realestate.Nodes.Move_timeline_Node import AskMoveTimelineNode
from app.agents.realestate.Nodes.Cash_mortgage import AskFinancingNode
from app.agents.realestate.Nodes.propertymatcher import PropertyMatcherNode
from app.agents.realestate.Nodes.leadscorer import LeadScorerNode
from app.agents.realestate.Nodes.save_lead import SaveLeadNode
from app.agents.realestate.Nodes.appointments_Node import BookViewingNode
from app.agents.realestate.Nodes.generate_response import GenerateResponseNode


realestate_graph = StateGraph(RealEstateState)

# Conversational core
realestate_graph.add_node("language_detector", LanguageDetectorNode)
realestate_graph.add_node("lead_qualifier", LeadQualifierNode)
realestate_graph.add_node("greet_user", GreetUserNode)

# Slot question nodes
realestate_graph.add_node("ask_budget", AskBudgetNode)
realestate_graph.add_node("ask_investor_type", AskInvestorTypeNode)
realestate_graph.add_node("ask_bedrooms", AskBedroomsNode)
realestate_graph.add_node("ask_area", AskAreaNode)
realestate_graph.add_node("ask_move_timeline", AskMoveTimelineNode)
realestate_graph.add_node("ask_financing", AskFinancingNode)

# Matching / scoring / persistence / booking / response
realestate_graph.add_node("property_matcher", PropertyMatcherNode)
realestate_graph.add_node("lead_scorer", LeadScorerNode)
realestate_graph.add_node("save_lead", SaveLeadNode)
realestate_graph.add_node("book_viewing", BookViewingNode)
realestate_graph.add_node("generate_response", GenerateResponseNode)

# Entry (all other transitions are driven by Command(goto=...) in the nodes)
realestate_graph.add_edge(START, "language_detector")
RealEstateGraph_app = realestate_graph.compile()
