"""
MQTT API endpoints
Handle MQTT subscription and message retrieval
"""

import logging
import json
import asyncio
from typing import Optional
from fastapi import APIRouter
from slowapi import Limiter
from slowapi.util import get_remote_address
from pydantic import ValidationError

from app.services.mqtt_service import mqtt_service
from app.services.project_service import project_service
from app.utils.constants import GET_PROJECT_STATUS_TOPIC, ProjectStatus
from app.services.logs_service import save_exception_log_sync, LogLevel
from cec_docifycode_common.schemas.status_schema import StatusMessage
from ..websocket.websocket_manager import websocket_manager
from cec_docifycode_common.mqtt.mqtt_client import MQTTClient

logger = logging.getLogger(__name__)
router = APIRouter()
limiter = Limiter(key_func=get_remote_address)


# Queue for status messages to be processed asynchronously
# Using asyncio.Queue for proper async blocking instead of polling
# Queue contains tuples of (StatusMessage, topic)
_status_message_queue: asyncio.Queue[tuple[StatusMessage, str]] = asyncio.Queue()
_processing_task: Optional[asyncio.Task] = None


def _handle_status_message(topic: str, payload: str) -> None:
    """Handle incoming status message from /docifycode/status topic"""
    logger.info(
        f"[_handle_status_message] ===== CALLBACK CALLED ===== topic={topic}, payload={payload}, payload_length={len(payload)}"
    )

    try:
        # Parse JSON message
        if not payload or payload.strip() == "":
            logger.warning("[_handle_status_message] Empty payload")
            return

        payload_dict = json.loads(payload)
        status_msg = StatusMessage.model_validate(payload_dict)

        logger.info(
            f"[_handle_status_message] Validated message - project_id={status_msg.project_id}, status={status_msg.status}"
        )

        # Add to queue for async processing with topic
        # Store topic in a tuple (status_msg, topic)
        _status_message_queue.put_nowait((status_msg, topic))
        logger.info(
            f"[_handle_status_message] Added to queue - queue_size={_status_message_queue.qsize()}"
        )

    except json.JSONDecodeError as e:
        logger.error(f"[_handle_status_message] Invalid JSON: {e}, payload={payload}")
    except ValidationError as e:
        logger.error(
            f"[_handle_status_message] Validation error: {e}, payload={payload}"
        )
    except Exception as e:
        error_message = f"[_handle_status_message] Error: {e}"
        logger.error(error_message)
        save_exception_log_sync(e, error_message, __name__)


async def _process_status_update(status_msg: StatusMessage, topic: str) -> None:
    """Process status update for project"""
    logger.info(
        f"[_process_status_update] Start - project_id={status_msg.project_id}, status={status_msg.status}"
    )

    if not status_msg.project_id or not status_msg.status:
        logger.warning("[_process_status_update] Missing project_id or status")
        return

    try:
        project_id = status_msg.project_id
        status_value = status_msg.status
        # Call project service to update status in DB
        is_updated = await project_service.update_project_status(
            project_id=project_id, status=status_value
        )

        if not is_updated:
            logger.warning(
                f"[_process_status_update] Failed to update status - project_id={project_id}"
            )
            return

        logger.info(
            f"[_process_status_update] Successfully updated status - project_id={project_id}, status={status_value}"
        )

        # Broadcast status update via WebSocket to subscribed clients
        try:
            websocket_message = {
                "type": "status_update",
                "project_id": project_id,
                "status": status_value,
            }
            # Send to project-specific subscribers
            subscriber_count = await websocket_manager.broadcast_to_project(
                project_id, websocket_message
            )
            logger.info(
                f"[_process_status_update] WebSocket broadcast sent - project_id={project_id}, subscribers={subscriber_count}"
            )

            # Also broadcast to broadcast channel (for project list)
            broadcast_count = await websocket_manager.broadcast_to_all(
                websocket_message
            )
            logger.info(
                f"[_process_status_update] Broadcast channel sent - project_id={project_id}, broadcast_subscribers={broadcast_count}"
            )
        except Exception as ws_error:
            # Don't fail the entire status update if WebSocket broadcast fails
            logger.error(
                f"[_process_status_update] WebSocket broadcast failed - project_id={project_id}: {ws_error}"
            )

        # Check if status is completed, then clear retention
        if status_value == ProjectStatus.COMPLETED:
            logger.info(
                f"[_process_status_update] Status is completed, clearing retention - topic={topic}, project_id={project_id}"
            )
            # Get MQTT client instance and clear retention for the specific topic
            client = await mqtt_service.get_client()
            if client is None:
                logger.warning(
                    f"[_process_status_update] MQTT client not available, cannot clear retention - topic={topic}, project_id={project_id}"
                )
                return
            client.clear_retention(topic=topic)

    except Exception as e:
        error_message = f"[_process_status_update] Error - project_id={project_id}: {e}"
        logger.error(error_message)
        save_exception_log_sync(e, error_message, __name__)


