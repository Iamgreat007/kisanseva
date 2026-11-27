from decimal import Decimal
from django.db.models import Sum
from django.utils import timezone
from procurement.models import Farmer, Crop, Booking, JanaadhaarFamilyGroup, EligibilityManualReview


class EligibilityService:
    """
    Pluggable Girdawari / Land-Record Eligibility & Family Aggregation Service.
    Enforces individual entitlement and family aggregate cap anti-gaming rules.
    """

    @classmethod
    def get_farmer_entitlement(cls, farmer: Farmer, crop: Crop) -> dict:
        """
        Calculates binding eligible quantity for a farmer and crop:
        1. Checks land record validity.
        2. Computes individual remaining entitlement.
        3. Computes family aggregate remaining entitlement across all members under the same Janaadhaar.
        4. Resolves binding limit = min(individual_remaining, family_remaining).
        5. Identifies whether family limit is the binding constraint.
        """
        # Active booking statuses that consume quota
        QUOTA_CONSUMING_STATUSES = [
            'HELD', 'CONFIRMED', 'CHECKED_IN', 'VERIFICATION', 'ACCEPTED', 'PROCURED', 'PAYMENT_PENDING', 'PAID'
        ]

        # 1. Check Girdawari / Land records availability
        if not farmer.has_valid_land_record:
            # Ensure farmer is in manual review queue
            review, _ = EligibilityManualReview.objects.get_or_create(
                farmer=farmer,
                crop=crop,
                defaults={
                    'reason': 'MISSING_GSS_OR_LAND_RECORD',
                    'status': 'PENDING',
                    'admin_notes': 'Missing land record or unassigned GSS area. Routed for manual verification.'
                }
            )
            return {
                'farmer_id': farmer.farmer_id,
                'crop_code': crop.crop_code,
                'is_eligible': False,
                'status': 'PENDING_VERIFICATION',
                'message': 'Eligibility verification pending — please visit the center with your land documents.',
                'individual_limit': Decimal('0.00'),
                'individual_booked': Decimal('0.00'),
                'individual_remaining': Decimal('0.00'),
                'family_limit': Decimal('0.00'),
                'family_booked': Decimal('0.00'),
                'family_remaining': Decimal('0.00'),
                'binding_quantity': Decimal('0.00'),
                'family_limit_applies': False,
            }

        # 2. Compute Individual Entitlement
        # Raw entitlement = land_bigha * crop yield multiplier
        individual_max = Decimal(str(farmer.land_bigha)) * Decimal(str(crop.yield_multiplier_per_bigha))

        # Sum quantities already held/confirmed/procured by this farmer for this crop
        individual_booked_agg = Booking.objects.filter(
            farmer=farmer,
            crop=crop,
            status__in=QUOTA_CONSUMING_STATUSES
        ).aggregate(total=Sum('declared_weight'))['total'] or Decimal('0.00')

        individual_remaining = max(Decimal('0.00'), individual_max - Decimal(str(individual_booked_agg)))

        # 3. Compute Family Aggregate Entitlement (Janaadhaar Group)
        family_group = farmer.family_group
        all_family_members = family_group.farmers.filter(is_active=True)

        # Family raw sum entitlement
        family_raw_max = sum(
            (Decimal(str(m.land_bigha)) * Decimal(str(crop.yield_multiplier_per_bigha)))
            for m in all_family_members
            if m.has_valid_land_record
        )
        # Cap family max by crop family ceiling
        family_cap = min(Decimal(str(crop.family_max_cap)), Decimal(str(family_raw_max)))

        # Sum all bookings across all members of this family for this crop
        family_booked_agg = Booking.objects.filter(
            farmer__in=all_family_members,
            crop=crop,
            status__in=QUOTA_CONSUMING_STATUSES
        ).aggregate(total=Sum('declared_weight'))['total'] or Decimal('0.00')

        family_remaining = max(Decimal('0.00'), family_cap - Decimal(str(family_booked_agg)))

        # 4. Resolve binding quantity
        # A farmer can never book more than their own remaining limit,
        # and also cannot exceed what is left of the family's shared cap.
        binding_quantity = min(individual_remaining, family_remaining)

        # 5. Family limit applies if family limit restricts the quantity below individual remaining
        family_limit_applies = (family_remaining < individual_remaining) and (binding_quantity > Decimal('0.00'))

        is_eligible = binding_quantity > Decimal('0.00')
        message = ""
        if not is_eligible:
            message = "Not Available for this crop: Eligible quota exhausted for this season."
        elif family_limit_applies:
            message = "Family limit applies across Janaadhaar household."

        return {
            'farmer_id': farmer.farmer_id,
            'crop_code': crop.crop_code,
            'crop_name': crop.name,
            'is_eligible': is_eligible,
            'status': 'ELIGIBLE' if is_eligible else 'EXHAUSTED',
            'message': message,
            'land_bigha': float(farmer.land_bigha),
            'yield_multiplier': float(crop.yield_multiplier_per_bigha),
            'individual_limit': round(float(individual_max), 2),
            'individual_booked': round(float(individual_booked_agg), 2),
            'individual_remaining': round(float(individual_remaining), 2),
            'family_limit': round(float(family_cap), 2),
            'family_booked': round(float(family_booked_agg), 2),
            'family_remaining': round(float(family_remaining), 2),
            'binding_quantity': round(float(binding_quantity), 2),
            'family_limit_applies': family_limit_applies,
        }

    @classmethod
    def check_single_active_booking(cls, farmer: Farmer, slot=None) -> tuple[bool, str]:
        """
        Enforces §5.4:
        1. One active booking per individual Farmer ID at a time.
        2. Configurable cap (default 1) on concurrent active bookings across all linked IDs under
           one responsible account for the same slot/center.
        """
        ACTIVE_STATUSES = ['HELD', 'CONFIRMED', 'CHECKED_IN', 'VERIFICATION']

        # Check 1: Individual Farmer ID active booking
        active_individual = Booking.objects.filter(
            farmer=farmer,
            status__in=ACTIVE_STATUSES
        ).first()

        if active_individual:
            return False, f"Farmer {farmer.full_name} already has an active booking ({active_individual.reference_id}) in status '{active_individual.get_status_display()}'."

        # Check 2: Household active bookings for the same slot/center
        if slot:
            linked_farmers = [farmer]
            # Add all farmers represented by this farmer
            for rep in farmer.linked_representatives.filter(status='ACTIVE'):
                linked_farmers.append(rep.linked_farmer)

            household_active_in_slot = Booking.objects.filter(
                farmer__in=linked_farmers,
                slot=slot,
                status__in=ACTIVE_STATUSES
            ).count()

            if household_active_in_slot >= 1:
                return False, f"Household active booking cap reached: Only 1 concurrent active booking permitted per household for slot {slot.id} at {slot.center.name}."

        return True, "OK"
