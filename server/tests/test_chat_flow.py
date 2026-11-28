import json
import unittest
from time import monotonic
from unittest.mock import patch
from uuid import uuid4

from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from main import (
    CalendarEvent,
    ChatRequest,
    ConfirmationRequest,
    chat,
    confirm_event,
    pending_confirmations,
    pending_confirmations_lock,
)


class ChatFlowTests(unittest.TestCase):
    def setUp(self):
        with pending_confirmations_lock:
            pending_confirmations.clear()

    def tearDown(self):
        with pending_confirmations_lock:
            pending_confirmations.clear()

    def test_chat_passes_recent_history_to_agent(self):
        result = {"messages": [AIMessage(content="It is at 10 AM.")]}
        request = ChatRequest(
            message="Can you move it to 11?",
            history=[
                {"role": "user", "text": "Schedule a standup tomorrow at 10."},
                {"role": "assistant", "text": "It is at 10 AM."},
            ],
        )

        with patch("main.assistant_agent.invoke", return_value=result) as invoke_agent:
            chat(request)

        messages = invoke_agent.call_args.args[0]["messages"]
        self.assertIsInstance(messages[0], HumanMessage)
        self.assertIsInstance(messages[1], AIMessage)
        self.assertEqual(messages[-1].content, "Can you move it to 11?")

    def test_event_proposal_does_not_create_until_confirmed(self):
        proposal = json.dumps({
            "title": "Standup",
            "date": "2026-03-10",
            "time": "09:30",
        })
        result = {
            "messages": [
                AIMessage(content="Please review and confirm the event."),
                ToolMessage(content=proposal, name="propose_event", tool_call_id="proposal-1"),
                AIMessage(content="Please use the confirmation button."),
            ]
        }

        with patch("main.assistant_agent.invoke", return_value=result), \
             patch("main.create_calendar_event") as create_event:
            response = chat(ChatRequest(message="Schedule a standup on March 10 at 9:30."))

        create_event.assert_not_called()
        self.assertEqual(len(response.pending_confirmations), 1)
        confirmation_id = response.pending_confirmations[0].confirmation_id

        with patch("main.create_calendar_event", return_value="Event created.") as create_event:
            confirmation = confirm_event(ConfirmationRequest(
                confirmation_id=confirmation_id,
                approved=True,
            ))

        create_event.assert_called_once_with("Standup", "2026-03-10", "09:30")
        self.assertEqual(confirmation.reply, "Event created.")

    def test_cancelled_proposal_never_creates_event(self):
        confirmation_id = str(uuid4())
        with pending_confirmations_lock:
            pending_confirmations[confirmation_id] = (
                CalendarEvent(title="Standup", date="2026-03-10", time="09:30"),
                monotonic(),
            )

        with patch("main.create_calendar_event") as create_event:
            response = confirm_event(ConfirmationRequest(
                confirmation_id=confirmation_id,
                approved=False,
            ))

        create_event.assert_not_called()
        self.assertEqual(response.reply, "Event creation cancelled.")


if __name__ == "__main__":
    unittest.main()
