import uuid
from decimal import Decimal
from datetime import date, time, timedelta
from django.test import TestCase
from django.utils import timezone
from procurement.models import (
    JanaadhaarFamilyGroup, Farmer, Crop, Center, Officer, Slot, Booking
)
from procurement.services.eligibility_service import EligibilityService
from procurement.services.concurrency_service import BookingConcurrencyService
from procurement.services.token_service import QRTokenService


class KisanSevaCoreTests(TestCase):
    def setUp(self):
        # Create Family Group
        self.family = JanaadhaarFamilyGroup.objects.create(janaadhaar_no="1000000000")

        # Create Farmer 1 (35 Bigha)
        self.f1 = Farmer.objects.create(
            farmer_id="99990000001",
            family_group=self.family,
            full_name="Raj Reddy",
            gender="Male",
            mobile_no="+919800000001",
            assigned_gss_area="Kalwara",
            branch_area="Bagru",
            land_bigha=Decimal('35.00')
        )

        # Create Farmer 2 (41 Bigha, same family)
        self.f2 = Farmer.objects.create(
            farmer_id="99990000002",
            family_group=self.family,
            full_name="Seema Kumar",
            gender="Female",
            mobile_no="+919800000002",
            assigned_gss_area="Kalwara",
            branch_area="Bagru",
            land_bigha=Decimal('41.00')
        )

        # Crop: Wheat (yield 3.5 Q/bigha, family max 150 Q)
        self.wheat = Crop.objects.create(
            crop_code="WHEAT",
            name="Wheat",
            name_hi="गेहूं",
            department_agency="DFCS",
            season="Rabi",
            yield_multiplier_per_bigha=Decimal('3.50'),
            family_max_cap=Decimal('150.00'),
            msp_rate=Decimal('2275.00')
        )

        # Center
        self.center = Center.objects.create(
            center_code="PACS-BAG-001",
            name="Bagru PACS",
            branch_name="Bagru",
            latitude=26.8145,
            longitude=75.5458
        )

        # Slot: max 2 farmers, max 60 quintals
        self.slot = Slot.objects.create(
            center=self.center,
            crop=self.wheat,
            date=date.today() + timedelta(days=1),
            start_time=time(10, 0),
            end_time=time(13, 0),
            max_farmers=2,
            max_weight=Decimal('60.00'),
            booked_farmers=0,
            booked_weight=Decimal('0.00'),
            status='OPEN'
        )

    def test_eligibility_and_family_anti_gaming(self):
        """
        Tests §5.1 & §5.3: Farmer 1 has 35 bigha * 3.5 = 122.5 Q individual.
        Family total has 76 bigha * 3.5 = 266 Q, capped at 150 Q.
        When Farmer 1 books 60 Q, family remaining drops to 90 Q,
        which binds Farmer 2 even though Farmer 2's individual limit is 143.5 Q!
        """
        e1 = EligibilityService.get_farmer_entitlement(self.f1, self.wheat)
        self.assertTrue(e1['is_eligible'])
        # Individual: 122.5, Family cap: 150 -> binding is 122.5
        self.assertEqual(e1['binding_quantity'], 122.5)
        self.assertFalse(e1['family_limit_applies'])

        # Farmer 1 books 60 Q
        booking = BookingConcurrencyService.hold_slot(
            farmer_id=self.f1.farmer_id,
            slot_id=self.slot.id,
            declared_weight=Decimal('60.00')
        )
        self.assertEqual(booking.status, 'HELD')

        # Now check Farmer 2's entitlement
        # Farmer 2 individual: 41 * 3.5 = 143.5 Q
        # Family remaining: 150 - 60 = 90 Q
        # Binding must be min(143.5, 90) = 90 Q!
        e2 = EligibilityService.get_farmer_entitlement(self.f2, self.wheat)
        self.assertEqual(e2['binding_quantity'], 90.0)
        self.assertTrue(e2['family_limit_applies'])
        self.assertEqual(e2['family_remaining'], 90.0)

    def test_dual_capacity_enforcement(self):
        """
        Tests §3 & §6.1: Dual slot capacity (max farmers & max weight).
        Slot capacity: 2 farmers, 60 Q.
        """
        # Hold 1: 40 Q -> OK
        b1 = BookingConcurrencyService.hold_slot(
            farmer_id=self.f1.farmer_id,
            slot_id=self.slot.id,
            declared_weight=Decimal('40.00')
        )
        self.slot.refresh_from_db()
        self.assertEqual(self.slot.booked_farmers, 1)
        self.assertEqual(self.slot.booked_weight, Decimal('40.00'))

        # Hold 2: 25 Q -> should fail because 40 + 25 = 65 > 60 Q
        with self.assertRaises(ValueError) as ctx:
            BookingConcurrencyService.hold_slot(
                farmer_id=self.f2.farmer_id,
                slot_id=self.slot.id,
                declared_weight=Decimal('25.00')
            )
        self.assertIn("Slot weight limit exceeded", str(ctx.exception))

        # Hold 3: 20 Q -> OK (hits exactly 60 Q, 2 farmers) -> slot auto-closes to FULL
        b2 = BookingConcurrencyService.hold_slot(
            farmer_id=self.f2.farmer_id,
            slot_id=self.slot.id,
            declared_weight=Decimal('20.00')
        )
        self.slot.refresh_from_db()
        self.assertEqual(self.slot.booked_farmers, 2)
        self.assertEqual(self.slot.booked_weight, Decimal('60.00'))
        self.assertEqual(self.slot.status, 'FULL')

    def test_idempotent_confirmation(self):
        """
        Tests §12: Confirmation requires idempotency key and handles duplicate requests safely.
        """
        b = BookingConcurrencyService.hold_slot(
            farmer_id=self.f1.farmer_id,
            slot_id=self.slot.id,
            declared_weight=Decimal('30.00')
        )
        idem_key = str(uuid.uuid4())

        # First confirm
        confirmed_1 = BookingConcurrencyService.confirm_booking(
            booking_ref=b.reference_id,
            idempotency_key=idem_key,
            farmer_id=self.f1.farmer_id
        )
        self.assertEqual(confirmed_1.status, 'CONFIRMED')
        self.assertTrue(confirmed_1.qr_token.startswith("KS-"))

        # Second confirm with same idempotency key (e.g. mobile network retry)
        confirmed_2 = BookingConcurrencyService.confirm_booking(
            booking_ref=b.reference_id,
            idempotency_key=idem_key,
            farmer_id=self.f1.farmer_id
        )
        self.assertEqual(confirmed_2.id, confirmed_1.id)
        self.assertEqual(confirmed_2.status, 'CONFIRMED')

    def test_token_validation_and_grace_expiry(self):
        """
        Tests §6.3: QR token validation and expiry with 60 min grace period.
        """
        b = BookingConcurrencyService.hold_slot(
            farmer_id=self.f1.farmer_id,
            slot_id=self.slot.id,
            declared_weight=Decimal('20.00')
        )
        confirmed = BookingConcurrencyService.confirm_booking(
            booking_ref=b.reference_id,
            idempotency_key=str(uuid.uuid4()),
            farmer_id=self.f1.farmer_id
        )

        # Verify token format
        is_valid, reason, obj = QRTokenService.validate_token(confirmed.qr_token, Booking)
        # Note: Slot is scheduled for tomorrow, so validate_token flags SLOT_NOT_STARTED
        self.assertIn(reason, ['VALID', 'SLOT_NOT_STARTED'])
        self.assertEqual(obj.id, confirmed.id)

        # Simulate token expiry past grace period
        confirmed.token_expires_at = timezone.now() - timedelta(minutes=10)
        confirmed.save(update_fields=['token_expires_at'])

        is_valid, reason, obj = QRTokenService.validate_token(confirmed.qr_token, Booking)
        self.assertFalse(is_valid)
        self.assertEqual(reason, "TOKEN_EXPIRED")
        self.assertEqual(obj.status, "EXPIRED")
