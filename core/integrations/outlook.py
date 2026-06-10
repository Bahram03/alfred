"""Microsoft 365 (Outlook + Calendar + Teams) via Microsoft Graph.

One-time setup:
  1. Register an app at https://entra.microsoft.com → App registrations → New.
     - Name it "khadang" (or anything).
     - Supported account types: "Accounts in this org directory only" if Tabdeal
       requires single-tenant; otherwise pick what your IT allows.
     - Redirect URI: leave blank for device-code flow.
  2. Under API permissions: add Microsoft Graph → Delegated permissions:
     Mail.Read, Mail.ReadWrite, Mail.Send, Calendars.Read, Chat.Read (optional),
     User.Read. Grant admin consent if your tenant requires it.
  3. Under Authentication: enable "Allow public client flows" (device-code).
  4. Copy the Application (client) ID and Directory (tenant) ID. Save them in
     ~/.config/khadang/ms365_oauth.json:
     {"client_id": "...", "tenant_id": "...common-or-tenant-guid..."}
  5. Run `khadang ms365-auth`. It prints a device code; visit
     https://microsoft.com/devicelogin, paste the code, sign in with the
     Tabdeal account. Token saved to ~/.config/khadang/ms365_token.json.

Note: Tabdeal IT may block third-party app registrations. If so, ask InfoSec
to whitelist khadang or use an org-approved client_id.
"""

import json
from pathlib import Path
from typing import Any

import requests

from . import KHADANG_CONFIG_DIR, IntegrationNotConfigured


GRAPH_BASE = 'https://graph.microsoft.com/v1.0'
DEFAULT_SCOPES = [
    'Mail.Read', 'Mail.ReadWrite', 'Mail.Send',
    'Calendars.Read',
    'User.Read',
]
CLIENT_CONFIG_PATH = KHADANG_CONFIG_DIR / 'ms365_oauth.json'
TOKEN_CACHE_PATH = KHADANG_CONFIG_DIR / 'ms365_token.json'


def _load_client_config() -> dict:
    if not CLIENT_CONFIG_PATH.exists():
        raise IntegrationNotConfigured(
            f"MS365 OAuth config not at {CLIENT_CONFIG_PATH}.",
            setup_hint=(
                "Register an app on Entra (Azure AD), then create "
                f"{CLIENT_CONFIG_PATH} with client_id and tenant_id."
            ),
        )
    return json.loads(CLIENT_CONFIG_PATH.read_text())


def _msal_app():
    import msal
    cfg = _load_client_config()
    authority = f"https://login.microsoftonline.com/{cfg['tenant_id']}"
    cache = msal.SerializableTokenCache()
    if TOKEN_CACHE_PATH.exists():
        cache.deserialize(TOKEN_CACHE_PATH.read_text())
    app = msal.PublicClientApplication(cfg['client_id'], authority=authority, token_cache=cache)
    return app, cache


def _save_cache(cache) -> None:
    if cache.has_state_changed:
        TOKEN_CACHE_PATH.write_text(cache.serialize())


def authenticate_device_code() -> None:
    """Run the device-code OAuth flow. Prints code, user opens browser, signs in."""
    app, cache = _msal_app()
    flow = app.initiate_device_flow(scopes=DEFAULT_SCOPES)
    if 'user_code' not in flow:
        raise IntegrationNotConfigured(
            "Failed to start device flow.",
            setup_hint=str(flow),
        )
    print(flow['message'])
    result = app.acquire_token_by_device_flow(flow)
    _save_cache(cache)
    if 'access_token' not in result:
        raise IntegrationNotConfigured(
            f"Auth failed: {result.get('error_description', result)}",
            setup_hint="Try `khadang ms365-auth` again.",
        )


def _access_token() -> str:
    app, cache = _msal_app()
    accounts = app.get_accounts()
    if not accounts:
        raise IntegrationNotConfigured(
            "No MS365 account signed in.",
            setup_hint="Run `khadang ms365-auth` first.",
        )
    result = app.acquire_token_silent(DEFAULT_SCOPES, account=accounts[0])
    _save_cache(cache)
    if not result or 'access_token' not in result:
        raise IntegrationNotConfigured(
            "MS365 token expired and refresh failed.",
            setup_hint="Run `khadang ms365-auth` to re-authenticate.",
        )
    return result['access_token']


def _graph(method: str, path: str, **kwargs) -> Any:
    headers = kwargs.pop('headers', {})
    headers['Authorization'] = f'Bearer {_access_token()}'
    headers.setdefault('Accept', 'application/json')
    if 'json' in kwargs:
        headers.setdefault('Content-Type', 'application/json')
    url = path if path.startswith('http') else GRAPH_BASE + path
    response = requests.request(method, url, headers=headers, timeout=30, **kwargs)
    response.raise_for_status()
    if not response.content:
        return None
    return response.json()


def list_inbox(top: int = 20, since_iso: str | None = None, from_address: str | None = None) -> list[dict]:
    params = {'$top': top, '$orderby': 'receivedDateTime desc',
              '$select': 'id,subject,from,receivedDateTime,isRead,bodyPreview,webLink'}
    filters = []
    if since_iso:
        filters.append(f"receivedDateTime ge {since_iso}")
    if from_address:
        filters.append(f"from/emailAddress/address eq '{from_address}'")
    if filters:
        params['$filter'] = ' and '.join(filters)
    data = _graph('GET', '/me/mailFolders/Inbox/messages', params=params)
    return data.get('value', [])


def list_unread(top: int = 20) -> list[dict]:
    return list_inbox(top=top, since_iso=None) and _graph(
        'GET',
        '/me/mailFolders/Inbox/messages',
        params={
            '$top': top, '$orderby': 'receivedDateTime desc',
            '$select': 'id,subject,from,receivedDateTime,isRead,bodyPreview,webLink',
            '$filter': 'isRead eq false',
        },
    ).get('value', [])


def create_draft(to: list[str], subject: str, body_text: str, cc: list[str] | None = None) -> dict:
    payload = {
        'subject': subject,
        'body': {'contentType': 'Text', 'content': body_text},
        'toRecipients': [{'emailAddress': {'address': a}} for a in to],
    }
    if cc:
        payload['ccRecipients'] = [{'emailAddress': {'address': a}} for a in cc]
    return _graph('POST', '/me/messages', json=payload)


def list_calendar_events(start_iso: str, end_iso: str, top: int = 50) -> list[dict]:
    params = {
        '$select': 'id,subject,start,end,location,attendees,organizer,isOnlineMeeting,webLink',
        '$orderby': 'start/dateTime',
        '$top': top,
        'startDateTime': start_iso,
        'endDateTime': end_iso,
    }
    data = _graph('GET', '/me/calendarView', params=params)
    return data.get('value', [])


def whoami() -> dict:
    return _graph('GET', '/me')
