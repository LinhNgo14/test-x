"""
MQTT Service - Singleton service for MQTT client management.
"""

import logging
import asyncio
from typing import Optional

from cec_docifycode_common.mqtt.mqtt_client import MQTTClient
from config_gateway import Config

logger = logging.getLogger(__name__)

# Constants
CONNECTION_CHECK_INTERVAL = 15  # Check connection every 15 seconds
INITIAL_CONNECT_DELAY = 2  # Wait 2 seconds after app start before connecting
MAX_RECONNECT_WAIT = 15  # Max wait time for paho-mqtt auto-reconnect


class MQTTService:
    """Singleton service for managing MQTT client connection."""

    _instance: Optional["MQTTService"] = None
    _client: Optional[MQTTClient] = None
    _monitoring_task: Optional[asyncio.Task] = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    # region Public Methods

    async def get_client(self) -> Optional[MQTTClient]:
        """
        Get or create MQTT client instance.

        Returns:
            MQTTClient: Connected MQTT client instance or None if connection failed
        """
        try:
            if self._client is None:
                return await self._create_and_connect_client()

            if not self._client.is_connected:
                logger.error(
                    f"[get_client] MQTT client is not connected to {Config.MQTT_BROKER_HOST}:{Config.MQTT_BROKER_PORT}"
                )
                return None

            return self._client
        except Exception as e:
            logger.error(f"[get_client] Error getting client: {e}", exc_info=True)
            return None

    def start_monitoring(self) -> None:
        """Start background task to monitor and auto-reconnect MQTT connection."""
        try:
            if self._monitoring_task is not None and not self._monitoring_task.done():
                logger.warning(
                    "[start_monitoring] Monitoring task already running, skipping start"
                )
                return

            self._monitoring_task = asyncio.create_task(
                self._monitor_and_reconnect_mqtt()
            )
            logger.info("[start_monitoring] MQTT connection monitoring task started")
        except Exception as e:
            logger.error(
                f"[start_monitoring] Error starting monitoring: {e}", exc_info=True
            )

    # endregion

    # region Private Methods

    async def _create_and_connect_client(self) -> Optional[MQTTClient]:
        """Create and connect new MQTT client instance with persistent session."""
        try:
            broker_host = Config.MQTT_BROKER_HOST
            broker_port = Config.MQTT_BROKER_PORT

            # Use persistent session (clean_session=False) to enable message queuing
            # when consumer is offline. This ensures messages published during downtime
            # are delivered after reconnection.
            self._client = MQTTClient(
                client_id="api_test_publisher",
                broker_host=broker_host,
                broker_port=broker_port,
                keepalive=Config.MQTT_KEEPALIVE,
                username=Config.MQTT_USERNAME,
                password=Config.MQTT_PASSWORD,
                default_qos=Config.MQTT_DEFAULT_QOS,
                clean_session=False,  # Persistent session for reliable message delivery
            )

            if not await self._client.connect():
                logger.error(
                    f"[_create_and_connect_client] Failed to connect to MQTT broker at {broker_host}:{broker_port}"
                )
                self._client = None
                return None

            return self._client
        except Exception as e:
            logger.error(f"[_create_and_connect_client] Error: {e}", exc_info=True)
            self._client = None
            return None

    async def _monitor_and_reconnect_mqtt(self) -> None:
        """
        Background task to monitor MQTT connection and auto-reconnect.
        1. Connects MQTT when app starts
        2. Monitors connection status periodically
        3. Automatically reconnects if disconnected
        """
        try:
            logger.info("[_monitor_and_reconnect_mqtt] Background task started")

            await asyncio.sleep(INITIAL_CONNECT_DELAY)
            await self._perform_initial_connect()

            # Monitoring loop
            while True:
                await asyncio.sleep(CONNECTION_CHECK_INTERVAL)
                await self._check_and_reconnect()

        except asyncio.CancelledError:
            logger.info("[_monitor_and_reconnect_mqtt] Background task cancelled")
        except Exception as e:
            logger.error(
                f"[_monitor_and_reconnect_mqtt] Unexpected error: {e}",
                exc_info=True,
            )

    async def _perform_initial_connect(self) -> None:
        """Perform initial connection attempt."""
        try:
            if self._client is None or not self._client.is_connected:
                logger.info("[_perform_initial_connect] Attempting initial connection")
                client = await self.get_client()

                if client is not None and client.is_connected:
                    logger.info(
                        "[_perform_initial_connect] Initial connection successful"
                    )
                else:
                    logger.warning(
                        "[_perform_initial_connect] Initial connection failed, will retry in monitoring loop"
                    )
        except Exception as e:
            logger.error(f"[_perform_initial_connect] Error: {e}", exc_info=True)

    async def _check_and_reconnect(self) -> None:
        """Check connection status and reconnect if needed."""
        try:
            if self._client is None:
                await self._handle_missing_client()
                return

            if not self._client.is_connected:
                await self._handle_disconnected_client()
        except Exception as e:
            logger.error(f"[_check_and_reconnect] Error: {e}", exc_info=True)
            await asyncio.sleep(CONNECTION_CHECK_INTERVAL)

    async def _handle_missing_client(self) -> None:
        """Handle case when client is None."""
        try:
            logger.warning(
                "[_handle_missing_client] Client is None, attempting to create and connect"
            )
            client = await self.get_client()

            if client is not None and client.is_connected:
                logger.info(
                    "[_handle_missing_client] Client created and connected successfully"
                )
        except Exception as e:
            logger.error(f"[_handle_missing_client] Error: {e}", exc_info=True)

    async def _handle_disconnected_client(self) -> None:
        """Handle disconnected client and attempt reconnection."""
        try:
            logger.warning(
                "[_handle_disconnected_client] Client disconnected, attempting reconnect"
            )

            # Check if paho-mqtt can auto-reconnect
            if await self._wait_for_auto_reconnect():
                logger.info(
                    "[_handle_disconnected_client] Paho-mqtt auto-reconnected successfully"
                )
                return

            # Manual reconnect
            await self._perform_manual_reconnect()
        except Exception as e:
            logger.error(f"[_handle_disconnected_client] Error: {e}", exc_info=True)

    async def _wait_for_auto_reconnect(self) -> bool:
        """
        Wait for paho-mqtt to auto-reconnect if conditions are met.

        Returns:
            bool: True if auto-reconnect succeeded, False otherwise
        """
        try:
            is_loop_running = self._is_loop_running()
            has_auto_reconnect = self._client.auto_reconnect

            if not (is_loop_running and has_auto_reconnect):
                return False

            logger.info(
                "[_wait_for_auto_reconnect] Waiting for paho-mqtt auto-reconnect"
            )
            await asyncio.sleep(MAX_RECONNECT_WAIT)

            return self._client.is_connected
        except Exception as e:
            logger.error(f"[_wait_for_auto_reconnect] Error: {e}", exc_info=True)
            return False

    def _is_loop_running(self) -> bool:
        """Check if paho-mqtt loop thread is running."""
        try:
            client = self._client.client
            has_thread = hasattr(client, "_thread") and client._thread is not None
            return has_thread and client._thread.is_alive()
        except Exception as e:
            logger.error(f"[_is_loop_running] Error: {e}", exc_info=True)
            return False

    async def _perform_manual_reconnect(self) -> None:
        """Perform manual reconnection."""
        try:
            logger.info("[_perform_manual_reconnect] Starting manual reconnect")

            # Stop existing loop if running
            if self._is_loop_running():
                self._stop_client_loop()

            # Reconnect
            if await self._client.connect():
                logger.info("[_perform_manual_reconnect] Reconnected successfully")
            else:
                logger.warning(
                    "[_perform_manual_reconnect] Reconnect failed, will retry in next cycle"
                )
        except Exception as e:
            logger.error(f"[_perform_manual_reconnect] Error: {e}", exc_info=True)

    def _stop_client_loop(self) -> None:
        """Stop paho-mqtt client loop."""
        try:
            self._client.client.loop_stop()
            logger.info("[_stop_client_loop] Stopped existing loop")
        except Exception as e:
            logger.warning(f"[_stop_client_loop] Error stopping loop: {e}")

    async def graceful_shutdown(self) -> None:
        """
        Gracefully shutdown MQTT client with persistent session preservation.

        This method:
        1. Stops accepting new work
        2. Disconnects with clean_session=False to preserve session
        3. Waits for in-flight messages to complete
        """
        try:
            logger.info("[graceful_shutdown] Start - Initiating graceful MQTT shutdown")

            # Cancel monitoring task if running
            if self._monitoring_task is not None and not self._monitoring_task.done():
                logger.info("[graceful_shutdown] Cancelling monitoring task")
                self._monitoring_task.cancel()
                try:
                    await self._monitoring_task
                except asyncio.CancelledError:
                    logger.info("[graceful_shutdown] Monitoring task cancelled")

            # Disconnect client with persistent session (clean_session=False)
            if self._client is not None:
                logger.info(
                    "[graceful_shutdown] Disconnecting MQTT client with persistent session"
                )
                try:
                    # Disconnect without cleaning session to preserve queued messages
                    self._client.disconnect(clean_session=False)

                    # Wait a short time for in-flight QoS 2 messages to complete
                    await asyncio.sleep(1)
                    logger.info(
                        "[graceful_shutdown] Success - MQTT client disconnected gracefully"
                    )
                except Exception as e:
                    logger.error(
                        f"[graceful_shutdown] Error during disconnect: {e}",
                        exc_info=True,
                    )

        except Exception as e:
            logger.error(f"[graceful_shutdown] Error: {e}", exc_info=True)

    # endregion


# Singleton instance
mqtt_service = MQTTService()
