"""
Notification Service
Sends notifications when documents require review or processing completes.
"""

import json
from typing import Optional

import structlog

from app.config import get_settings

logger = structlog.get_logger()
settings = get_settings()


class NotificationService:
    """
    Service for sending notifications about document processing events.
    Publishes to Redis for real-time WebSocket delivery.
    """

    def __init__(self):
        self._redis = None

    async def _get_redis(self):
        if self._redis is None:
            import redis.asyncio as aioredis

            self._redis = aioredis.from_url(
                settings.redis_url, decode_responses=True
            )
        return self._redis

    async def notify_processing_complete(
        self, document_id: str, status: str, confidence: float
    ):
        """Notify that document processing has completed."""
        await self._publish(
            "document:processed",
            {
                "document_id": document_id,
                "status": status,
                "confidence": confidence,
                "type": "processing_complete",
            },
        )

    async def notify_review_required(
        self,
        document_id: str,
        review_task_id: str,
        reason: str,
        priority: str = "medium",
    ):
        """Notify that a document requires human review."""
        await self._publish(
            "review:required",
            {
                "document_id": document_id,
                "review_task_id": review_task_id,
                "reason": reason,
                "priority": priority,
                "type": "review_required",
            },
        )

    async def notify_review_completed(
        self,
        document_id: str,
        review_task_id: str,
        decision: str,
    ):
        """Notify that a review has been completed."""
        await self._publish(
            "review:completed",
            {
                "document_id": document_id,
                "review_task_id": review_task_id,
                "decision": decision,
                "type": "review_completed",
            },
        )

    async def _publish(self, channel: str, data: dict):
        """Publish a message to a Redis channel."""
        try:
            r = await self._get_redis()
            await r.publish(channel, json.dumps(data))
            logger.info("Notification published", channel=channel, data=data)
        except Exception as e:
            logger.error("Failed to publish notification", channel=channel, error=str(e))
