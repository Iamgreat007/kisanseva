import logging
from abc import ABC, abstractmethod
from typing import Dict, Any
from django.utils import timezone
from procurement.models import Notification

logger = logging.getLogger(__name__)


class BaseNotificationProvider(ABC):
    @abstractmethod
    def send(self, recipient_mobile: str, event_type: str, payload: Dict[str, Any]) -> bool:
        pass


class MockSMSProvider(BaseNotificationProvider):
    def send(self, recipient_mobile: str, event_type: str, payload: Dict[str, Any]) -> bool:
        logger.info(f"[MockSMS] -> {recipient_mobile} | Event: {event_type} | Content: {payload}")
        return True


class MockWhatsAppProvider(BaseNotificationProvider):
    def send(self, recipient_mobile: str, event_type: str, payload: Dict[str, Any]) -> bool:
        logger.info(f"[MockWhatsApp] -> {recipient_mobile} | Event: {event_type} | Content: {payload}")
        return True


class MockPushProvider(BaseNotificationProvider):
    def send(self, recipient_mobile: str, event_type: str, payload: Dict[str, Any]) -> bool:
        logger.info(f"[MockPush] -> {recipient_mobile} | Event: {event_type} | Content: {payload}")
        return True


class NotificationService:
    """
    Abstracted notification dispatch service with internal queue and provider adapters.
    """
    PROVIDERS = {
        'SMS': MockSMSProvider(),
        'WHATSAPP': MockWhatsAppProvider(),
        'PUSH': MockPushProvider(),
    }

    @classmethod
    def dispatch(
        cls,
        recipient_mobile: str,
        channel: str,
        event_type: str,
        payload: Dict[str, Any]
    ) -> Notification:
        """
        Creates an internal queued notification record, sends through the appropriate adapter,
        and records delivery status.
        """
        notif = Notification.objects.create(
            recipient_mobile=recipient_mobile,
            channel=channel,
            event_type=event_type,
            payload=payload,
            status='QUEUED'
        )

        provider = cls.PROVIDERS.get(channel, cls.PROVIDERS['SMS'])
        try:
            success = provider.send(recipient_mobile, event_type, payload)
            if success:
                notif.status = 'DELIVERED'
            else:
                notif.status = 'FAILED'
        except Exception as e:
            logger.exception(f"Failed to dispatch notification {notif.id}: {e}")
            notif.status = 'FAILED'

        notif.save(update_fields=['status'])
        return notif

    @classmethod
    def notify_booking_confirmed(cls, booking):
        payload = {
            'booking_ref': booking.reference_id,
            'farmer_name': booking.farmer.full_name,
            'crop_name': booking.crop.name,
            'declared_weight': float(booking.declared_weight),
            'center_name': booking.slot.center.name,
            'slot_date': str(booking.slot.date),
            'slot_time': f"{booking.slot.start_time.strftime('%H:%M')} - {booking.slot.end_time.strftime('%H:%M')}",
            'center_address': booking.slot.center.address,
        }
        cls.dispatch(booking.farmer.mobile_no, 'WHATSAPP', 'BOOKING_CONFIRMED', payload)
        cls.dispatch(booking.farmer.mobile_no, 'SMS', 'BOOKING_CONFIRMED', payload)

    @classmethod
    def notify_center_delayed(cls, booking, delay_minutes: int, reason: str):
        payload = {
            'booking_ref': booking.reference_id,
            'farmer_name': booking.farmer.full_name,
            'center_name': booking.slot.center.name,
            'delay_minutes': delay_minutes,
            'reason': reason,
            'revised_time': f"+{delay_minutes} mins from scheduled start",
        }
        cls.dispatch(booking.farmer.mobile_no, 'SMS', 'CENTER_DELAYED', payload)
        cls.dispatch(booking.farmer.mobile_no, 'WHATSAPP', 'CENTER_DELAYED', payload)

    @classmethod
    def notify_slot_rescheduled(cls, booking, old_slot_info: str, new_slot):
        payload = {
            'booking_ref': booking.reference_id,
            'farmer_name': booking.farmer.full_name,
            'center_name': new_slot.center.name,
            'new_date': str(new_slot.date),
            'new_time': f"{new_slot.start_time.strftime('%H:%M')} - {new_slot.end_time.strftime('%H:%M')}",
            'previous_slot': old_slot_info,
        }
        cls.dispatch(booking.farmer.mobile_no, 'SMS', 'SLOT_RESCHEDULED', payload)
        cls.dispatch(booking.farmer.mobile_no, 'WHATSAPP', 'SLOT_RESCHEDULED', payload)

    @classmethod
    def notify_payment_updated(cls, payment):
        booking = payment.procurement.booking
        payload = {
            'farmer_name': booking.farmer.full_name,
            'dbt_reference': payment.dbt_reference,
            'amount': float(payment.amount),
            'status': payment.status,
            'crop_name': booking.crop.name,
        }
        cls.dispatch(booking.farmer.mobile_no, 'SMS', 'PAYMENT_UPDATED', payload)
