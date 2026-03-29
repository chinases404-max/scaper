from __future__ import annotations

from fastapi import WebSocket


class WebSocketManager:
    def __init__(self) -> None:
        self.active_connections: list[WebSocket] = []

    async def connect(self, websocket: WebSocket) -> None:
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket) -> None:
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)

    async def broadcast_progress(self, session_id: str, data: dict) -> None:
        failed: list[WebSocket] = []
        for connection in self.active_connections:
            try:
                await connection.send_json({"session_id": session_id, "type": "progress", "data": data})
            except Exception:
                failed.append(connection)
        for conn in failed:
            self.disconnect(conn)

