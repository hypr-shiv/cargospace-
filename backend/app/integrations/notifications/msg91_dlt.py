import logging

import httpx

logger = logging.getLogger("cargoshare.notifications.msg91")


class Msg91DltSmsSender:
    """Phase 2 MSG91 TRAI DLT transactional SMS fallback for POD OTP and alerts."""

    def __init__(
        self,
        auth_key: str,
        template_id: str,
        sender_id: str = "CRGSHR",
        timeout_seconds: float = 5.0,
    ) -> None:
        self.auth_key = auth_key
        self.template_id = template_id
        self.sender_id = sender_id
        self.timeout_seconds = timeout_seconds

    async def _send_flow(self, mobile: str, payload: dict[str, str]) -> None:
        if not self.auth_key:
            logger.warning("MSG91_AUTH_KEY unset; skipping live SMS dispatch")
            return
        async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
            resp = await client.post(
                "https://control.msg91.com/api/v5/flow/",
                headers={"authkey": self.auth_key, "Content-Type": "application/json"},
                json={
                    "template_id": self.template_id,
                    "sender": self.sender_id,
                    "short_url": "0",
                    "mobiles": mobile.lstrip("+"),
                    **payload,
                },
            )
            resp.raise_for_status()

    async def send_booking_alert(
        self,
        *,
        recipient_contact: str,
        booking_code: str,
        title: str,
        message: str,
    ) -> None:
        try:
            await self._send_flow(
                recipient_contact,
                {"booking_code": booking_code, "message": message[:160]},
            )
        except httpx.HTTPError as exc:
            logger.warning("MSG91 booking alert failed (%s)", exc)

    async def send_pod_otp(
        self,
        *,
        recipient_contact: str,
        booking_code: str,
        otp_code: str,
    ) -> None:
        try:
            await self._send_flow(
                recipient_contact,
                {"booking_code": booking_code, "otp": otp_code},
            )
        except httpx.HTTPError as exc:
            logger.warning("MSG91 POD OTP SMS failed (%s)", exc)
