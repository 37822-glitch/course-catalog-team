"""RT-01–03. Ticket consumption and registry changes run on one ASGI loop."""

import asyncio
import json
import logging
import secrets
from contextlib import suppress
from time import monotonic

from fastapi import APIRouter, Response, WebSocket, WebSocketDisconnect
from pydantic import BaseModel

from auth import CurrentUser
from config import settings
from problem import responses

router = APIRouter(tags=["Live counters"])
log = logging.getLogger(__name__)
_tickets: dict[str, tuple[int, float]] = {}
_clients: dict[int, set[WebSocket]] = {}


class Ticket(BaseModel):
    ticket: str


@router.post("/ws/ticket", response_model=Ticket, responses=responses(401))
async def issue_one_time_ticket(user: CurrentUser, response: Response) -> Ticket:
    """Issue a single-use WebSocket ticket valid for 30 seconds."""
    now = monotonic()
    for key, (_, expiry) in list(_tickets.items()):
        if expiry <= now:
            del _tickets[key]
    token = secrets.token_urlsafe(32)
    _tickets[token] = (user.id, now + 30)
    response.headers["Cache-Control"] = "no-store"
    return Ticket(ticket=token)


def _remove(user_id: int, ws: WebSocket) -> None:
    sockets = _clients.get(user_id)
    if sockets:
        sockets.discard(ws)
        if not sockets:
            del _clients[user_id]


async def _deliver(user_id: int, ws: WebSocket, event: dict) -> None:
    try:
        await asyncio.wait_for(ws.send_json(event), timeout=1)
    except (TimeoutError, WebSocketDisconnect, OSError, RuntimeError):
        _remove(user_id, ws)
        with suppress(WebSocketDisconnect, RuntimeError, OSError, TimeoutError):
            await asyncio.wait_for(ws.close(), timeout=0.25)


async def broadcast(event: dict) -> None:
    """Called after commit by both transports. A dropped peer cannot block the rest."""
    await asyncio.gather(
        *(
            _deliver(user_id, socket, event)
            for user_id, sockets in _clients.items()
            for socket in sockets
        ),
        return_exceptions=True,
    )


def _is_ping(text: str | None) -> bool:
    if not text or len(text.encode()) > 1024:
        return False
    try:
        return json.loads(text) == {"type": "ping"}
    except (ValueError, RecursionError):
        return False


@router.websocket("/ws")
async def counters(ws: WebSocket) -> None:
    if ws.headers.get("origin") not in settings.origins:
        log.warning("WebSocket denied status=403 actor=guest reason=invalid_origin")
        await ws.close(code=4401)
        return
    entry = _tickets.pop(ws.query_params.get("ticket", ""), None)
    if not entry or entry[1] <= monotonic():
        log.warning(
            "WebSocket denied status=403 actor=guest reason=missing_or_expired_ticket"
        )
        await ws.close(code=4401)
        return

    user_id, _ = entry
    await ws.accept()
    peers = _clients.setdefault(user_id, set())
    if len(peers) >= 5:
        log.warning("WebSocket denied (4429) user=%s", user_id)
        await ws.close(code=4429)
        return
    peers.add(ws)
    try:
        while True:
            message = await ws.receive()
            if message["type"] == "websocket.disconnect":
                return
            if not _is_ping(message.get("text")):
                _remove(user_id, ws)
                await ws.close(code=1008)
                return
            await ws.send_json({"type": "pong"})
    except (WebSocketDisconnect, OSError):
        pass
    finally:
        _remove(user_id, ws)
