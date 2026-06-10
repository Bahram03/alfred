"""Google Drive + Sheets + Docs integration for khadang.

One-time setup:
  1. Go to https://console.cloud.google.com and create (or pick) a project.
  2. Enable: Drive API, Sheets API, Docs API.
  3. Create OAuth 2.0 Client ID, application type "Desktop app".
  4. Download the JSON file, save it to ~/.config/khadang/google_oauth_client.json.
  5. Run `khadang gdrive-auth` — opens a browser for one-time consent;
     stores the user token at ~/.config/khadang/google_token.json.

After that, all read/write calls work without prompting.
"""

import json
from pathlib import Path
from typing import Any

from . import KHADANG_CONFIG_DIR, IntegrationNotConfigured


SCOPES = [
    'https://www.googleapis.com/auth/drive.readonly',
    'https://www.googleapis.com/auth/spreadsheets',
    'https://www.googleapis.com/auth/documents',
]

CLIENT_SECRETS_PATH = KHADANG_CONFIG_DIR / 'google_oauth_client.json'
TOKEN_PATH = KHADANG_CONFIG_DIR / 'google_token.json'


def _load_credentials():
    from google.oauth2.credentials import Credentials
    from google.auth.transport.requests import Request

    if not TOKEN_PATH.exists():
        raise IntegrationNotConfigured(
            "Google not authenticated.",
            setup_hint="Run `khadang gdrive-auth` first.",
        )
    creds = Credentials.from_authorized_user_file(str(TOKEN_PATH), SCOPES)
    if creds.expired and creds.refresh_token:
        creds.refresh(Request())
        TOKEN_PATH.write_text(creds.to_json())
    return creds


def authenticate_interactive() -> None:
    """Run the one-time OAuth consent flow. Saves token to disk."""
    from google_auth_oauthlib.flow import InstalledAppFlow

    if not CLIENT_SECRETS_PATH.exists():
        raise IntegrationNotConfigured(
            f"OAuth client not found at {CLIENT_SECRETS_PATH}.",
            setup_hint=(
                "Download a Desktop OAuth client JSON from Google Cloud Console "
                f"and save it as {CLIENT_SECRETS_PATH}. Then re-run."
            ),
        )
    flow = InstalledAppFlow.from_client_secrets_file(str(CLIENT_SECRETS_PATH), SCOPES)
    creds = flow.run_local_server(port=0)
    TOKEN_PATH.write_text(creds.to_json())


def _service(api: str, version: str):
    from googleapiclient.discovery import build
    return build(api, version, credentials=_load_credentials(), cache_discovery=False)


def sheets():
    return _service('sheets', 'v4').spreadsheets()


def drive():
    return _service('drive', 'v3').files()


def docs():
    return _service('docs', 'v1').documents()


def read_sheet(spreadsheet_id: str, range_: str) -> list[list[Any]]:
    res = sheets().values().get(spreadsheetId=spreadsheet_id, range=range_).execute()
    return res.get('values', [])


def append_to_sheet(spreadsheet_id: str, range_: str, rows: list[list[Any]]) -> dict:
    return (
        sheets()
        .values()
        .append(
            spreadsheetId=spreadsheet_id,
            range=range_,
            valueInputOption='USER_ENTERED',
            insertDataOption='INSERT_ROWS',
            body={'values': rows},
        )
        .execute()
    )


def find_docs(query: str, mime_types: list[str] | None = None, limit: int = 20) -> list[dict]:
    q = f"name contains '{query.replace(chr(39), chr(92) + chr(39))}'"
    if mime_types:
        mime_clause = ' or '.join(f"mimeType='{m}'" for m in mime_types)
        q = f"({q}) and ({mime_clause})"
    res = drive().list(
        q=q,
        pageSize=limit,
        fields='files(id,name,mimeType,webViewLink,modifiedTime,owners(displayName))',
        orderBy='modifiedTime desc',
    ).execute()
    return res.get('files', [])


def read_doc_text(doc_id: str) -> str:
    doc = docs().get(documentId=doc_id).execute()
    out = []
    for el in doc.get('body', {}).get('content', []):
        para = el.get('paragraph')
        if not para:
            continue
        for run in para.get('elements', []):
            text_run = run.get('textRun')
            if text_run:
                out.append(text_run.get('content', ''))
    return ''.join(out)


def daily_report_config() -> dict:
    """User-specific config for the daily report sheet.

    Expected ~/.config/khadang/google_daily_report.json:
        {"spreadsheet_id": "...", "tab": "2026", "columns": ["date","yesterday","today","blockers","mrs"]}
    """
    path = KHADANG_CONFIG_DIR / 'google_daily_report.json'
    if not path.exists():
        raise IntegrationNotConfigured(
            f"Daily report config not set at {path}.",
            setup_hint=(
                f"Create {path} with keys spreadsheet_id, tab, columns. "
                "The spreadsheet_id is the long string in the sheet URL."
            ),
        )
    return json.loads(path.read_text())


def append_daily_report_row(
    date_str: str,
    yesterday_lines: list[str],
    today_lines: list[str],
    blockers: list[str],
    mr_links: list[str],
) -> dict:
    cfg = daily_report_config()
    row = [
        date_str,
        '\n'.join(f"- {line}" for line in yesterday_lines),
        '\n'.join(f"- {line}" for line in today_lines),
        '\n'.join(f"- {line}" for line in blockers),
        '\n'.join(mr_links),
    ]
    return append_to_sheet(cfg['spreadsheet_id'], cfg['tab'], [row])
