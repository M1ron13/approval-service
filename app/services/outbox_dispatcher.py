from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.logging import get_logger
from app.models import OutboxEvent
from app.models._types import utcnow

logger = get_logger("outbox")


class OutboxDispatcher:
    """Stub dispatcher demonstrating the integration seam.

    In production this loop would publish each unpublished outbox row to a
    real broker (Kafka/RabbitMQ) and mark it published only after the broker
    acknowledges. Here it logs "would publish" and stamps published_at.
    See DESIGN.md for the mapping to a real broker.
    """

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def dispatch_pending(self, *, batch_size: int = 100) -> int:
        stmt = (
            select(OutboxEvent)
            .where(OutboxEvent.published_at.is_(None))
            .order_by(OutboxEvent.created_at)
            .limit(batch_size)
        )
        events = list((await self.session.execute(stmt)).scalars().all())
        for event in events:
            # payload is already redacted (safe fields only) — see the service.
            logger.info(
                "outbox.would_publish",
                event_type=event.event_type,
                aggregate_id=str(event.aggregate_id),
                workspace_id=event.workspace_id,
            )
            event.published_at = utcnow()
        await self.session.commit()
        return len(events)
