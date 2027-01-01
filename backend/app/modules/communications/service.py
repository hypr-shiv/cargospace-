import asyncio
import json
import uuid
from collections import defaultdict
from collections.abc import AsyncIterator

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.integrations.base import NotificationSender
from app.modules.bookings.service import get_participant_booking
from app.modules.communications.models import Message
from app.modules.communications.schemas import MessageCreateRequest, MessageRead
from app.modules.identity.models import User


class BookingChatBroker:
    """In-process pub/sub broker pushing booking chat events to SSE subscribers."""

    def __init__(self) -> None:
        self._subscribers: dict[uuid.UUID, set[asyncio.Queue[str]]] = defaultdict(set)

    def subscribe(self, booking_id: uuid.UUID) -> asyncio.Queue[str]:
        queue: asyncio.Queue[str] = asyncio.Queue(maxsize=100)
        self._subscribers[booking_id].add(queue)
        return queue

    def unsubscribe(self, booking_id: uuid.UUID, queue: asyncio.Queue[str]) -> None:
        subs = self._subscribers.get(booking_id)
        if not subs:
            return
        subs.discard(queue)
        if not subs:
            self._subscribers.pop(booking_id, None)

    def publish(self, booking_id: uuid.UUID, message: MessageRead) -> None:
        payload = json.dumps(message.model_dump(mode="json"))
        for queue in list(self._subscribers.get(booking_id, ())):
            if queue.full():
                try:
                    queue.get_nowait()
                except asyncio.QueueEmpty:
                    pass
            queue.put_nowait(payload)


chat_broker = BookingChatBroker()


async def list_booking_messages(
    db: AsyncSession,
    actor: User,
    booking_id: uuid.UUID,
) -> list[MessageRead]:
    await get_participant_booking(
        db, actor.id, actor.role, booking_id, allow_driver=True
    )
    rows = (
        await db.scalars(
            select(Message)
            .where(Message.booking_id == booking_id)
            .order_by(Message.created_at.asc())
        )
    ).all()
    return [MessageRead.model_validate(r) for r in rows]


async def post_booking_message(
    db: AsyncSession,
    actor: User,
    booking_id: uuid.UUID,
    payload: MessageCreateRequest,
    notifications: NotificationSender,
) -> MessageRead:
    booking = await get_participant_booking(
        db, actor.id, actor.role, booking_id, allow_driver=True
    )
    msg = Message(
        booking_id=booking.id,
        sender_user_id=actor.id,
        sender_role=actor.role,
        body=payload.body.strip(),
        attachment_key=payload.attachment_key,
    )
    db.add(msg)
    await db.commit()
    await db.refresh(msg)

    msg_read = MessageRead.model_validate(msg)
    chat_broker.publish(booking.id, msg_read)

    await notifications.send_booking_alert(
        recipient_contact=f"booking:{booking.booking_code}",
        booking_code=booking.booking_code,
        title=f"New message from {actor.role}",
        message=msg.body[:120],
    )
    return msg_read


async def stream_booking_messages(
    booking_id: uuid.UUID,
    max_events: int | None = None,
) -> AsyncIterator[str]:
    queue = chat_broker.subscribe(booking_id)
    sent = 0
    try:
        yield f"event: connected\ndata: {json.dumps({'booking_id': str(booking_id)})}\n\n"
        while max_events is None or sent < max_events:
            try:
                data = await asyncio.wait_for(queue.get(), timeout=15.0)
                sent += 1
                yield f"event: message\ndata: {data}\n\n"
            except TimeoutError:
                yield ": keepalive\n\n"
                if max_events is not None:
                    break
    finally:
        chat_broker.unsubscribe(booking_id, queue)
