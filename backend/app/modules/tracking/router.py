import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user, require_roles
from app.integrations.base import NotificationSender, ObjectStorage
from app.integrations.factory import get_notification_sender, get_object_storage
from app.modules.identity.models import User
from app.modules.tracking.schemas import (
    DeliveryProofRead,
    DriverJourneyManifest,
    DriverJourneySummary,
    DriverMediaPresignRequest,
    DriverMediaPresignResponse,
    MilestoneCreateRequest,
    PickupVerificationRead,
    PickupVerifyRequest,
    PodOtpSentResponse,
    PodSendOtpRequest,
    PodVerifyRequest,
    ShipmentMilestoneRead,
    ShipmentTrackingRead,
)
from app.modules.tracking.service import (
    get_driver_journey_manifest,
    get_shipment_tracking,
    list_driver_journeys,
    presign_driver_media,
    record_shipment_milestone,
    send_pod_otp,
    verify_booking_pickup,
    verify_pod_otp,
)

driver_router = APIRouter(prefix="/driver", tags=["Driver Execution"])
shipments_router = APIRouter(prefix="/shipments", tags=["Tracking & POD"])


@driver_router.get("/journeys", response_model=list[DriverJourneySummary])
async def get_my_assigned_journeys(
    driver: Annotated[User, Depends(require_roles("DRIVER"))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[DriverJourneySummary]:
    return await list_driver_journeys(db, driver.id)


@driver_router.get("/journeys/{journey_id}/manifest", response_model=DriverJourneyManifest)
async def get_journey_manifest(
    journey_id: uuid.UUID,
    driver: Annotated[User, Depends(require_roles("DRIVER"))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> DriverJourneyManifest:
    return await get_driver_journey_manifest(db, driver.id, journey_id)


@driver_router.post("/media/presign", response_model=DriverMediaPresignResponse)
async def create_driver_media_presign(
    payload: DriverMediaPresignRequest,
    driver: Annotated[User, Depends(require_roles("DRIVER"))],
    db: Annotated[AsyncSession, Depends(get_db)],
    storage: Annotated[ObjectStorage, Depends(get_object_storage)],
) -> DriverMediaPresignResponse:
    upload = await presign_driver_media(db, driver, payload, storage)
    return DriverMediaPresignResponse(
        upload_url=upload.upload_url,
        object_key=upload.object_key,
        expires_in_seconds=upload.expires_in_seconds,
    )


@driver_router.post(
    "/bookings/{booking_id}/pickup-verify",
    response_model=PickupVerificationRead,
    status_code=status.HTTP_201_CREATED,
)
async def submit_pickup_verification(
    booking_id: uuid.UUID,
    payload: PickupVerifyRequest,
    driver: Annotated[User, Depends(require_roles("DRIVER"))],
    db: Annotated[AsyncSession, Depends(get_db)],
    notifications: Annotated[NotificationSender, Depends(get_notification_sender)],
    storage: Annotated[ObjectStorage, Depends(get_object_storage)],
) -> PickupVerificationRead:
    return await verify_booking_pickup(db, driver, booking_id, payload, notifications, storage)


@shipments_router.post(
    "/{booking_id}/milestones",
    response_model=ShipmentMilestoneRead,
    status_code=status.HTTP_201_CREATED,
)
async def post_shipment_milestone(
    booking_id: uuid.UUID,
    payload: MilestoneCreateRequest,
    actor: Annotated[User, Depends(require_roles("DRIVER", "PROVIDER"))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ShipmentMilestoneRead:
    return await record_shipment_milestone(db, actor, booking_id, payload)


@shipments_router.post("/{booking_id}/pod/send-otp", response_model=PodOtpSentResponse)
async def trigger_pod_otp(
    booking_id: uuid.UUID,
    payload: PodSendOtpRequest,
    actor: Annotated[User, Depends(require_roles("DRIVER", "PROVIDER"))],
    db: Annotated[AsyncSession, Depends(get_db)],
    notifications: Annotated[NotificationSender, Depends(get_notification_sender)],
) -> PodOtpSentResponse:
    return await send_pod_otp(db, actor, booking_id, payload, notifications)


@shipments_router.post("/{booking_id}/pod/verify", response_model=DeliveryProofRead)
async def submit_pod_verification(
    booking_id: uuid.UUID,
    payload: PodVerifyRequest,
    actor: Annotated[User, Depends(require_roles("DRIVER", "PROVIDER"))],
    db: Annotated[AsyncSession, Depends(get_db)],
    notifications: Annotated[NotificationSender, Depends(get_notification_sender)],
    storage: Annotated[ObjectStorage, Depends(get_object_storage)],
) -> DeliveryProofRead:
    return await verify_pod_otp(db, actor, booking_id, payload, notifications, storage)


@shipments_router.get("/{booking_id}/tracking", response_model=ShipmentTrackingRead)
async def read_shipment_tracking(
    booking_id: uuid.UUID,
    actor: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    storage: Annotated[ObjectStorage, Depends(get_object_storage)],
) -> ShipmentTrackingRead:
    return await get_shipment_tracking(db, actor, booking_id, storage)
