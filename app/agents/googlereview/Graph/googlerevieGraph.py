from langgraph.graph import END, START, StateGraph
from app.agents.googlereview.Node.DecisionNode import DecisionNode
from app.agents.googlereview.Node.GenerateInsight import GenerateInsight
from app.agents.googlereview.Node.HumanApproval import HumanApproval
from app.agents.googlereview.Node.Notification import Notification
from app.agents.googlereview.Node.Pattern import Pattern
from app.agents.googlereview.Node.PublishReply import PublishReply
from app.agents.googlereview.Node.ResponseGenerator import ResponseGenerator
from app.agents.googlereview.Node.ReviewAnalyzer import ReviewAnalyzer
from app.agents.googlereview.Node.ReviewIngestion import ReviewIngestion
from app.agents.googlereview.Node.SaveReview import SaveReview
from app.agents.googlereview.Node.Task import Task
from app.agents.googlereview.State.reviewstate import GoogleReviewState, ReviewDecision

googlereview_graph = StateGraph(GoogleReviewState)

googlereview_graph.add_node("ingest", ReviewIngestion)
googlereview_graph.add_node("analyze", ReviewAnalyzer)
googlereview_graph.add_node("pattern", Pattern)
googlereview_graph.add_node("decision", DecisionNode)
googlereview_graph.add_node("generate_response", ResponseGenerator)
googlereview_graph.add_node("create_task", Task)
googlereview_graph.add_node("notify_team", Notification)
googlereview_graph.add_node("human_approval", HumanApproval)
googlereview_graph.add_node("publish_reply", PublishReply)
googlereview_graph.add_node("save_data", SaveReview)
googlereview_graph.add_node("ai_recommendation", GenerateInsight)

googlereview_graph.add_edge(START, "ingest")
googlereview_graph.add_edge("ingest", "analyze")
googlereview_graph.add_edge("analyze", "pattern")
googlereview_graph.add_edge("pattern", "decision")


def route_after_decision(state: GoogleReviewState) -> str:
    decision = state.get("decision")

    if decision == ReviewDecision.ESCALATE.value:
        return "create_task"

    if decision in (
        ReviewDecision.RESPOND.value,
        ReviewDecision.RESPOND_AND_NOTIFY.value,
    ):
        return "generate_response"

    return "save_data"


googlereview_graph.add_conditional_edges(
    "decision",
    route_after_decision,
    {
        "create_task": "create_task",
        "generate_response": "generate_response",
        "save_data": "save_data",
    },
)

# Escalate: Create Task → Notify Team → Generate Response
googlereview_graph.add_edge("create_task", "notify_team")


def route_after_response(state: GoogleReviewState) -> str:
    if state.get("decision") == ReviewDecision.RESPOND_AND_NOTIFY.value:
        return "notify_team"
    return "human_approval"


googlereview_graph.add_conditional_edges(
    "generate_response",
    route_after_response,
    {
        "notify_team": "notify_team",
        "human_approval": "human_approval",
    },
)


def route_after_notify(state: GoogleReviewState) -> str:
    # Escalate notifies before drafting; respond_and_notify notifies after
    if not state.get("generated_response"):
        return "generate_response"
    return "human_approval"


googlereview_graph.add_conditional_edges(
    "notify_team",
    route_after_notify,
    {
        "generate_response": "generate_response",
        "human_approval": "human_approval",
    },
)


def route_after_approval(state: GoogleReviewState) -> str:
    if state.get("response_approved"):
        return "publish_reply"
    return "save_data"


googlereview_graph.add_conditional_edges(
    "human_approval",
    route_after_approval,
    {
        "publish_reply": "publish_reply",
        "save_data": "save_data",
    },
)

googlereview_graph.add_edge("publish_reply", "save_data")
googlereview_graph.add_edge("save_data", "ai_recommendation")
googlereview_graph.add_edge("ai_recommendation", END)

googlereview_agent = googlereview_graph.compile()
