from app.integrations.base import GeneratedLrDocument


def _escape_pdf_text(text: str) -> str:
    safe = text.encode("latin-1", "replace").decode("latin-1")
    return safe.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _build_pdf_bytes(lines: list[str]) -> bytes:
    """Builds a minimal valid single-page PDF 1.4 document with Helvetica text."""
    stream_ops = ["BT", "/F1 14 Tf", "48 770 Td", "18 TL"]
    for idx, line in enumerate(lines):
        escaped = _escape_pdf_text(line)
        if idx == 0:
            stream_ops.append(f"({escaped}) Tj")
        elif idx == 1:
            stream_ops.append("/F1 10 Tf")
            stream_ops.append(f"T* ({escaped}) Tj")
        else:
            stream_ops.append(f"T* ({escaped}) Tj")
    stream_ops.append("ET")
    stream_data = "\n".join(stream_ops).encode("latin-1")

    objects = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        (
            b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
            b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>\nendobj\n"
        ),
        (
            b"4 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n"
        ),
        (
            f"5 0 obj\n<< /Length {len(stream_data)} >>\nstream\n".encode("ascii")
            + stream_data
            + b"\nendstream\nendobj\n"
        ),
    ]

    header = b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n"
    body = bytearray(header)
    offsets = [0]
    for obj in objects:
        offsets.append(len(body))
        body.extend(obj)

    xref_pos = len(body)
    body.extend(f"xref\n0 {len(offsets)}\n".encode("ascii"))
    body.extend(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        body.extend(f"{off:010d} 00000 n \n".encode("ascii"))

    body.extend(
        (
            f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\n"
            f"startxref\n{xref_pos}\n%%EOF\n"
        ).encode("ascii")
    )
    return bytes(body)


class InternalLrPdfGenerator:
    """Generates Digital Lorry Receipt (LR) PDFs and QR payload tokens."""

    def generate_lr_pdf(
        self,
        *,
        booking_id: str,
        booking_code: str,
        origin_name: str,
        destination_name: str,
        provider_name: str,
        vehicle_registration: str,
        cargo_category: str,
        actual_weight_grams: int,
        chargeable_weight_grams: int,
        total_amount_paise: int,
    ) -> GeneratedLrDocument:
        qr_payload = f"CARGOSHARE:LR:{booking_code}:{booking_id}"
        object_key = f"bookings/{booking_id}/lr-{booking_code}.pdf"
        lines = [
            "CARGOSHARE - DIGITAL LORRY RECEIPT (LR)",
            f"LR / Booking Code: {booking_code}",
            f"Booking UUID: {booking_id}",
            f"QR Verification Token: {qr_payload}",
            "------------------------------------------------------------",
            f"Carrier / Provider: {provider_name}",
            f"Vehicle Registration: {vehicle_registration}",
            f"Corridor: {origin_name} -> {destination_name}",
            f"Cargo Category: {cargo_category}",
            f"Actual Scale Weight: {actual_weight_grams / 1000:.2f} kg",
            f"Chargeable Weight: {chargeable_weight_grams / 1000:.2f} kg",
            f"Freight Escrow Amount: INR {total_amount_paise / 100:.2f}",
            "------------------------------------------------------------",
            "Driver Pickup: Scan QR token and record actual scale weight.",
            "Delivery: Verify recipient POD OTP and capture delivery photo.",
        ]
        return GeneratedLrDocument(
            object_key=object_key,
            qr_payload=qr_payload,
            pdf_bytes=_build_pdf_bytes(lines),
        )
