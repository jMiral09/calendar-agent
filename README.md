# Calendar Agent

A chat-based assistant for checking and creating Google Calendar events using natural language. For example, ask it to schedule a meeting for a specific date and time; the assistant interprets the request, uses the relevant calendar tool, and responds with the result.

![Calendar Agent UI](docs/demo_calendar_UI.png)

## Features

- Ask about events on a date with natural-language prompts.
- Create one-hour calendar events after explicit confirmation.
- Keep recent conversation context for follow-up requests.
- Use Asia/Manila consistently for calendar date ranges and event times.
- Google Calendar OAuth authorization, including reauthorization when a refresh token is rejected.
- A responsive chat UI with markdown-rendered assistant replies.

## System design

The application has a Next.js client and a Python API/agent. The browser only talks to the Next.js API route; the FastAPI URL and Google credentials remain on the server side.

```text
Chat message + recent history
Browser ── POST /api/assistant ──► Next.js API proxy
                                      │ POST {FASTAPI_URL}/chat
                                      ▼
                                   FastAPI ──► LangGraph agent ◄──► Groq model
                                                 │
                           ┌─────────────────────┴────────────────────┐
                           ▼                                          ▼
                    check_calendar                              propose_event
                           │                                          │
                           ▼                                          ▼
                    Google Calendar API                      Confirmation card
                                                                   │
Browser ── POST /api/assistant/confirm ──► Next.js API proxy       │
                                                │ POST /confirm ◄──┘
                                                ▼
                                             FastAPI
                                                │ approved proposal only
                                                ▼
                                     create_calendar_event
                                                │
                                                ▼
                                     Google Calendar API
```

The agent binds `check_calendar` and `propose_event` to the configured Groq chat model. LangGraph routes model tool calls to the matching function and returns the resulting response. The latest 20 chat messages are sent as context; history is held in the current browser session and is not persisted across a page refresh. Event creation first creates a short-lived proposal; only an explicit confirmation invokes the Google Calendar API. Proposals are kept in backend memory for up to 10 minutes and are lost if the backend restarts. Google Calendar access uses OAuth credentials stored by the backend in `server/token.json`.

### Calendar tools

| Tool | Purpose | Input |
| --- | --- | --- |
| `check_calendar` | List events on a date. | `date` in `YYYY-MM-DD` format |
| `propose_event` | Prepare an event proposal; does not write to Google Calendar. | `title`, `date` (`YYYY-MM-DD`), and `time` (`HH:MM`) |
| `create_calendar_event` | Internal function that creates a confirmed one-hour event in the primary calendar. | Confirmed proposal |

Created events use the `Asia/Manila` time zone.

## User workflow

1. Open the chat and describe a calendar task, such as “Check my calendar for 2026-12-01” or “Schedule a standup on 2026-12-01 at 10:00.”
2. The browser sends the message and recent conversation history to the Next.js API route, which forwards them to FastAPI.
3. The agent determines whether to answer directly, check the calendar, or propose an event.
4. On first calendar use, Google opens an OAuth sign-in/consent flow. Complete it in the browser to authorize access.
5. For a proposed event, review its title, date, and time in the chat, then select **Confirm event** or **Cancel**. The Google Calendar API is not called to create the event before confirmation.
6. The selected calendar operation completes and the assistant’s reply appears in the chat.

If Google rejects the saved refresh token with `invalid_grant`, the backend starts the consent flow again. Complete sign-in to save a replacement token.

## Tech stack and development tools

| Area | Tools |
| --- | --- |
| Frontend | Next.js App Router, React, TypeScript, Tailwind CSS, React Markdown, Tabler Icons |
| API server | Python, FastAPI, Uvicorn |
| Agent | LangChain, LangGraph, Groq chat model |
| Calendar integration | Google Calendar API, Google OAuth |
| Local development | Node.js/npm, Python/venv/pip, Git |

## Project structure

```text
calendar-agent/
├── client/                         # Next.js application
│   ├── app/
│   │   ├── api/
│   │   │   └── assistant/
│   │   │       ├── confirm/route.ts  # Confirmation proxy to FastAPI
│   │   │       └── route.ts          # Chat proxy to FastAPI
│   │   ├── assistant/chat-window.tsx
│   │   ├── globals.css
│   │   └── page.tsx
│   └── lib/types.ts                # Chat request/response types
├── docs/
│   └── demo_calendar_UI.png
└── server/                         # FastAPI and agent
    ├── agent/
    │   ├── google_calendar.py      # OAuth and Calendar API service
    │   ├── graph.py                # LangGraph model/tool loop
    │   └── tools.py                # Calendar tool implementations
    ├── llm.py                      # Groq model configuration
    ├── main.py                     # FastAPI app and chat/confirmation endpoints
    ├── requirements.txt
    └── tests/                      # Calendar and chat-flow tests
```

