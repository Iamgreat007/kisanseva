import hmac
import hashlib
import base64
import json
from datetime import datetime, timedelta
from django.conf import settings
from django.utils import timezone


class QRTokenService:
    """
    Cryptographically signs and validates QR/Reference tokens.
    Token is valid from slot start time until slot end time + 60 minutes grace.
    """
    SECRET_KEY = getattr(settings, 'SECRET_KEY', 'kisanseva-secure-token-salt-2026')
    GRACE_MINUTES = getattr(settings, 'QR_TOKEN_GRACE_MINUTES', 60)

    @classmethod
    def generate_token(cls, booking) -> tuple[str, datetime]:
        """
        Generates HMAC-signed token payload and calculates expiry time.
        """
        slot = booking.slot
        slot_end_dt = datetime.combine(slot.date, slot.end_time)
        if timezone.is_naive(slot_end_dt):
            slot_end_dt = timezone.make_aware(slot_end_dt, timezone.get_current_timezone())

        token_expires_at = slot_end_dt + timedelta(minutes=cls.GRACE_MINUTES)
        payload = {
            'ref': booking.reference_id,
            'fid': booking.farmer.farmer_id,
            'sid': booking.slot_id,
            'cid': booking.crop_id,
            'exp': int(token_expires_at.timestamp()),
        }
        raw_json = json.dumps(payload, separators=(',', ':'))
        b64_payload = base64.urlsafe_b64encode(raw_json.encode('utf-8')).decode('utf-8')
        sig = hmac.new(cls.SECRET_KEY.encode('utf-8'), b64_payload.encode('utf-8'), hashlib.sha256).hexdigest()[:16]

        token = f"KS-{b64_payload}.{sig}"
        return token, token_expires_at

    @classmethod
    def validate_token(cls, token_or_ref: str, booking_model) -> tuple[bool, str, any]:
        """
        Validates token signature and checks expiry against current time.
        Returns (is_valid, reason, booking_obj).
        """
        now = timezone.now()

        # Check if the input is a raw reference_id e.g. KS-2026-00001
        if token_or_ref.startswith("KS-2026-") or not "." in token_or_ref:
            try:
                booking = booking_model.objects.select_related('slot', 'farmer', 'crop', 'slot__center').get(
                    reference_id=token_or_ref.strip()
                )
            except booking_model.DoesNotExist:
                return False, "BOOKING_NOT_FOUND", None
        else:
            # Parse signed token KS-<b64>.<sig>
            cleaned = token_or_ref.strip()
            if cleaned.startswith("KS-"):
                cleaned = cleaned[3:]
            parts = cleaned.split('.')
            if len(parts) != 2:
                return False, "MALFORMED_TOKEN", None

            b64_payload, signature = parts
            expected_sig = hmac.new(cls.SECRET_KEY.encode('utf-8'), b64_payload.encode('utf-8'), hashlib.sha256).hexdigest()[:16]
            if not hmac.compare_digest(signature, expected_sig):
                return False, "INVALID_SIGNATURE", None

            try:
                payload_json = base64.urlsafe_b64decode(b64_payload.encode('utf-8')).decode('utf-8')
                payload = json.loads(payload_json)
                ref_id = payload.get('ref')
            except Exception:
                return False, "PAYLOAD_DECODE_ERROR", None

            try:
                booking = booking_model.objects.select_related('slot', 'farmer', 'crop', 'slot__center').get(
                    reference_id=ref_id
                )
            except booking_model.DoesNotExist:
                return False, "BOOKING_NOT_FOUND", None

        # Check token expiry: slot end + grace minutes
        if booking.token_expires_at and now > booking.token_expires_at:
            if booking.status in ('CONFIRMED', 'HELD'):
                booking.status = 'EXPIRED'
                booking.save(update_fields=['status'])
            return False, "TOKEN_EXPIRED", booking

        # Check if booking is scheduled for a future calendar date
        slot = booking.slot
        if now.date() < slot.date:
            return False, "SLOT_NOT_STARTED", booking

        return True, "VALID", booking
