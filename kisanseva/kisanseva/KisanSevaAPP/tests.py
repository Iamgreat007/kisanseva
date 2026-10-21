from django.test import TestCase, Client
from django.urls import reverse
from django.utils import timezone
from datetime import time, timedelta
from KisanSevaAPP.models import (
    deterministic_encrypt,
    deterministic_decrypt,
    GSSCenter,
    Farmer,
    DistributorAgent,
    Slot,
    Booking,
    BlacklistedDevice,
)


class EncryptionTests(TestCase):
    def test_deterministic_encrypt_decrypt(self):
        secret_text = "Farmer123456"
        encrypted = deterministic_encrypt(secret_text)
        self.assertNotEqual(secret_text, encrypted)
        decrypted = deterministic_decrypt(encrypted)
        self.assertEqual(secret_text, decrypted)

    def test_deterministic_consistency(self):
        text = "ConsistentSecretData"
        enc1 = deterministic_encrypt(text)
        enc2 = deterministic_encrypt(text)
        self.assertEqual(enc1, enc2)


class ModelLogicTests(TestCase):
    def setUp(self):
        self.center = GSSCenter.objects.create(
            name="Test GSS Center",
            branch="Test Branch",
            total_stock=500,
            cumulative_stock=500,
            city="Jaipur"
        )
        self.farmer = Farmer.objects.create(
            farmer_id="K99999",
            name="Ramesh Kumar",
            gender="Male",
            land_area=10.0,
            gss_center=self.center
        )

    def test_encrypted_farmer_fields(self):
        saved = Farmer.objects.get(pk=self.farmer.pk)
        self.assertEqual(str(saved.farmer_id), "K99999")
        self.assertEqual(str(saved.name), "Ramesh Kumar")

    def test_allocated_bags_calculation(self):
        # 10 acres * 2 bags/acre = 20 bags
        self.assertEqual(self.farmer.allocated_bags, 20)

    def test_slot_creation_and_fulfillment(self):
        slot = Slot.objects.create(
            gss_center=self.center,
            date=timezone.now().date(),
            start_time=time(9, 0),
            end_time=time(11, 0),
            max_farmers=5,
            booked_farmers=0,
            max_bags=50,
            available_bags=50
        )
        self.assertFalse(slot.is_full)

        booking = Booking.objects.create(
            farmer=self.farmer,
            slot=slot,
            reference_id="REF-1001",
            bags_booked=5,
            status="BOOKED"
        )
        self.assertEqual(booking.bags_booked, 5)
        self.assertEqual(slot.pending_farmers, 1)


class ViewSmokeTests(TestCase):
    def setUp(self):
        self.client = Client()

    def test_home_page(self):
        response = self.client.get(reverse('home'))
        self.assertEqual(response.status_code, 200)

    def test_language_select_page(self):
        response = self.client.get(reverse('language_select'))
        self.assertEqual(response.status_code, 200)

    def test_farmer_login_page(self):
        response = self.client.get(reverse('farmer_login'))
        self.assertEqual(response.status_code, 200)

    def test_agent_login_page(self):
        response = self.client.get(reverse('agent_login'))
        self.assertEqual(response.status_code, 200)

    def test_erp_dashboard_unauthenticated_redirect(self):
        # Unauthenticated users accessing ERP dashboard should be redirected to login
        response = self.client.get(reverse('erp_dashboard'))
        self.assertEqual(response.status_code, 302)
