from datetime import datetime, timedelta
import os
from google.auth.transport.requests import Request
from google.auth.exceptions import RefreshError
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build


SCOPES = [
    "https://www.googleapis.com/auth/calendar"
]

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


CREDENTIALS_FILE = os.path.join(BASE_DIR, "credentials.json")

TOKEN_FILE = os.path.join(BASE_DIR, "token.json")


def _authorize():
    flow = InstalledAppFlow.from_client_secrets_file(CREDENTIALS_FILE, SCOPES)
    return flow.run_local_server(port=0, prompt="consent")


def _is_invalid_grant(error: RefreshError) -> bool:
    return any(
        isinstance(detail, dict) and detail.get("error") == "invalid_grant"
        for detail in error.args
    ) or "invalid_grant" in str(error)


def get_calendar_service():
    creds = None
    if os.path.exists(TOKEN_FILE):
        creds = Credentials.from_authorized_user_file(TOKEN_FILE, SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            try:
                creds.refresh(Request())
            except RefreshError as error:
                if not _is_invalid_grant(error):
                    raise
                creds = _authorize()
        else:
            creds = _authorize()
        with open(TOKEN_FILE, "w") as token:
            token.write(creds.to_json())
    service = build("calendar", "v3", credentials=creds)
    return service