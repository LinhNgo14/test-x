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


@router.websocket("/ws/projects")
async def websocket_projects_broadcast(websocket: WebSocket):
    """
    WebSocket endpoint for broadcast updates to project list
    
    Use case: Project list page listening to all project status changes
    
    Flow:
        1. Accept WebSocket connection
        2. Subscribe to broadcast channel
        3. Keep connection alive with ping/pong
        4. Cleanup on disconnect
    """
    logger.info("[WebSocket] Broadcast connection request")

    try:
        await websocket.accept()
        logger.info("[WebSocket] Broadcast connection accepted")

        # Subscribe to broadcast channel
        await websocket_manager.subscribe_broadcast(websocket)

        # Send confirmation
        await websocket.send_json(
            {
                "type": "connection_established",
                "channel": "broadcast",
                "message": "Successfully connected to project updates broadcast",
            }
        )

        # Keep alive
        try:
            while True:
                data = await websocket.receive_text()
                logger.debug(f"[WebSocket] Broadcast received: {data}")

                if data == "ping":
                    await websocket.send_text("pong")

        except WebSocketDisconnect:
            logger.info("[WebSocket] Broadcast client disconnected")
        except Exception as e:
            logger.error(f"[WebSocket] Broadcast error: {e}")

    except Exception as e:
        logger.error(f"[WebSocket] Broadcast connection failed: {e}")

    finally:
        try:
            await websocket_manager.unsubscribe_broadcast(websocket)
            logger.info("[WebSocket] Broadcast cleanup complete")
        except Exception as e:
            logger.error(f"[WebSocket] Broadcast cleanup error: {e}")


@router.get("/ws/stats")
async def get_websocket_stats():
    """
    Get WebSocket connection statistics (for monitoring/debugging)

    Returns:
        Dictionary with connection stats
    """
    total_connections = await websocket_manager.get_total_connections()

    return {"total_connections": total_connections, "status": "active"}
