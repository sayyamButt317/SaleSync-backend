"""Real-estate agent graph.

Bilingual, stateful slot-filling qualifier -> property matcher -> lead scorer.
Nodes route themselves with Command(goto=...), so most edges are implicit; we
only declare the entry edge. The graph is compiled with a Redis checkpointer at
runtime (see realestate_invoke) so slots persist across WhatsApp turns.

Flow per turn:
    START -> language_detector -> lead_qualifier
      -> (missing slot)  ask_* -> END          [ask one question, wait]
      -> (all slots)     property_matcher -> lead_scorer -> save_lead
                             -> generate_response -> END
      -> (buyer confirms) book_viewing -> generate_response -> END
"""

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


graph = StateGraph(RealEstateState)

# Conversational core
graph.add_node("language_detector", LanguageDetectorNode)
graph.add_node("lead_qualifier", LeadQualifierNode)
graph.add_node("greet_user", GreetUserNode)

# Slot question nodes
graph.add_node("ask_budget", AskBudgetNode)
graph.add_node("ask_investor_type", AskInvestorTypeNode)
graph.add_node("ask_bedrooms", AskBedroomsNode)
graph.add_node("ask_area", AskAreaNode)
graph.add_node("ask_move_timeline", AskMoveTimelineNode)
graph.add_node("ask_financing", AskFinancingNode)

# Matching / scoring / persistence / booking / response
graph.add_node("property_matcher", PropertyMatcherNode)
graph.add_node("lead_scorer", LeadScorerNode)
graph.add_node("save_lead", SaveLeadNode)
graph.add_node("book_viewing", BookViewingNode)
graph.add_node("generate_response", GenerateResponseNode)

# Entry (all other transitions are driven by Command(goto=...) in the nodes)
graph.add_edge(START, "language_detector")

# Compiled without a checkpointer here for simple/stateless invocation and tests.
# The stateful, per-thread version is compiled in realestate_invoke with Redis.
realestate_graph_app = graph.compile()
