from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import AsyncSessionLocal
from app.integrations.base import PayoutGateway
from app.integrations.factory import get_payout_gateway
from app.modules.bookings.models import Booking
from app.modules.payments.models import (
    LedgerEntryType,
    PaymentLedger,
    SettlementRecord,
    SettlementStatus,
)


async def release_due_settlements(
    db: AsyncSession,
    payout_gateway: PayoutGateway,
    now: datetime | None = None,
) -> list[SettlementRecord]:
    """Releases T+1 scheduled escrow payouts whose settlement window has arrived."""
    cutoff = now or datetime.now(UTC)
    due = list(
        (
            await db.scalars(
                select(SettlementRecord)
                .where(
                    SettlementRecord.status == SettlementStatus.SCHEDULED.value,
                    SettlementRecord.scheduled_for <= cutoff,
                )
                .limit(100)
            )
        ).all()
    )
    released: list[SettlementRecord] = []
    for record in due:
        booking = await db.get(Booking, record.booking_id)
        booking_code = booking.booking_code if booking else str(record.booking_id)
        transfer = await payout_gateway.release_payout(
            settlement_id=str(record.id),
            provider_id=str(record.provider_id),
            amount_paise=record.net_payout_paise,
            booking_code=booking_code,
        )
        record.status = SettlementStatus.RELEASED.value
        record.released_at = cutoff
        record.payout_reference = transfer.transfer_reference
        db.add(
            PaymentLedger(
                booking_id=record.booking_id,
                entry_type=LedgerEntryType.SETTLEMENT_RELEASE.value,
                amount_paise=record.net_payout_paise,
                reference_id=transfer.transfer_reference,
                notes=f"Automated T+1 payout via {transfer.provider_name}",
            )
        )
        released.append(record)

    if released:
        await db.commit()
        for r in released:
            await db.refresh(r)
    return released


async def release_due_settlements_job(ctx) -> int:
    async with AsyncSessionLocal() as db:
        released = await release_due_settlements(db, get_payout_gateway())
        return len(released)
