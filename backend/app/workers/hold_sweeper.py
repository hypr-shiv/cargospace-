from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import AsyncSessionLocal
from app.modules.bookings.models import BookingStatus
from app.modules.bookings.service import lock_listing_context, release_hold_allocation
from app.modules.capacity.models import (
    AllocationStatus,
    AllocationType,
    CapacityAllocation,
)


async def sweep_expired_holds(db: AsyncSession, now: datetime | None = None) -> int:
    """Finds and expires timed-out HOLD allocations, returning count swept."""
    cutoff = now or datetime.now(UTC)
    stale_allocs = (
        await db.scalars(
            select(CapacityAllocation)
            .where(
                CapacityAllocation.allocation_type == AllocationType.HOLD.value,
                CapacityAllocation.status == AllocationStatus.ACTIVE.value,
                CapacityAllocation.expires_at.is_not(None),
                CapacityAllocation.expires_at <= cutoff,
            )
            .limit(100)
        )
    ).all()

    swept = 0
    for alloc in stale_allocs:
        async with lock_listing_context(db, alloc.listing_id):
            await db.refresh(alloc)
            if alloc.status != AllocationStatus.ACTIVE.value:
                continue
            await release_hold_allocation(
                db=db,
                alloc=alloc,
                new_alloc_status=AllocationStatus.EXPIRED,
                new_booking_status=BookingStatus.EXPIRED,
                actor_user_id=None,
                notes="Hold expired automatically by ARQ sweeper",
            )
            swept += 1

    if swept > 0:
        await db.commit()
    return swept


async def expire_stale_holds(ctx) -> int:
    async with AsyncSessionLocal() as db:
        return await sweep_expired_holds(db)
