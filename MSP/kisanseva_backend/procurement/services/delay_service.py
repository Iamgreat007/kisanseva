import math
from datetime import datetime, date, timedelta
from decimal import Decimal
from django.db import transaction
from django.utils import timezone
from procurement.models import Slot, Booking, Center, AuditLog
from procurement.services.notification_service import NotificationService


def haversine_distance(lat1, lon1, lat2, lon2):
    """
    Computes distance in kilometers between two GPS coordinates.
    """
    R = 6371.0  # Earth radius in kilometers
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = (math.sin(dlat / 2) ** 2 +
         math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) *
         math.sin(dlon / 2) ** 2)
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return round(R * c, 2)


class DelayReassignmentService:
    """
    Handles slot delays, queue recalculation, priority reassignment by original timestamp,
    and alternate center recommendations.
    """

    @classmethod
    def flag_delay(cls, slot: Slot, delay_minutes: int, reason: str, actor_id: str) -> dict:
        """
        Flags a slot delay, adjusts slot status, and computes reassignment / notification plan.
        """
        with transaction.atomic():
            slot.delay_minutes = delay_minutes
            slot.delay_reason = reason
            slot.status = 'DELAYED'
            slot.save(update_fields=['delay_minutes', 'delay_reason', 'status'])

            AuditLog.objects.create(
                actor_type='AGENT',
                actor_id=actor_id,
                action='FLAG_DELAY',
                entity_type='Slot',
                entity_id=str(slot.id),
                after_state={'delay_minutes': delay_minutes, 'reason': reason},
            )

        # Impacted bookings: confirmed or held bookings in this slot
        impacted_bookings = Booking.objects.filter(
            slot=slot,
            status__in=['CONFIRMED', 'HELD']
        ).order_by('created_at')  # Prioritize by original booking timestamp

        reassignments = []
        alternate_offers = []

        # Find potential later slots on the same operating day at the same center
        same_day_slots = Slot.objects.filter(
            center=slot.center,
            crop=slot.crop,
            date=slot.date,
            start_time__gt=slot.start_time,
            status='OPEN'
        ).order_by('start_time')

        for booking in impacted_bookings:
            reassigned = False
            # Try to reassign to a suitable same-center slot with sufficient capacity
            for target_slot in same_day_slots:
                if (target_slot.booked_farmers + 1 <= target_slot.max_farmers and
                        target_slot.booked_weight + booking.declared_weight <= target_slot.max_weight):
                    # Auto-reassign
                    with transaction.atomic():
                        old_info = f"{slot.center.name} ({slot.start_time.strftime('%H:%M')})"
                        # Adjust old slot capacity
                        slot.booked_farmers = max(0, slot.booked_farmers - 1)
                        slot.booked_weight = max(Decimal('0.00'), slot.booked_weight - booking.declared_weight)
                        slot.save(update_fields=['booked_farmers', 'booked_weight'])

                        # Reserve in new slot
                        target_slot.booked_farmers += 1
                        target_slot.booked_weight += booking.declared_weight
                        if target_slot.is_full:
                            target_slot.status = 'FULL'
                        target_slot.save(update_fields=['booked_farmers', 'booked_weight', 'status'])

                        booking.slot = target_slot
                        booking.status = 'RESCHEDULED'
                        booking.save(update_fields=['slot', 'status'])

                        AuditLog.objects.create(
                            actor_type='SYSTEM',
                            actor_id='delay_engine',
                            action='RESCHEDULE_BOOKING',
                            entity_type='Booking',
                            entity_id=booking.reference_id,
                            before_state={'slot_id': slot.id},
                            after_state={'slot_id': target_slot.id, 'status': 'RESCHEDULED'},
                        )

                    NotificationService.notify_slot_rescheduled(booking, old_info, target_slot)
                    reassignments.append({
                        'booking_ref': booking.reference_id,
                        'farmer_name': booking.farmer.full_name,
                        'new_slot_time': f"{target_slot.start_time.strftime('%H:%M')} - {target_slot.end_time.strftime('%H:%M')}",
                        'center': target_slot.center.name,
                    })
                    reassigned = True
                    break

            if not reassigned:
                # Notify farmer of delay
                NotificationService.notify_center_delayed(booking, delay_minutes, reason)

                # Find nearest alternate center with available capacity for this crop
                alternate_offer = cls._find_nearest_alternate_offer(booking)
                if alternate_offer:
                    alternate_offers.append(alternate_offer)

        return {
            'slot_id': slot.id,
            'center_name': slot.center.name,
            'delay_minutes': delay_minutes,
            'reason': reason,
            'total_impacted': impacted_bookings.count(),
            'auto_reassigned_count': len(reassignments),
            'alternate_offers_count': len(alternate_offers),
            'reassignments': reassignments,
            'alternate_offers': alternate_offers,
        }

    @classmethod
    def _find_nearest_alternate_offer(cls, booking: Booking) -> dict:
        """
        Finds the nearest center that currently has open capacity for this booking's crop.
        """
        current_center = booking.slot.center
        other_centers = Center.objects.filter(
            is_active=True,
            crops=booking.crop
        ).exclude(id=current_center.id)

        ranked = []
        for c in other_centers:
            dist = haversine_distance(
                current_center.latitude, current_center.longitude,
                c.latitude, c.longitude
            )
            ranked.append((dist, c))

        ranked.sort(key=lambda x: x[0])

        for dist, c in ranked[:5]:
            open_slot = Slot.objects.filter(
                center=c,
                crop=booking.crop,
                date__gte=booking.slot.date,
                status='OPEN'
            ).first()

            if open_slot and (open_slot.booked_farmers + 1 <= open_slot.max_farmers) and (open_slot.booked_weight + booking.declared_weight <= open_slot.max_weight):
                return {
                    'booking_ref': booking.reference_id,
                    'farmer_name': booking.farmer.full_name,
                    'current_center': current_center.name,
                    'offered_center': c.name,
                    'distance_km': dist,
                    'offered_slot_id': open_slot.id,
                    'offered_slot_date': str(open_slot.date),
                    'offered_slot_time': f"{open_slot.start_time.strftime('%H:%M')} - {open_slot.end_time.strftime('%H:%M')}",
                }
        return None
