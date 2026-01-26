"""
WebSocket Connection Manager
Manages WebSocket connections and project subscriptions
"""

import logging
import json
from typing import Dict, List, Set
from fastapi import WebSocket
from asyncio import Lock

logger = logging.getLogger(__name__)


class WebSocketConnectionManager:
    """
    Manages WebSocket connections for real-time project status updates

    Features:
    - Map project_id to multiple WebSocket connections
    - Thread-safe connection management
    - Broadcasting messages to project subscribers
    - Automatic cleanup of closed connections
    """

    def __init__(self):
        # project_id -> set of WebSocket connections
        self._connections: Dict[str, Set[WebSocket]] = {}
        # Lock for thread-safe operations
        self._lock = Lock()

    async def subscribe(self, project_id: str, websocket: WebSocket) -> None:
        """
        Subscribe a WebSocket connection to a project_id

        Args:
            project_id: Project ID to subscribe to
            websocket: WebSocket connection
        """
        async with self._lock:
            if project_id not in self._connections:
                self._connections[project_id] = set()

            self._connections[project_id].add(websocket)

            logger.info(
                f"[WebSocketManager] Client subscribed - project_id={project_id}, "
                f"total_subscribers={len(self._connections[project_id])}"
            )

    async def unsubscribe(self, project_id: str, websocket: WebSocket) -> None:
        """
        Unsubscribe a WebSocket connection from a project_id

        Args:
            project_id: Project ID to unsubscribe from
            websocket: WebSocket connection
        """
        async with self._lock:
            if project_id in self._connections:
                self._connections[project_id].discard(websocket)

                # Clean up empty project entries
                if not self._connections[project_id]:
                    del self._connections[project_id]
                    logger.info(
                        f"[WebSocketManager] No more subscribers - project_id={project_id}"
                    )
                else:
                    logger.info(
                        f"[WebSocketManager] Client unsubscribed - project_id={project_id}, "
                        f"remaining_subscribers={len(self._connections[project_id])}"
                    )

    async def broadcast_to_project(self, project_id: str, message: dict) -> int:
        """
        Broadcast a message to all subscribers of a project

        Args:
            project_id: Project ID to broadcast to
            message: Message dictionary to send (will be JSON serialized)

        Returns:
            Number of clients that received the message
        """
        async with self._lock:
            if project_id not in self._connections:
                logger.debug(
                    f"[WebSocketManager] No subscribers for project_id={project_id}"
                )
                return 0

            # Get current connections (copy to avoid modification during iteration)
            connections = list(self._connections[project_id])

        # Serialize message once
        try:
            message_json = json.dumps(message)
        except (TypeError, ValueError) as e:
            logger.error(
                f"[WebSocketManager] Failed to serialize message: {e}, message={message}"
            )
            return 0

        # Broadcast to all connections
        success_count = 0
        failed_connections = []

        for websocket in connections:
            try:
                await websocket.send_text(message_json)
                success_count += 1
            except Exception as e:
                logger.warning(
                    f"[WebSocketManager] Failed to send to client: {e}, "
                    f"project_id={project_id}"
                )
                failed_connections.append(websocket)

        # Clean up failed connections
        if failed_connections:
            async with self._lock:
                for ws in failed_connections:
                    self._connections[project_id].discard(ws)

                # Clean up empty project entries
                if (
                    project_id in self._connections
                    and not self._connections[project_id]
                ):
                    del self._connections[project_id]

        logger.info(
            f"[WebSocketManager] Broadcast complete - project_id={project_id}, "
            f"success={success_count}, failed={len(failed_connections)}"
        )

        return success_count

    async def get_subscriber_count(self, project_id: str) -> int:
        """
        Get the number of subscribers for a project

        Args:
            project_id: Project ID

        Returns:
            Number of active subscribers
        """
        async with self._lock:
            return len(self._connections.get(project_id, set()))

    async def get_total_connections(self) -> int:
        """
        Get total number of active connections across all projects

        Returns:
            Total number of connections
        """
        async with self._lock:
            return sum(len(conns) for conns in self._connections.values())


# Create singleton instance
websocket_manager = WebSocketConnectionManager()
