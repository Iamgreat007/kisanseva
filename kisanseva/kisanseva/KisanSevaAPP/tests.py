import json
from django.test import TestCase, Client
from django.urls import reverse
from django.utils import timezone
from django.contrib.auth.models import User
from datetime import time, timedelta
from KisanSevaAPP.models import (
    deterministic_encrypt,
    deterministic_decrypt,
    GSSCenter,
    Farmer,
    DistributorAgent,
    Slot,
    Booking,
    UreaBag,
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

    def test_home_page_app_selector(self):
        response = self.client.get(reverse('home'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, '/fertilizer/')
        self.assertContains(response, '/msp/')

    def test_fertilizer_home_page(self):
        response = self.client.get(reverse('fertilizer_home'))
        self.assertEqual(response.status_code, 200)

    def test_msp_frontend_route(self):
        response = self.client.get('/msp/')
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
        response = self.client.get(reverse('erp_dashboard'))
        self.assertEqual(response.status_code, 302)


class UreaBagLifecycleAndScanningTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.admin_user = User.objects.create_superuser('admin', 'admin@example.com', 'adminpass')
        self.center = GSSCenter.objects.create(
            name="Aasalpur GSS",
            branch="Bagru",
            total_stock=10,
            cumulative_stock=10,
            city="Jaipur"
        )
        self.agent = DistributorAgent.objects.create(
            ssoid="AGENT001",
            name="Mohan Lal",
            phone_number="9876543210",
            gss_center=self.center
        )
        self.farmer = Farmer.objects.create(
            farmer_id="FARMER001",
            name="Suresh Patel",
            gender="Male",
            phone_number="9123456780",
            land_area=5.0,
            gss_center=self.center
        )
        self.slot = Slot.objects.create(
            gss_center=self.center,
            date=timezone.now().date(),
            start_time=time(8, 0),
            end_time=time(20, 0),
            max_farmers=10,
            booked_farmers=1,
            max_bags=20,
            available_bags=18
        )
        self.booking = Booking.objects.create(
            farmer=self.farmer,
            slot=self.slot,
            reference_id="B12345678",
            bags_booked=2,
            status="BOOKED",
            agent_verified=False,
            bags_scanned=0
        )

    def test_newureabag_auth_and_full_bag_lifecycle(self):
        # 1. Wrong password rejected
        res_bad = self.client.post(reverse('newureabag'), {'password': 'WrongPassword'})
        self.assertEqual(res_bad.status_code, 200)
        self.assertEqual(UreaBag.objects.count(), 0)

        # 2. Authenticate with "Auth" -> creates Bag 1 in DISPATCHED_TO_CENTRAL_HUB
        res_ok = self.client.post(
            reverse('newureabag'),
            {'password': 'Auth', 'action': 'auth_and_create'},
            HTTP_ACCEPT='application/json'
        )
        self.assertEqual(res_ok.status_code, 200)
        bag1_data = res_ok.json()
        bag1_key = bag1_data['bag_key']
        self.assertEqual(bag1_data['status'], 'DISPATCHED_TO_CENTRAL_HUB')

        # Create Bag 2 as well
        res_bag2 = self.client.post(
            reverse('newureabag'),
            {'action': 'create'},
            HTTP_ACCEPT='application/json'
        )
        bag2_key = res_bag2.json()['bag_key']

        # Check status via status API -> Dispatched to a Central Hub
        status_res = self.client.get(reverse('urea_bag_status_api'), {'key': bag1_key}).json()
        self.assertEqual(status_res['status'], 'DISPATCHED_TO_CENTRAL_HUB')
        self.assertEqual(status_res['status_display'], 'Dispatched to a Central Hub')

        # 3. Agent cannot scan bags before ERP Admin allocates stock to the center
        session = self.client.session
        session['agent_logged_in'] = True
        session['agent_ssoid'] = "AGENT001"
        session.save()

        scan_before_alloc = self.client.post(
            reverse('agent_api_scan_bag'),
            data=json.dumps({'bag_key': bag1_key}),
            content_type='application/json'
        )
        self.assertEqual(scan_before_alloc.status_code, 400)

        # 4. ERP Admin allocates 2 bags to the center -> transitions bags to DISPATCHED_TO_CENTER
        self.client.force_login(self.admin_user)
        self.client.post(reverse('erp_allocate'), {
            'center_ids': [str(self.center.id)],
            'bags': '2'
        })
        self.center.refresh_from_db()
        self.assertEqual(self.center.allocated_bags_target, 2)
        self.assertEqual(self.center.allocated_bags_scanned, 0)

        status_res = self.client.get(reverse('urea_bag_status_api'), {'key': bag1_key}).json()
        self.assertEqual(status_res['status'], 'DISPATCHED_TO_CENTER')
        self.assertEqual(status_res['status_display'], 'Dispatched to a Distribution Centre')

        # 5. Agent scans Bag 1 & Bag 2 -> status becomes OWNED_BY_CENTER & stock increments by 1 each
        session = self.client.session
        session['agent_logged_in'] = True
        session['agent_ssoid'] = "AGENT001"
        session.save()

        initial_stock = self.center.total_stock
        agent_scan_1 = self.client.post(
            reverse('agent_api_scan_bag'),
            data=json.dumps({'bag_key': bag1_key}),
            content_type='application/json'
        ).json()
        self.assertTrue(agent_scan_1['success'])
        self.assertEqual(agent_scan_1['bags_scanned'], 1)
        self.assertEqual(agent_scan_1['bags_allocated'], 2)
        self.assertFalse(agent_scan_1['allocation_done'])
        self.assertEqual(agent_scan_1['total_stock'], initial_stock + 1)

        status_res = self.client.get(reverse('urea_bag_status_api'), {'key': bag1_key}).json()
        self.assertEqual(status_res['status'], 'OWNED_BY_CENTER')
        self.assertEqual(status_res['status_display'], 'Owned by a Distribution Centre')

        agent_scan_2 = self.client.post(
            reverse('agent_api_scan_bag'),
            data=json.dumps({'bag_key': bag2_key}),
            content_type='application/json'
        ).json()
        self.assertTrue(agent_scan_2['success'])
        self.assertEqual(agent_scan_2['bags_scanned'], 2)
        self.assertEqual(agent_scan_2['bags_allocated'], 2)
        self.assertTrue(agent_scan_2['allocation_done'])
        self.assertEqual(agent_scan_2['total_stock'], initial_stock + 2)

        # 6. Farmer tries to open scan view BEFORE agent verifies booking -> redirected
        session = self.client.session
        session['farmer_logged_in'] = True
        session['farmer_id'] = "FARMER001"
        session.save()

        unverified_page = self.client.get(reverse('farmer_scan_bags', kwargs={'ref_id': self.booking.reference_id}))
        self.assertEqual(unverified_page.status_code, 302)

        # 7. Agent enters and verifies Farmer's booking Reference ID at /agent/verify/
        session = self.client.session
        session['agent_logged_in'] = True
        session['agent_ssoid'] = "AGENT001"
        session.save()

        self.client.post(reverse('agent_verify'), {
            'reference_id': self.booking.reference_id,
            'action': 'verify'
        })
        self.booking.refresh_from_db()
        self.assertTrue(self.booking.agent_verified)

        # 8. Farmer opens scan view (now allowed!) and scans Bag 1 (1/2) & Bag 2 (2/2)
        session = self.client.session
        session['farmer_logged_in'] = True
        session['farmer_id'] = "FARMER001"
        session.save()

        verified_page = self.client.get(reverse('farmer_scan_bags', kwargs={'ref_id': self.booking.reference_id}))
        self.assertEqual(verified_page.status_code, 200)

        farmer_scan_1 = self.client.post(
            reverse('farmer_api_scan_bag'),
            data=json.dumps({'reference_id': self.booking.reference_id, 'bag_key': bag1_key}),
            content_type='application/json'
        ).json()
        self.assertTrue(farmer_scan_1['success'])
        self.assertEqual(farmer_scan_1['bags_scanned'], 1)
        self.assertEqual(farmer_scan_1['bags_booked'], 2)
        self.assertFalse(farmer_scan_1['allocation_done'])

        farmer_scan_2 = self.client.post(
            reverse('farmer_api_scan_bag'),
            data=json.dumps({'reference_id': self.booking.reference_id, 'bag_key': bag2_key}),
            content_type='application/json'
        ).json()
        self.assertTrue(farmer_scan_2['success'])
        self.assertEqual(farmer_scan_2['bags_scanned'], 2)
        self.assertEqual(farmer_scan_2['bags_booked'], 2)
        self.assertTrue(farmer_scan_2['allocation_done'])

        # 9. Verify booking status is now DISTRIBUTED and bag status is ACCEPTED_BY_FARMER
        self.booking.refresh_from_db()
        self.assertEqual(self.booking.status, 'DISTRIBUTED')

        final_bag_status = self.client.get(reverse('urea_bag_status_api'), {'key': bag1_key}).json()
        self.assertEqual(final_bag_status['status'], 'ACCEPTED_BY_FARMER')
        self.assertEqual(final_bag_status['status_display'], 'Accepted by a Farmer')
        # Unauthenticated status check should mask farmer PII
        self.client.logout()
        anon_client = Client()
        anon_status = anon_client.get(reverse('urea_bag_status_api'), {'key': bag1_key}).json()
        self.assertNotEqual(anon_status['farmer_id'], 'FARMER001')
        self.assertTrue(anon_status['farmer_id'].endswith('001'))


class SystemWideLanguageAndResponsiveUITests(TestCase):
    def setUp(self):
        self.client = Client()
        self.admin_user = User.objects.create_superuser('admin_lang', 'admin@example.com', 'adminpass')

    def test_language_switch_persists_system_wide(self):
        # Switch to Hindi via set_language endpoint
        res = self.client.post(reverse('set_language'), {'language': 'hi', 'next': '/'})
        self.assertIn(res.status_code, (200, 302))

        # 1. Unified App Selector (/) in Hindi
        home_hi = self.client.get(reverse('home'))
        self.assertEqual(home_hi.status_code, 200)
        self.assertContains(home_hi, 'फसल सेतु एवं वितरण सेवा')
        self.assertContains(home_hi, 'किसान सेवा एमएसपी पोर्टल')

        # 2. Fertilizer Portal Landing (/fertilizer/) in Hindi
        fert_hi = self.client.get(reverse('fertilizer_home'))
        self.assertEqual(fert_hi.status_code, 200)
        self.assertContains(fert_hi, 'पोर्टल चुनें')
        self.assertContains(fert_hi, 'फसल सेतु (किसान)')

        # 3. Farmer Login (/farmer/login/) in Hindi
        farmer_login_hi = self.client.get(reverse('farmer_login'))
        self.assertEqual(farmer_login_hi.status_code, 200)
        self.assertContains(farmer_login_hi, 'किसान')
        self.assertContains(farmer_login_hi, 'लॉगिन')

        # 4. Agent Login (/agent/login/) in Hindi
        agent_login_hi = self.client.get(reverse('agent_login'))
        self.assertEqual(agent_login_hi.status_code, 200)
        self.assertContains(agent_login_hi, 'एजेंट')

        # 5. New Urea Bag Console (/newureabag/) in Hindi
        newbag_hi = self.client.get(reverse('newureabag'))
        self.assertEqual(newbag_hi.status_code, 200)
        self.assertContains(newbag_hi, 'केंद्रीय यूरिया बैग टोकन सेवा')

        # 6. ERP Dashboard (/erp/dashboard/) in Hindi
        self.client.force_login(self.admin_user)
        erp_hi = self.client.get(reverse('erp_dashboard'))
        self.assertEqual(erp_hi.status_code, 200)
        self.assertContains(erp_hi, 'डैशबोर्ड अवलोकन')

        # Switch back to English and verify
        self.client.post(reverse('set_language'), {'language': 'en', 'next': '/'})
        home_en = self.client.get(reverse('home'))
        self.assertContains(home_en, 'FasalSetu &amp; DistributionSeva')

    def test_multi_device_responsive_classes_present(self):
        res = self.client.get(reverse('fertilizer_home'))
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, '/assets/tailwind-local.css')
        self.assertContains(res, 'max-w-md')


class CybersecurityHardeningTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.center = GSSCenter.objects.create(
            name="Sec GSS",
            branch="Sec Branch",
            total_stock=50,
            cumulative_stock=50,
            city="Jaipur"
        )
        self.farmer = Farmer.objects.create(
            farmer_id="SEC_FARMER_1",
            name="Sec Farmer",
            gender="Male",
            phone_number="9998887776",
            land_area=5.0,
            gss_center=self.center
        )
        self.slot = Slot.objects.create(
            gss_center=self.center,
            date=timezone.now().date() + timedelta(days=1),
            start_time=time(10, 0),
            end_time=time(14, 0),
            max_farmers=10,
            booked_farmers=1,
            max_bags=20,
            available_bags=18
        )
        self.booking = Booking.objects.create(
            farmer=self.farmer,
            slot=self.slot,
            reference_id="BSEC99999",
            bags_booked=2,
            status="BOOKED"
        )

    def test_security_headers_attached(self):
        res = self.client.get(reverse('home'))
        self.assertEqual(res['X-Content-Type-Options'], 'nosniff')
        self.assertEqual(res['X-Frame-Options'], 'SAMEORIGIN')
        self.assertEqual(res['Referrer-Policy'], 'strict-origin-when-cross-origin')
        self.assertIn('camera=(self)', res['Permissions-Policy'])

    def test_open_redirect_blocked_on_language_select(self):
        res = self.client.get(reverse('language_select'), {'next': 'https://evil.example.com/phish'})
        self.assertEqual(res.status_code, 200)
        self.assertNotContains(res, 'https://evil.example.com/phish')
        self.assertContains(res, 'value="/fertilizer/"')

    def test_newureabag_rejects_password_in_query_string(self):
        res = self.client.get(reverse('newureabag'), {'password': 'Auth'})
        self.assertEqual(res.status_code, 200)
        self.assertEqual(UreaBag.objects.count(), 0)
        self.assertFalse(self.client.session.get('newureabag_authenticated', False))

    def test_state_changing_endpoints_reject_get_requests(self):
        session = self.client.session
        session['farmer_logged_in'] = True
        session['farmer_id'] = "SEC_FARMER_1"
        session.save()

        # GET request to cancel booking must NOT cancel the booking
        self.client.get(reverse('farmer_cancel_booking', kwargs={'booking_id': self.booking.id}))
        self.booking.refresh_from_db()
        self.assertEqual(self.booking.status, 'BOOKED')

        # POST request properly cancels the booking
        self.client.post(reverse('farmer_cancel_booking', kwargs={'booking_id': self.booking.id}))
        self.booking.refresh_from_db()
        self.assertEqual(self.booking.status, 'CANCELLED')

    def test_negative_bag_booking_rejected(self):
        session = self.client.session
        session['farmer_logged_in'] = True
        session['farmer_id'] = "SEC_FARMER_1"
        session.save()

        initial_avail = self.slot.available_bags
        self.client.post(reverse('farmer_book_slot'), {
            'slot_id': str(self.slot.id),
            'bags': '-5',
            'payment_method': 'COD'
        })
        self.slot.refresh_from_db()
        self.assertEqual(self.slot.available_bags, initial_avail)

    def test_msp_agent_login_requires_valid_otp(self):
        # Attempt MSP agent login with invalid OTP
        res = self.client.post(
            '/api/agent/login/',
            data=json.dumps({
                'sso_id': 'RAJ-PACS-001',
                'otp': '000000',
                'g-recaptcha-response': 'local-offline-recaptcha-verified',
            }),
            content_type='application/json'
        )
        self.assertIn(res.status_code, (400, 401))
        self.assertIn('Invalid OTP', res.json().get('error', ''))

    def test_msp_rbac_blocks_unauthenticated_access_and_idor(self):
        import base64
        import os
        import time as _time
        from decimal import Decimal
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        from procurement.models import JanaadhaarFamilyGroup, Farmer as MspFarmer

        fam = JanaadhaarFamilyGroup.objects.create(janaadhaar_no="9000000001")
        f1 = MspFarmer.objects.create(
            farmer_id="88880000001", family_group=fam, full_name="Farmer One",
            mobile_no="9999999901", assigned_gss_area="Bagru", branch_area="Bagru", land_bigha=Decimal('10.00')
        )
        MspFarmer.objects.create(
            farmer_id="88880000002", family_group=fam, full_name="Farmer Two",
            mobile_no="9999999902", assigned_gss_area="Bagru", branch_area="Bagru", land_bigha=Decimal('10.00')
        )

        # 1. Unauthenticated calls to MSP farmer/agent/admin APIs MUST fail with 401
        self.assertEqual(self.client.get('/api/farmer/dashboard/?farmer_id=88880000001').status_code, 401)
        self.assertEqual(self.client.get('/api/admin/dashboard/').status_code, 401)
        self.assertEqual(self.client.get('/api/agent/dashboard/').status_code, 401)
        self.assertEqual(self.client.post('/api/payment/webhook/', data='{}', content_type='application/json').status_code, 401)

        # 2. Security handshake returns ephemeral AES-256-GCM key & CSRF token
        hs_res = self.client.get('/api/security/handshake/')
        self.assertEqual(hs_res.status_code, 200)
        hs = hs_res.json()
        self.assertEqual(hs['cipher'], 'AES-256-GCM')
        key = base64.b64decode(hs['key_b64'])
        kid = hs['kid']

        # 3. Encrypted AES-256-GCM login with reCAPTCHA
        def encrypt_post(path, payload, bearer=None):
            iv = os.urandom(12)
            ts = str(int(_time.time()))
            nonce = os.urandom(12).hex()
            aad = f"POST|{path}|{ts}|{nonce}".encode('utf-8')
            ct = AESGCM(key).encrypt(iv, json.dumps(payload).encode('utf-8'), aad)
            extra = {
                'HTTP_X_KS_ENCRYPTED': 'AES-256-GCM',
                'HTTP_X_KS_ACCEPT_ENCRYPTED': 'AES-256-GCM',
                'HTTP_X_KS_KID': kid,
                'HTTP_X_KS_TIMESTAMP': ts,
                'HTTP_X_KS_NONCE': nonce,
            }
            if bearer:
                extra['HTTP_AUTHORIZATION'] = f'Bearer {bearer}'
            resp = self.client.post(
                path,
                data=json.dumps({
                    'iv': base64.b64encode(iv).decode('ascii'),
                    'ciphertext': base64.b64encode(ct).decode('ascii'),
                }),
                content_type='application/json',
                **extra,
            )
            return resp, ts, nonce, iv, ct

        # Missing reCAPTCHA must fail
        bad_captcha_resp, _, _, _, _ = encrypt_post('/api/farmer/auth/login/', {'farmer_id': f1.farmer_id})
        self.assertEqual(bad_captcha_resp.status_code, 400)

        # In production (DEBUG=False), offline fallback token MUST be rejected
        prod_fallback_resp, _, _, _, _ = encrypt_post('/api/farmer/auth/login/', {
            'farmer_id': f1.farmer_id,
            'g-recaptcha-response': 'local-offline-recaptcha-verified',
        })
        self.assertEqual(prod_fallback_resp.status_code, 400)

        # Valid reCAPTCHA (mocked siteverify) + encrypted envelope succeeds and returns AES-256-GCM encrypted response
        from unittest.mock import patch
        with patch('procurement.views.verify_msp_recaptcha', return_value=True):
            login_resp, ts, nonce, iv, ct = encrypt_post('/api/farmer/auth/login/', {
                'farmer_id': f1.farmer_id,
                'g-recaptcha-response': 'valid-google-recaptcha-token',
            })
        self.assertEqual(login_resp.status_code, 200)
        self.assertEqual(login_resp['X-KS-Encrypted'], 'AES-256-GCM')

        # 4. Replay attack with same nonce MUST be rejected with 403
        replay_resp = self.client.post(
            '/api/farmer/auth/login/',
            data=json.dumps({
                'iv': base64.b64encode(iv).decode('ascii'),
                'ciphertext': base64.b64encode(ct).decode('ascii'),
            }),
            content_type='application/json',
            HTTP_X_KS_ENCRYPTED='AES-256-GCM',
            HTTP_X_KS_KID=kid,
            HTTP_X_KS_TIMESTAMP=ts,
            HTTP_X_KS_NONCE=nonce,
        )
        self.assertEqual(replay_resp.status_code, 403)

        # 5. Verify OTP & obtain signed Bearer token
        otp_resp, _, _, _, _ = encrypt_post('/api/farmer/auth/verify-otp/', {
            'farmer_id': f1.farmer_id,
            'otp': '123456',
        })
        self.assertEqual(otp_resp.status_code, 200)
        otp_env = otp_resp.json()
        resp_aad = f"RESP|/api/farmer/auth/verify-otp/|{otp_resp['X-KS-Timestamp']}|{otp_resp['X-KS-Nonce']}".encode('utf-8')
        otp_plain = json.loads(
            AESGCM(key).decrypt(
                base64.b64decode(otp_env['iv']),
                base64.b64decode(otp_env['ciphertext']),
                resp_aad,
            ).decode('utf-8')
        )
        bearer = otp_plain['token']

        # 6. Authenticated farmer CAN view own dashboard, CANNOT view another farmer (IDOR blocked -> 403)
        own_dash = self.client.get(
            f'/api/farmer/dashboard/?farmer_id={f1.farmer_id}',
            HTTP_AUTHORIZATION=f'Bearer {bearer}',
        )
        self.assertEqual(own_dash.status_code, 200)

        other_dash = self.client.get(
            '/api/farmer/dashboard/?farmer_id=88880000002',
            HTTP_AUTHORIZATION=f'Bearer {bearer}',
        )
        self.assertEqual(other_dash.status_code, 403)

        # 7. Fetch Metadata blocks cross-site mutating API calls
        cross_site = self.client.post(
            '/api/farmer/bookings/cancel/',
            data='{}',
            content_type='application/json',
            HTTP_SEC_FETCH_SITE='cross-site',
            HTTP_SEC_FETCH_MODE='cors',
        )
        self.assertEqual(cross_site.status_code, 403)

    def test_kubernetes_health_and_readiness_probes(self):
        self.assertEqual(self.client.get('/healthz').status_code, 200)
        self.assertEqual(self.client.get('/readyz').status_code, 200)


class ERPAuthBlacklistAndEncryptedV1APITests(TestCase):
    def setUp(self):
        self.client = Client()
        self.admin_user = User.objects.create_superuser('erp_root', 'erp@example.com', 'StrongAdmin#2026')
        self.center_a = GSSCenter.objects.create(
            name="Center Alpha",
            branch="Jaipur North",
            total_stock=10,
            cumulative_stock=10,
            allocated_bags_target=0,
            allocated_bags_scanned=0,
            city="Jaipur",
            latitude=26.9124,
            longitude=75.7873,
        )
        self.center_b = GSSCenter.objects.create(
            name="Center Beta",
            branch="Jaipur South",
            total_stock=25,
            cumulative_stock=25,
            allocated_bags_target=5,
            allocated_bags_scanned=1,
            city="Jaipur",
        )
        self.farmer = Farmer.objects.create(
            farmer_id="V1_FARMER_01",
            name="Ramesh Kumar",
            gender="Male",
            phone_number="9876543210",
            land_area=2.0,
            gss_center=self.center_a,
        )
        self.agent = DistributorAgent.objects.create(
            ssoid="V1_AGENT_01",
            name="Suresh Officer",
            phone_number="9123456780",
            gss_center=self.center_a,
        )
        self.slot = Slot.objects.create(
            gss_center=self.center_a,
            date=timezone.now().date() + timedelta(days=1),
            start_time=time(9, 0),
            end_time=time(12, 0),
            max_farmers=5,
            booked_farmers=0,
            max_bags=10,
            available_bags=10,
        )

    def _make_encrypted_helpers(self, client):
        import base64
        import os
        import time as _time
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM

        hs = client.get('/api/security/handshake/').json()
        key = base64.b64decode(hs['key_b64'])
        kid = hs['kid']

        def decrypt_resp(resp, path):
            self.assertEqual(resp.get('X-KS-Encrypted'), 'AES-256-GCM')
            env = resp.json()
            aad = f"RESP|{path}|{resp['X-KS-Timestamp']}|{resp['X-KS-Nonce']}".encode('utf-8')
            plain = AESGCM(key).decrypt(
                base64.b64decode(env['iv']),
                base64.b64decode(env['ciphertext']),
                aad,
            )
            return json.loads(plain.decode('utf-8'))

        def enc_get(path, bearer=None):
            ts = str(int(_time.time()))
            nonce = os.urandom(12).hex()
            extra = {
                'HTTP_X_KS_ENCRYPTED': 'AES-256-GCM',
                'HTTP_X_KS_ACCEPT_ENCRYPTED': 'AES-256-GCM',
                'HTTP_X_KS_KID': kid,
                'HTTP_X_KS_TIMESTAMP': ts,
                'HTTP_X_KS_NONCE': nonce,
            }
            if bearer:
                extra['HTTP_AUTHORIZATION'] = f'Bearer {bearer}'
            resp = client.get(path, **extra)
            pure_path = path.split('?', 1)[0]
            return resp, decrypt_resp(resp, pure_path)

        def enc_post(path, payload, bearer=None):
            iv = os.urandom(12)
            ts = str(int(_time.time()))
            nonce = os.urandom(12).hex()
            aad = f"POST|{path}|{ts}|{nonce}".encode('utf-8')
            ct = AESGCM(key).encrypt(iv, json.dumps(payload).encode('utf-8'), aad)
            extra = {
                'HTTP_X_KS_ENCRYPTED': 'AES-256-GCM',
                'HTTP_X_KS_ACCEPT_ENCRYPTED': 'AES-256-GCM',
                'HTTP_X_KS_KID': kid,
                'HTTP_X_KS_TIMESTAMP': ts,
                'HTTP_X_KS_NONCE': nonce,
            }
            if bearer:
                extra['HTTP_AUTHORIZATION'] = f'Bearer {bearer}'
            resp = client.post(
                path,
                data=json.dumps({
                    'iv': base64.b64encode(iv).decode('ascii'),
                    'ciphertext': base64.b64encode(ct).decode('ascii'),
                }),
                content_type='application/json',
                **extra,
            )
            return resp, decrypt_resp(resp, path)

        return enc_get, enc_post

    def test_erp_hardened_login_and_blacklist_clear(self):
        from unittest.mock import patch
        from KisanSevaAPP.models import BlacklistedDevice

        # 1. Unauthenticated ERP routes must redirect to /erp/login/
        dash_redir = self.client.get(reverse('erp_dashboard'))
        self.assertEqual(dash_redir.status_code, 302)
        self.assertIn('/erp/login/', dash_redir['Location'])

        bl_redir = self.client.get(reverse('erp_blacklist'))
        self.assertEqual(bl_redir.status_code, 302)
        self.assertIn('/erp/login/', bl_redir['Location'])

        # 2. ERP login rejects missing CAPTCHA
        no_cap = self.client.post(reverse('erp_login'), {
            'username': 'erp_root',
            'password': 'StrongAdmin#2026',
        })
        self.assertEqual(no_cap.status_code, 200)
        self.assertFalse(no_cap.wsgi_request.user.is_authenticated)

        # 3. ERP login succeeds with valid credentials + reCAPTCHA
        with patch('KisanSevaAPP.views.verify_recaptcha', return_value=True):
            ok_login = self.client.post(reverse('erp_login'), {
                'username': 'erp_root',
                'password': 'StrongAdmin#2026',
                'g-recaptcha-response': 'valid-token',
            })
        self.assertEqual(ok_login.status_code, 302)
        self.assertEqual(ok_login['Location'], reverse('erp_dashboard'))

        # 4. Blacklisted IP is blocked (403), visible in /erp/blacklist/, and unblocked on POST clear
        banned = BlacklistedDevice.objects.create(
            ip_address='203.0.113.77',
            device_id='dev-attacker-01',
            reason='Exceeded auth brute-force limit',
        )
        attacker_client = Client()
        blocked_res = attacker_client.get(reverse('home'), REMOTE_ADDR='203.0.113.77')
        self.assertEqual(blocked_res.status_code, 403)

        bl_page = self.client.get(reverse('erp_blacklist'))
        self.assertEqual(bl_page.status_code, 200)
        self.assertContains(bl_page, '203.0.113.77')

        clear_res = self.client.post(reverse('erp_blacklist_clear', kwargs={'device_id': banned.id}))
        self.assertEqual(clear_res.status_code, 302)
        self.assertFalse(BlacklistedDevice.objects.filter(ip_address='203.0.113.77').exists())

        # Access restored immediately after cache purge
        unblocked_res = attacker_client.get(reverse('home'), REMOTE_ADDR='203.0.113.77')
        self.assertEqual(unblocked_res.status_code, 200)

    def test_api_stock_sync_blocks_cross_center_and_erp_leaks(self):
        # Farmer must NOT receive ERP center stock totals
        farmer_client = Client()
        s = farmer_client.session
        s['farmer_logged_in'] = True
        s['farmer_id'] = self.farmer.farmer_id
        s.save()
        f_data = farmer_client.get(reverse('api_stock_sync')).json()
        self.assertEqual(f_data.get('centers', {}), {})
        self.assertIn(str(self.slot.id), f_data.get('slots', {}))
        self.assertNotIn('booked_farmers', f_data['slots'][str(self.slot.id)])

        # Agent ONLY receives their own center, never Center Beta
        agent_client = Client()
        s2 = agent_client.session
        s2['agent_logged_in'] = True
        s2['agent_ssoid'] = self.agent.ssoid
        s2.save()
        a_data = agent_client.get(reverse('api_stock_sync')).json()
        self.assertIn(str(self.center_a.id), a_data['centers'])
        self.assertNotIn(str(self.center_b.id), a_data['centers'])

    def test_encrypted_v1_api_full_lifecycle_and_anti_circumvention(self):
        from unittest.mock import patch
        from KisanSevaAPP.models import BlacklistedDevice

        # 1. Plaintext request to /api/v1/* MUST be rejected (403)
        plaintext_resp = self.client.get('/api/v1/centers/')
        self.assertEqual(plaintext_resp.status_code, 403)
        self.assertEqual(plaintext_resp.json().get('code'), 'ENCRYPTION_HANDSHAKE_REQUIRED')

        # 2. Admin encrypted session: login, allocate stock, mint bag, list & clear blacklist
        admin_client = Client()
        a_get, a_post = self._make_encrypted_helpers(admin_client)
        with patch('KisanSevaAPP.api_views.verify_msp_recaptcha', return_value=True):
            r_adm, d_adm = a_post('/api/v1/auth/admin/login/', {
                'username': 'erp_root',
                'password': 'StrongAdmin#2026',
                'g-recaptcha-response': 'ok',
            })
        self.assertEqual(r_adm.status_code, 200)
        admin_token = d_adm['token']

        r_alloc, d_alloc = a_post('/api/v1/admin/allocate-stock/', {
            'center_ids': [self.center_a.id],
            'bags': 2,
        }, bearer=admin_token)
        self.assertEqual(r_alloc.status_code, 200)

        r_mint, d_mint = a_post('/api/v1/ureabag/mint/', {'center_id': self.center_a.id}, bearer=admin_token)
        self.assertEqual(r_mint.status_code, 201)
        bag_key = d_mint['bag_key']
        self.assertEqual(d_mint['status'], 'DISPATCHED_TO_CENTER')

        # Blacklist clear via encrypted /api/v1/admin/blacklist/
        bl_entry = BlacklistedDevice.objects.create(ip_address='198.51.100.5', device_id='bad-api-dev', reason='Test')
        r_bl, d_bl = a_get('/api/v1/admin/blacklist/', bearer=admin_token)
        self.assertEqual(r_bl.status_code, 200)
        self.assertEqual(d_bl['count'], 1)
        r_clr, d_clr = a_post(f'/api/v1/admin/blacklist/{bl_entry.id}/clear/', {}, bearer=admin_token)
        self.assertEqual(r_clr.status_code, 200)
        self.assertEqual(d_clr['cleared_ip'], '198.51.100.5')

        # 3. Farmer encrypted session: verify CAPTCHA bypass blocked, centers fetch, hold, confirm, order history
        farmer_client = Client()
        f_get, f_post = self._make_encrypted_helpers(farmer_client)

        # Anti-circumvention: OTP verify BEFORE CAPTCHA login MUST fail
        r_bypass, _ = f_post('/api/v1/auth/farmer/verify-otp/', {'farmer_id': 'V1_FARMER_01', 'otp': '123456'})
        self.assertEqual(r_bypass.status_code, 400)

        with patch('KisanSevaAPP.api_views.verify_msp_recaptcha', return_value=True):
            r_fl, _ = f_post('/api/v1/auth/farmer/login/', {
                'farmer_id': 'V1_FARMER_01',
                'g-recaptcha-response': 'ok',
            })
        self.assertEqual(r_fl.status_code, 200)

        r_fo, d_fo = f_post('/api/v1/auth/farmer/verify-otp/', {'farmer_id': 'V1_FARMER_01', 'otp': '123456'})
        self.assertEqual(r_fo.status_code, 200)
        farmer_token = d_fo['token']

        # Centers details API returns GSS centers without leaking ERP internal targets to farmer
        r_centers, d_centers = f_get('/api/v1/centers/', bearer=farmer_token)
        self.assertEqual(r_centers.status_code, 200)
        self.assertTrue(len(d_centers['gss_centers']) >= 2)
        self.assertNotIn('allocated_bags_target', d_centers['gss_centers'][0])

        # Hold -> Confirm -> Order history
        r_hold, d_hold = f_post('/api/v1/fertilizer/bookings/hold/', {
            'slot_id': self.slot.id,
            'bags': 1,
            'payment_method': 'ONLINE',
        }, bearer=farmer_token)
        self.assertEqual(r_hold.status_code, 201)
        ref_id = d_hold['booking']['reference_id']

        # Anti-circumvention: duplicate concurrent hold MUST fail (409)
        r_dup, _ = f_post('/api/v1/fertilizer/bookings/hold/', {
            'slot_id': self.slot.id,
            'bags': 1,
            'payment_method': 'COD',
        }, bearer=farmer_token)
        self.assertEqual(r_dup.status_code, 409)

        r_conf, d_conf = f_post('/api/v1/fertilizer/bookings/confirm/', {'reference_id': ref_id}, bearer=farmer_token)
        self.assertEqual(r_conf.status_code, 200)
        self.assertEqual(d_conf['booking']['status'], 'BOOKED')

        r_orders, d_orders = f_get('/api/v1/fertilizer/orders/', bearer=farmer_token)
        self.assertEqual(r_orders.status_code, 200)
        self.assertEqual(d_orders['count'], 1)

        # Anti-circumvention: Farmer CANNOT scan bag before Agent verifies arrival (403)
        r_early_scan, _ = f_post('/api/v1/fertilizer/bags/scan/', {
            'reference_id': ref_id,
            'bag_key': bag_key,
        }, bearer=farmer_token)
        self.assertEqual(r_early_scan.status_code, 403)

        # 4. Agent encrypted session: verify booking, test bag-before-accept bypass, accept bag
        agent_client = Client()
        ag_get, ag_post = self._make_encrypted_helpers(agent_client)
        with patch('KisanSevaAPP.api_views.verify_msp_recaptcha', return_value=True):
            r_al, _ = ag_post('/api/v1/auth/agent/login/', {
                'ssoid': 'V1_AGENT_01',
                'g-recaptcha-response': 'ok',
            })
        self.assertEqual(r_al.status_code, 200)
        r_ao, d_ao = ag_post('/api/v1/auth/agent/verify-otp/', {'ssoid': 'V1_AGENT_01', 'otp': '123456'})
        self.assertEqual(r_ao.status_code, 200)
        agent_token = d_ao['token']

        r_ver, d_ver = ag_post('/api/v1/agent/verify-booking/', {'reference_id': ref_id}, bearer=agent_token)
        self.assertEqual(r_ver.status_code, 200)
        self.assertTrue(d_ver['booking']['agent_verified'])

        # Anti-circumvention: Farmer STILL cannot scan bag while status is DISPATCHED_TO_CENTER (400)
        r_unowned_scan, _ = f_post('/api/v1/fertilizer/bags/scan/', {
            'reference_id': ref_id,
            'bag_key': bag_key,
        }, bearer=farmer_token)
        self.assertEqual(r_unowned_scan.status_code, 400)

        # Agent accepts bag -> OWNED_BY_CENTER
        r_acc, d_acc = ag_post('/api/v1/agent/accept-bag/', {'bag_key': bag_key}, bearer=agent_token)
        self.assertEqual(r_acc.status_code, 200)
        self.assertEqual(d_acc['bag_status'], 'OWNED_BY_CENTER')

        # 5. Farmer scans bag -> ACCEPTED_BY_FARMER & booking DISTRIBUTED
        r_scan, d_scan = f_post('/api/v1/fertilizer/bags/scan/', {
            'reference_id': ref_id,
            'bag_key': bag_key,
        }, bearer=farmer_token)
        self.assertEqual(r_scan.status_code, 200)
        self.assertEqual(d_scan['bag_status'], 'ACCEPTED_BY_FARMER')
        self.assertTrue(d_scan['allocation_completed'])
        self.assertEqual(d_scan['booking']['status'], 'DISTRIBUTED')

    def test_msp_flow_anti_circumvention_and_admin_blacklist_api(self):
        from decimal import Decimal
        from unittest.mock import patch
        from KisanSevaAPP.models import BlacklistedDevice
        from procurement.models import (
            JanaadhaarFamilyGroup, Farmer as MspFarmer, Crop, Center,
            Officer, Slot as MspSlot, Booking as MspBooking,
        )

        # 1. MSP Farmer OTP bypass (without CAPTCHA login step) MUST fail
        c_farmer = Client()
        fam = JanaadhaarFamilyGroup.objects.create(janaadhaar_no="9011223344")
        mf = MspFarmer.objects.create(
            farmer_id="77770000001", family_group=fam, full_name="MSP Farmer",
            mobile_no="9999000011", assigned_gss_area="Bagru", branch_area="Bagru", land_bigha=Decimal('10.00'),
        )
        bypass_otp = c_farmer.post(
            '/api/farmer/auth/verify-otp/',
            data=json.dumps({'farmer_id': mf.farmer_id, 'otp': '123456'}),
            content_type='application/json',
        )
        self.assertEqual(bypass_otp.status_code, 400)

        # 2. MSP Agent anti-circumvention: cannot evaluate CONFIRMED booking before Gate QR CHECKED_IN,
        #    and cannot complete procurement before ACCEPTED
        crop = Crop.objects.create(
            crop_code='WHEAT',
            name='Wheat',
            department_agency='RAJFED',
            msp_rate=Decimal('2275.00'),
            yield_multiplier_per_bigha=Decimal('8.00'),
        )
        pacs = Center.objects.create(center_code='PACS-SEC-1', name='Bagru PACS', branch_name='Bagru', address='Jaipur')
        Officer.objects.create(sso_id='OFF-SEC-1', officer_name='Sec Officer', role='OPERATOR', center=pacs, mobile_no='9888777666')
        mslot = MspSlot.objects.create(
            center=pacs, crop=crop, date=timezone.now().date() + timedelta(days=1),
            start_time=time(9, 0), end_time=time(12, 0), max_farmers=10, max_weight=Decimal('500.00'), status='OPEN',
        )
        mb = MspBooking.objects.create(
            reference_id='MSP-SEC-BOOK-1', farmer=mf, slot=mslot, crop=crop,
            declared_weight=Decimal('10.00'), status='CONFIRMED',
        )

        c_agent = Client()
        with patch('procurement.views.verify_msp_recaptcha', return_value=True):
            ag_res = c_agent.post(
                '/api/agent/auth/login/',
                data=json.dumps({'sso_id': 'OFF-SEC-1', 'otp': '123456', 'g-recaptcha-response': 'ok'}),
                content_type='application/json',
            )
        self.assertEqual(ag_res.status_code, 200)
        ag_token = ag_res.json()['token']

        # Evaluate before CHECKED_IN -> 400
        eval_early = c_agent.post(
            '/api/agent/verify/evaluate/',
            data=json.dumps({'booking_ref': mb.reference_id, 'decision': 'APPROVE', 'provisional_weight': '10.0'}),
            content_type='application/json',
            HTTP_AUTHORIZATION=f'Bearer {ag_token}',
        )
        self.assertEqual(eval_early.status_code, 400)

        # Complete procurement before ACCEPTED -> 400
        mb.status = 'CHECKED_IN'
        mb.save(update_fields=['status'])
        comp_early = c_agent.post(
            '/api/agent/procurement/complete/',
            data=json.dumps({'booking_ref': mb.reference_id, 'final_weight': '10.0'}),
            content_type='application/json',
            HTTP_AUTHORIZATION=f'Bearer {ag_token}',
        )
        self.assertEqual(comp_early.status_code, 400)

        # Authenticated /api/centers/ returns active PACS centers
        centers_res = c_agent.get('/api/centers/', HTTP_AUTHORIZATION=f'Bearer {ag_token}')
        self.assertEqual(centers_res.status_code, 200)
        self.assertGreaterEqual(centers_res.json()['count'], 1)

        # 3. MSP Master Admin blacklist list & clear
        c_admin = Client()
        with patch('procurement.views.verify_msp_recaptcha', return_value=True):
            adm_res = c_admin.post(
                '/api/admin/auth/login/',
                data=json.dumps({'username': 'erp_root', 'password': 'StrongAdmin#2026', 'g-recaptcha-response': 'ok'}),
                content_type='application/json',
            )
        self.assertEqual(adm_res.status_code, 200)
        adm_token = adm_res.json()['token']

        bl = BlacklistedDevice.objects.create(ip_address='198.51.100.88', device_id='msp-bad-dev', reason='Rate limit')
        bl_list = c_admin.get('/api/admin/blacklist/', HTTP_AUTHORIZATION=f'Bearer {adm_token}')
        self.assertEqual(bl_list.status_code, 200)
        self.assertEqual(bl_list.json()['count'], 1)

        bl_clear = c_admin.post(f'/api/admin/blacklist/{bl.id}/clear/', data='{}', content_type='application/json', HTTP_AUTHORIZATION=f'Bearer {adm_token}')
        self.assertEqual(bl_clear.status_code, 200)
        self.assertFalse(BlacklistedDevice.objects.filter(ip_address='198.51.100.88').exists())

    def test_json_translations_and_cross_app_urea_msp_independence(self):
        from decimal import Decimal
        from unittest.mock import patch
        from procurement.models import (
            JanaadhaarFamilyGroup, Farmer as MspFarmer, Crop, Center,
            Slot as MspSlot, Booking as MspBooking,
        )

        # 1. Unified translations.json API serves EN & HI keys including MSP statuses, crops, units & ERP strings
        tr_res = self.client.get(reverse('api_i18n_translations'))
        self.assertEqual(tr_res.status_code, 200)
        tr_json = tr_res.json()
        self.assertEqual(tr_json['hi']['crop.MUSTARD'], 'सरसों')
        self.assertEqual(tr_json['hi']['status.CONFIRMED'], 'पुष्ट')
        self.assertEqual(tr_json['hi']['unit.Q'], 'क्विंटल')
        self.assertEqual(tr_json['hi']['Blacklisted IPs'], 'ब्लैकलिस्ट किए गए आईपी')

        # Switch language via unified JSON switcher -> persists across pages
        lang_res = self.client.post(reverse('set_app_language'), {'language': 'hi', 'next': '/'})
        self.assertEqual(lang_res.status_code, 302)
        home_hi = self.client.get(reverse('home'))
        self.assertContains(home_hi, 'फसल सेतु एवं वितरण सेवा')

        # 2. Same Farmer ID books Urea in FasalSetu AND books MSP slot independently in the SAME browser session!
        shared_fid = "V1_FARMER_01"
        fam = JanaadhaarFamilyGroup.objects.create(janaadhaar_no="9988776655")
        MspFarmer.objects.create(
            farmer_id=shared_fid,
            family_group=fam,
            full_name="Ramesh Kumar",
            mobile_no="9876543210",
            assigned_gss_area="Center Alpha",
            branch_area="Jaipur North",
            land_bigha=Decimal('10.00'),
        )
        crop = Crop.objects.create(
            crop_code='MUSTARD', name='Mustard', name_hi='सरसों',
            department_agency='TILAM', msp_rate=Decimal('5650.00'), yield_multiplier_per_bigha=Decimal('2.20'),
        )
        pacs = Center.objects.create(center_code='PACS-IND-1', name='Center Alpha', branch_name='Jaipur North')
        msp_slot = MspSlot.objects.create(
            center=pacs, crop=crop, date=timezone.localdate() + timedelta(days=1),
            start_time=time(9, 0), end_time=time(13, 0), max_farmers=10, max_weight=Decimal('300.00'), status='OPEN',
        )

        # Book Urea in FasalSetu
        with patch('KisanSevaAPP.views.verify_recaptcha', return_value=True):
            self.client.post(reverse('farmer_login'), {'farmer_id': shared_fid, 'g-recaptcha-response': 'ok'})
        self.client.post(reverse('farmer_otp'), {'otp': '123456'})
        hold_urea = self.client.post(reverse('farmer_book_slot'), {
            'slot_id': str(self.slot.id),
            'bags': '1',
            'payment_method': 'ONLINE',
        })
        self.assertEqual(hold_urea.status_code, 302)
        self.assertEqual(Booking.objects.filter(farmer=self.farmer).count(), 1)

        # In the EXACT SAME browser session, log into MSP and book an MSP slot -> MUST succeed!
        f_get, f_post = self._make_encrypted_helpers(self.client)
        with patch('procurement.views.verify_msp_recaptcha', return_value=True):
            r_ml, _ = f_post('/api/farmer/auth/login/', {'farmer_id': shared_fid, 'g-recaptcha-response': 'ok'})
        self.assertEqual(r_ml.status_code, 200)
        r_mo, d_mo = f_post('/api/farmer/auth/verify-otp/', {'farmer_id': shared_fid, 'otp': '123456'})
        self.assertEqual(r_mo.status_code, 200)
        msp_token = d_mo['token']

        r_hold, d_hold = f_post('/api/farmer/bookings/hold/', {
            'farmer_id': shared_fid,
            'slot_id': msp_slot.id,
            'declared_weight': '10.0',
        }, bearer=msp_token)
        self.assertEqual(r_hold.status_code, 201)
        self.assertEqual(MspBooking.objects.filter(farmer__farmer_id=shared_fid).count(), 1)

        # Logging out of FasalSetu MUST NOT wipe the MSP session or reset Hindi language!
        self.client.get(reverse('farmer_logout'))
        self.assertEqual(self.client.cookies['django_language'].value, 'hi')
        r_dash, _ = f_get(f'/api/farmer/dashboard/?farmer_id={shared_fid}', bearer=msp_token)
        self.assertEqual(r_dash.status_code, 200)

    def test_all_templates_compile_and_book_slot_renders(self):
        import os
        from django.conf import settings
        from django.template.loader import get_template

        # 1. Every single HTML template in KisanSevaAPP/templates MUST parse cleanly
        tpl_root = os.path.join(settings.BASE_DIR, 'KisanSevaAPP', 'templates')
        compiled_count = 0
        for dp, _, fns in os.walk(tpl_root):
            for fn in fns:
                if fn.endswith('.html'):
                    rel = os.path.relpath(os.path.join(dp, fn), tpl_root).replace('\\', '/')
                    get_template(rel)
                    compiled_count += 1
        self.assertGreaterEqual(compiled_count, 25)

        # 2. /farmer/book-slot/ renders 200 in both English and Hindi with interpolated bag quota
        session = self.client.session
        session['farmer_logged_in'] = True
        session['farmer_id'] = self.farmer.farmer_id
        session.save()

        en_res = self.client.get(reverse('farmer_book_slot'))
        self.assertEqual(en_res.status_code, 200)
        self.assertContains(en_res, f"You are eligible for {self.farmer.allocated_bags} bags.")

        self.client.post(reverse('set_app_language'), {'language': 'hi', 'next': '/'})
        hi_res = self.client.get(reverse('farmer_book_slot'))
        self.assertEqual(hi_res.status_code, 200)
        self.assertContains(hi_res, f"आप {self.farmer.allocated_bags} बोरियों के लिए पात्र हैं।")



