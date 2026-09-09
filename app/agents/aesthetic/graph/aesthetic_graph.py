from langgraph.graph import START, END, StateGraph
from app.agents.aesthetic.Nodes.Intent_Classifier import IntentClassifier
from app.agents.aesthetic.Nodes.appointmentdetails_Extractor import AppointmentDetailsExtractor
from app.agents.aesthetic.Nodes.collectappointment_details import CollectAppointmentDetails
from app.agents.aesthetic.Nodes.schedule_appointment import ScheduleAppointment
from app.agents.aesthetic.Nodes.check_appointment import CheckAppointment
from app.agents.aesthetic.Nodes.cancel_appointment import CancelAppointment
from app.agents.aesthetic.Nodes.reschedule_appointment import RescheduleAppointment
from app.agents.aesthetic.Nodes.generate_response import GenerateResponse
from app.agents.aesthetic.Nodes.send_reply import SendWhatsappReply
from app.agents.aesthetic.Nodes.search_documentation import SearchDocumentation
from app.agents.aesthetic.Nodes.feedback import Feedback
from app.agents.aesthetic.Nodes.appointment_reminder import AppointmentReminder
from app.agents.aesthetic.Nodes.recommendation import RecommendTreatment
from app.agents.aesthetic.Nodes.Objectionhandling import HandleObjection
from app.agents.aesthetic.state.aesthic_state import AestheticState


aesthetic_graph = StateGraph(AestheticState)

aesthetic_graph.add_node("intent_classifier", IntentClassifier)
aesthetic_graph.add_node("appointment_details_extractor", AppointmentDetailsExtractor)
aesthetic_graph.add_node("collect_appointment_details", CollectAppointmentDetails)

aesthetic_graph.add_node("check_appointment", CheckAppointment)
aesthetic_graph.add_node("schedule_appointment", ScheduleAppointment)
aesthetic_graph.add_node("cancel_appointment", CancelAppointment)
aesthetic_graph.add_node("reschedule_appointment", RescheduleAppointment)
aesthetic_graph.add_node("appointment_reminder", AppointmentReminder)
aesthetic_graph.add_node("recommend_treatment", RecommendTreatment)
aesthetic_graph.add_node("objection_handling", HandleObjection)

aesthetic_graph.add_node("search_documentation", SearchDocumentation)
aesthetic_graph.add_node("feedback", Feedback)
aesthetic_graph.add_node("generate_response", GenerateResponse)
aesthetic_graph.add_node("send_whatsapp_reply", SendWhatsappReply)

# Command.goto owns routing from intent → collect → actions.
aesthetic_graph.add_edge(START, "intent_classifier")
aesthetic_graph.add_edge("schedule_appointment", "generate_response")
aesthetic_graph.add_edge("cancel_appointment", "generate_response")
aesthetic_graph.add_edge("reschedule_appointment", "generate_response")
aesthetic_graph.add_edge("appointment_reminder", "generate_response")
aesthetic_graph.add_edge("recommend_treatment", "generate_response")
aesthetic_graph.add_edge("objection_handling", "generate_response")
aesthetic_graph.add_edge("search_documentation", "generate_response")
aesthetic_graph.add_edge("feedback", "generate_response")
aesthetic_graph.add_edge("generate_response", "send_whatsapp_reply")
aesthetic_graph.add_edge("send_whatsapp_reply", END)

WhatsappAestheticGraph_app = aesthetic_graph.compile()
