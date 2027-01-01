import logging
from dataclasses import dataclass

logger = logging.getLogger("cargoshare.notifications")


@dataclass(frozen=True)
class SentNotification:
    channel: str
    recipient_contact: str
    booking_code: str
    title: str
    body: str


class DevConsoleNotificationSender:
    """Development WhatsApp/Email console adapter + test capture buffer."""

    def __init__(self) -> None:
        self.sent_messages: list[SentNotification] = []

    async def send_booking_alert(
        self,
        *,
        recipient_contact: str,
        booking_code: str,
        title: str,
        message: str,
    ) -> None:
        entry = SentNotification(
            channel="WHATSAPP_EMAIL_DEV",
            recipient_contact=recipient_contact,
            booking_code=booking_code,
            title=title,
            body=message,
        )
        self.sent_messages.append(entry)
        logger.info("[%s] %s (%s): %s", entry.channel, recipient_contact, booking_code, message)

    async def send_pod_otp(
        self,
        *,
        recipient_contact: str,
        booking_code: str,
        otp_code: str,
    ) -> None:
        body = f"CargoShare POD OTP for {booking_code}: {otp_code} (valid 15 min)"
        entry = SentNotification(
            channel="POD_OTP_DEV",
            recipient_contact=recipient_contact,
            booking_code=booking_code,
            title="Delivery OTP",
            body=body,
        )
        self.sent_messages.append(entry)
        logger.info("[%s] %s -> %s", entry.channel, recipient_contact, body)