async def _process_message_queue() -> None:
    """Background task to process status messages from queue

    Uses asyncio.Queue for proper async blocking instead of polling.
    This is the standard Python async pattern.
    """
    logger.info("[_process_message_queue] Start background processing")

    try:
        while True:
            # Block until message is available (no polling)
            # Queue now contains tuples of (status_msg, topic)
            status_msg, topic = await _status_message_queue.get()
            try:
                logger.info(
                    f"[_process_message_queue] Processing message - project_id={status_msg.project_id}, status={status_msg.status}, topic={topic}"
                )
                await _process_status_update(status_msg, topic)
            except Exception as e:
                error_message = (
                    f"[_process_message_queue] Error processing message: {e}"
                )
                logger.error(error_message)
                save_exception_log_sync(e, error_message, __name__)
            finally:
                # Mark task as done
                _status_message_queue.task_done()

    except asyncio.CancelledError:
        logger.info("[_process_message_queue] Background task cancelled")
    except Exception as e:
        error_message = f"[_process_message_queue] Error: {e}"
        logger.error(error_message)
        save_exception_log_sync(e, error_message, __name__)


async def subscribe_status_topic() -> None:
    """Subscribe to MQTT topic /docifycode/status/and handle project status updates

    This function runs as a persistent background task that continuously
    attempts to connect and subscribe until successful.
    """
    logger.info("[subscribe_status_topic] Start - Background task started")

    # Constants
    RETRY_INTERVAL = 15  # Wait 15 seconds between retry attempts
    CONNECTION_CHECK_INTERVAL = 0.5  # Check connection status every 0.5 seconds
    MAX_CONNECTION_WAIT = 10  # Maximum wait time for connection to establish

    topic = GET_PROJECT_STATUS_TOPIC + "+"

    while True:
        try:
            # Get client (this will connect if not already connected)
            client = await mqtt_service.get_client()
            if client is None:
                logger.warning(
                    f"[subscribe_status_topic] MQTT client not available, will retry in {RETRY_INTERVAL}s"
                )
                await asyncio.sleep(RETRY_INTERVAL)
                continue

            # Wait for connection to be established
            # is_connected is set in _on_connect callback which may take a moment
            connection_wait_count = 0
            max_wait_attempts = int(MAX_CONNECTION_WAIT / CONNECTION_CHECK_INTERVAL)

            while not client.is_connected and connection_wait_count < max_wait_attempts:
                await asyncio.sleep(CONNECTION_CHECK_INTERVAL)
                connection_wait_count += 1

            if not client.is_connected:
                logger.warning(
                    f"[subscribe_status_topic] MQTT client not connected, will retry in {RETRY_INTERVAL}s"
                )
                await asyncio.sleep(RETRY_INTERVAL)
                continue

            # Subscribe to topic to receive status messages
            logger.info(
                f"[subscribe_status_topic] Attempting to subscribe to topic: {topic}"
            )

            success = client.subscribe(
                topic=topic, callback=_handle_status_message, qos=2
            )

            if success:
                logger.info(
                    f"[subscribe_status_topic] Successfully subscribed to topic: {topic}"
                )
                logger.info(
                    f"[subscribe_status_topic] Callback registered: {_handle_status_message.__name__}"
                )

                # Start background task to process messages
                global _processing_task
                if _processing_task is None or _processing_task.done():
                    _processing_task = asyncio.create_task(_process_message_queue())
                    logger.info(
                        "[subscribe_status_topic] Background message processor started"
                    )

                # Successfully subscribed, exit the retry loop
                logger.info("[subscribe_status_topic] Success - Subscription completed")
                break
            else:
                logger.warning(
                    f"[subscribe_status_topic] Failed to subscribe to topic: {topic}, will retry in {RETRY_INTERVAL}s"
                )
                await asyncio.sleep(RETRY_INTERVAL)

        except ConnectionError as e:
            logger.warning(
                f"[subscribe_status_topic] Connection error: {e}, will retry in {RETRY_INTERVAL}s"
            )
            await asyncio.sleep(RETRY_INTERVAL)
        except asyncio.CancelledError:
            logger.info("[subscribe_status_topic] Background task cancelled")
            break
        except Exception as e:
            error_message = f"[subscribe_status_topic] Error: {e}"
            logger.error(error_message)
            save_exception_log_sync(e, error_message, __name__)
            logger.warning(
                f"[subscribe_status_topic] Will retry in {RETRY_INTERVAL}s after error"
            )
            await asyncio.sleep(RETRY_INTERVAL)
