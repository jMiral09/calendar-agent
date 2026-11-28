from threading import Lock
from time import monotonic
from typing import Literal
from uuid import uuid4

from fastapi import FastAPI, HTTPException  # pyright: ignore[reportMissingImports]
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from pydantic import BaseModel, Field

from agent.graph import assistant_agent
from agent.tools import create_calendar_event

app = FastAPI(title="AI Calendar Assistant")


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    text: str = Field(max_length=4000)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    history: list[ChatMessage] = Field(default_factory=list, max_length=20)


class CalendarEvent(BaseModel):
    title: str
    date: str
    time: str


class PendingConfirmation(CalendarEvent):
    confirmation_id: str


class ChatResponse(BaseModel):
    reply: str
    pending_confirmations: list[PendingConfirmation] = Field(default_factory=list)


class ConfirmationRequest(BaseModel):
    confirmation_id: str
    approved: bool


class ConfirmationResponse(BaseModel):
    reply: str


PENDING_CONFIRMATION_TTL_SECONDS = 600
pending_confirmations: dict[str, tuple[CalendarEvent, float]] = {}
pending_confirmations_lock = Lock()


def remove_expired_confirmations(now: float) -> None:
    expired_ids = [
        confirmation_id
        for confirmation_id, (_, created_at) in pending_confirmations.items()
        if now - created_at >= PENDING_CONFIRMATION_TTL_SECONDS
    ]
    for confirmation_id in expired_ids:
        del pending_confirmations[confirmation_id]


@app.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest):
    messages = [
        HumanMessage(content=entry.text) if entry.role == "user"
        else AIMessage(content=entry.text)
        for entry in request.history
    ]
    messages.append(HumanMessage(content=request.message))
    result = assistant_agent.invoke({
        "messages": messages
    })

    final_message = result["messages"][-1]
    new_confirmations: list[PendingConfirmation] = []
    with pending_confirmations_lock:
        now = monotonic()
        remove_expired_confirmations(now)
        for tool_message in result["messages"]:
            if isinstance(tool_message, ToolMessage) and tool_message.name == "propose_event":
                event = CalendarEvent.model_validate_json(tool_message.content)
                confirmation_id = str(uuid4())
                pending_confirmations[confirmation_id] = (event, now)
                new_confirmations.append(PendingConfirmation(
                    confirmation_id=confirmation_id,
                    **event.model_dump(),
                ))

    return ChatResponse(
        reply=final_message.content,
        pending_confirmations=new_confirmations,
    )


@app.post("/confirm", response_model=ConfirmationResponse)
def confirm_event(request: ConfirmationRequest):
    with pending_confirmations_lock:
        remove_expired_confirmations(monotonic())
        pending = pending_confirmations.get(request.confirmation_id)
        if pending is None:
            raise HTTPException(
                status_code=404,
                detail="This confirmation expired or is no longer available. Please ask again.",
            )

        event, _ = pending
        if request.approved:
            reply = create_calendar_event(event.title, event.date, event.time)
        else:
            reply = "Event creation cancelled."
        del pending_confirmations[request.confirmation_id]

    return ConfirmationResponse(reply=reply)