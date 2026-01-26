"""
WebSocket API endpoints
Handle WebSocket connections for real-time project updates
"""

import logging
import asyncio
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from .websocket_manager import websocket_manager

logger = logging.getLogger(__name__)
router = APIRouter()


@router.websocket("/ws/project/{project_id}")
async def websocket_project_endpoint(websocket: WebSocket, project_id: str):
    """
    WebSocket endpoint for real-time project status updates

    Args:
        websocket: WebSocket connection
        project_id: Project ID to subscribe to

    Flow:
        1. Accept WebSocket connection
        2. Subscribe to project_id
        3. Keep connection alive with ping/pong
        4. Handle incoming messages (optional)
        5. Cleanup on disconnect
    """
    logger.info(f"[WebSocket] Connection request - project_id={project_id}")

    try:
        # Accept WebSocket connection
        await websocket.accept()
        logger.info(f"[WebSocket] Connection accepted - project_id={project_id}")

        # Subscribe to project updates
        await websocket_manager.subscribe(project_id, websocket)

        # Send initial connection confirmation
        await websocket.send_json(
            {
                "type": "connection_established",
                "project_id": project_id,
                "message": "Successfully connected to project updates",
            }
        )

        # Keep connection alive and handle incoming messages
        try:
            while True:
                # Wait for messages from client (e.g., ping, heartbeat)
                # This also keeps the connection alive
                data = await websocket.receive_text()

                # Optional: Handle client messages
                logger.debug(
                    f"[WebSocket] Received from client - project_id={project_id}, data={data}"
                )

                # Respond to ping with pong (if implementing heartbeat)
                if data == "ping":
                    await websocket.send_text("pong")

        except WebSocketDisconnect:
            logger.info(f"[WebSocket] Client disconnected - project_id={project_id}")
        except Exception as e:
            logger.error(
                f"[WebSocket] Error in connection loop - project_id={project_id}: {e}"
            )

    except Exception as e:
        logger.error(
            f"[WebSocket] Failed to establish connection - project_id={project_id}: {e}"
        )

    finally:
        # Cleanup: Unsubscribe on disconnect
        try:
            await websocket_manager.unsubscribe(project_id, websocket)
            logger.info(f"[WebSocket] Cleanup complete - project_id={project_id}")
        except Exception as e:
            logger.error(
                f"[WebSocket] Error during cleanup - project_id={project_id}: {e}"
            )


@router.get("/ws/stats")
async def get_websocket_stats():
    """
    Get WebSocket connection statistics (for monitoring/debugging)

    Returns:
        Dictionary with connection stats
    """
    total_connections = await websocket_manager.get_total_connections()

    return {"total_connections": total_connections, "status": "active"}
