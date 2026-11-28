from typing import TypedDict, Annotated
from langchain_core.messages import SystemMessage
from langgraph.graph.message import add_messages
from langgraph.graph import StateGraph, START, END

from langgraph.prebuilt import ToolNode
from agent.tools import check_calendar, propose_event
from llm import llm

tools = [
    check_calendar, propose_event
]

llm_with_tools = llm.bind_tools(tools)
system_message = SystemMessage(content=(
    "You are a Google Calendar assistant. The calendar timezone is Asia/Manila. "
    "Ask for any missing event title, date, or time before proposing an event. "
    "For every event creation request, use propose_event, which only prepares a proposal. "
    "Never claim an event was created until the user has confirmed it and the server "
    "reports success. Tell the user to use the confirmation controls in the chat."
))

class AgentState(TypedDict):
    messages: Annotated[list, add_messages]

def call_model(state:AgentState):
    response = llm_with_tools.invoke([system_message, *state["messages"]])

    return {
        "messages": [response]
    }

def should_continue(state:AgentState):
    last_message = state["messages"][-1]

    if last_message.tool_calls:
        return "tools"
    return END

def build_agent():
    graph = StateGraph(AgentState)

    graph.add_node("agent", call_model)
    graph.add_node("tools", ToolNode(tools))

    graph.add_edge(START, "agent")
    graph.add_conditional_edges("agent", should_continue, {"tools":"tools", END:END})

    graph.add_edge("tools", "agent")

    return graph.compile()

assistant_agent = build_agent()