import asyncio
import json
from collections import defaultdict
from datetime import datetime, timezone
from typing import Any, Dict, Set
from uuid import UUID

from fastapi import WebSocket


class RealtimeConnectionManager:
    """Manages per-pharmacy WebSocket and SSE event streams."""

    def __init__(self):
        self._ws_connections: Dict[str, Set[WebSocket]] = defaultdict(set)
        self._sse_queues: Dict[str, Set[asyncio.Queue]] = defaultdict(set)

    async def connect_ws(self, pharmacy_id: UUID | str, websocket: WebSocket) -> None:
        await websocket.accept()
        self._ws_connections[str(pharmacy_id)].add(websocket)

    def disconnect_ws(self, pharmacy_id: UUID | str, websocket: WebSocket) -> None:
        key = str(pharmacy_id)
        if key in self._ws_connections:
            self._ws_connections[key].discard(websocket)

    def register_sse(self, pharmacy_id: UUID | str) -> asyncio.Queue:
        queue: asyncio.Queue = asyncio.Queue(maxsize=100)
        self._sse_queues[str(pharmacy_id)].add(queue)
        return queue

    def unregister_sse(self, pharmacy_id: UUID | str, queue: asyncio.Queue) -> None:
        key = str(pharmacy_id)
        if key in self._sse_queues:
            self._sse_queues[key].discard(queue)

    async def broadcast(self, pharmacy_id: UUID | str, event_type: str, payload: Dict[str, Any]) -> None:
        key = str(pharmacy_id)
        message = {
            "event": event_type,
            "pharmacy_id": key,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "data": payload,
        }
        serialized = json.dumps(message, default=str)

        stale: list[WebSocket] = []
        for ws in list(self._ws_connections.get(key, set())):
            try:
                await ws.send_text(serialized)
            except Exception:
                stale.append(ws)
        for ws in stale:
            self.disconnect_ws(key, ws)

        for queue in list(self._sse_queues.get(key, set())):
            try:
                queue.put_nowait(serialized)
            except asyncio.QueueFull:
                pass


realtime_manager = RealtimeConnectionManager()