## Getting started

### Prerequisites

- Node.js 20.9 or later and npm
- Python 3.10 or later
- A Groq API key and a Groq model name
- A Google Cloud project with the Google Calendar API enabled and OAuth client credentials for a desktop application

### 1. Get the project

```bash
git clone https://github.com/<your-username>/calendar-agent.git
cd calendar-agent
```

### 2. Configure and run the backend

```bash
cd server
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Create `server/.env`:

```dotenv
GROQ_API_KEY=your-groq-api-key
GROQ_MODEL=your-groq-model-name
```

Place your Google OAuth client file at `server/credentials.json`. Do not commit this file. Start FastAPI from the `server` directory:

```bash
uvicorn main:app --reload
```

The API is available at `http://127.0.0.1:8000`; its interactive docs are at `http://127.0.0.1:8000/docs`.

### 3. Configure and run the frontend

In a second terminal, from the project root:

```bash
cd client
npm install
```

Create `client/.env.local`:

```dotenv
FASTAPI_URL=http://127.0.0.1:8000
```

Use the FastAPI base URL without a trailing slash. Start Next.js:

```bash
npm run dev
```

Open [http://localhost:3000](http://localhost:3000).

## API

FastAPI exposes `POST /chat` and `POST /confirm`.

`POST /chat` request:

```json
{
  "message": "Schedule a standup on 2026-12-01 at 10:00",
  "history": [
    { "role": "user", "text": "I need a meeting tomorrow" },
    { "role": "assistant", "text": "What time should I schedule it?" }
  ]
}
```

`/chat` response:

```json
{
  "reply": "Review the proposed event and confirm it.",
  "pending_confirmations": [
    {
      "confirmation_id": "server-generated-id",
      "title": "Standup",
      "date": "2026-12-01",
      "time": "10:00"
    }
  ]
}
```

For a read-only request, `pending_confirmations` is an empty array. The chat sends at most the latest 20 messages as history.

To confirm or cancel a proposal, the frontend sends `POST /api/assistant/confirm`, which forwards to FastAPI `POST /confirm`:

```json
{ "confirmation_id": "server-generated-id", "approved": true }
```

Set `approved` to `false` to cancel. The response contains a `reply` with the result.

The frontend routes requests through `POST /api/assistant` and `POST /api/assistant/confirm`; the Next.js server forwards them to `{FASTAPI_URL}/chat` and `{FASTAPI_URL}/confirm`.

## Configuration and local data

| Name | Location | Purpose |
| --- | --- | --- |
| `FASTAPI_URL` | `client/.env.local` | Base URL used by the Next.js API route |
| `GROQ_API_KEY` | `server/.env` | Authenticates requests to Groq |
| `GROQ_MODEL` | `server/.env` | Selects the Groq chat model |
| `credentials.json` | `server/credentials.json` | Google OAuth client credentials |
| `token.json` | `server/token.json` | Locally generated Google OAuth token |

Keep API keys, `.env` files, `credentials.json`, and `token.json` private. The credential and token files are local setup data and must not be committed.

## Troubleshooting

- **Google reports `invalid_grant`:** the saved refresh token is no longer accepted. Complete the Google consent flow when it opens; the backend saves the new token.
- **FastAPI logs `POST //chat 404`:** remove the trailing slash from `FASTAPI_URL`, then restart the Next.js development server.
- **The chat cannot reach the assistant:** confirm both servers are running and check their terminal output. Check `FASTAPI_URL` and the FastAPI `/docs` page.
- **FastAPI returns `{"detail":"Not Found"}` at `/`:** expected; the API does not define a root route. Use `/docs`.

## Tests

With the backend virtual environment activated, run the focused calendar and chat-flow tests:

```bash
cd server
python -m unittest discover -s tests -v
```

Run the frontend lint and production build from `client`:

```bash
npm run lint
npm run build
```

## License

This project is licensed under the MIT License. See the [LICENSE](LICENSE) file for the full terms.
