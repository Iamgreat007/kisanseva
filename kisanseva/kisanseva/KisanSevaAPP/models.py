from django.db import models
from django.utils import timezone
from django.conf import settings
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.backends import default_backend
from cryptography.hazmat.primitives import padding
import hashlib
import base64
from django.db.models import Sum, Q
from django.db.models.functions import Coalesce

def deterministic_encrypt(plaintext: str) -> str:
    key = hashlib.sha256(settings.SECRET_KEY.encode()).digest()
    iv = hashlib.md5(settings.SECRET_KEY.encode()).digest()
    
    padder = padding.PKCS7(128).padder()
    padded_data = padder.update(str(plaintext).encode()) + padder.finalize()
    
    cipher = Cipher(algorithms.AES(key), modes.CBC(iv), backend=default_backend())
    encryptor = cipher.encryptor()
    ciphertext = encryptor.update(padded_data) + encryptor.finalize()
    
    return base64.urlsafe_b64encode(ciphertext).decode()

def deterministic_decrypt(ciphertext_b64: str) -> str:
    key = hashlib.sha256(settings.SECRET_KEY.encode()).digest()
    iv = hashlib.md5(settings.SECRET_KEY.encode()).digest()
    
    ciphertext = base64.urlsafe_b64decode(ciphertext_b64)
    
    cipher = Cipher(algorithms.AES(key), modes.CBC(iv), backend=default_backend())
    decryptor = cipher.decryptor()
    padded_data = decryptor.update(ciphertext) + decryptor.finalize()
    
    unpadder = padding.PKCS7(128).unpadder()
    plaintext = unpadder.update(padded_data) + unpadder.finalize()
    
    return plaintext.decode()

from collections import UserString

class LazyDecryptedString(UserString):
    def __init__(self, encrypted_value):
        self.encrypted_value = encrypted_value
        self._decrypted_value = None

    @property
    def data(self):
        if self._decrypted_value is None:
            if self.encrypted_value is None:
                return None
            try:
                self._decrypted_value = deterministic_decrypt(self.encrypted_value)
            except Exception:
                self._decrypted_value = self.encrypted_value
        return self._decrypted_value
        
    @data.setter
    def data(self, value):
        self._decrypted_value = value

class EncryptedCharField(models.CharField):
    def __init__(self, *args, **kwargs):
        if 'max_length' in kwargs:
            kwargs['max_length'] = max(kwargs['max_length'] * 4, 255)
        super().__init__(*args, **kwargs)

    def from_db_value(self, value, expression, connection):
        if value is None:
            return value
        return LazyDecryptedString(value)

    def to_python(self, value):
        return value

    def get_prep_value(self, value):
        if isinstance(value, LazyDecryptedString):
            # If the value hasn't been modified/accessed, we can return the raw encrypted string directly!
            if value._decrypted_value is None:
                return value.encrypted_value
            value = str(value)
            
        value = super().get_prep_value(value)
        if value is None:
            return value
        return deterministic_encrypt(value)


class GSSCenter(models.Model):
    name = models.CharField(max_length=255, unique=True)
    branch = models.CharField(max_length=255)
    total_stock = models.IntegerField(default=0)
    cumulative_stock = models.IntegerField(default=0)
    allocated_bags_target = models.IntegerField(default=0)
    allocated_bags_scanned = models.IntegerField(default=0)
    latitude = models.FloatField(null=True, blank=True)
    longitude = models.FloatField(null=True, blank=True)
    city = models.CharField(max_length=100, default='Hyderabad', null=True, blank=True)

    @property
    def pending_allocated_bags(self):
        return max(0, self.allocated_bags_target - self.allocated_bags_scanned)

    @property
    def unallocated_stock(self):
        from django.db.models import Sum, Q
        from django.db.models.functions import Coalesce
        from django.utils import timezone
        
        today = timezone.now().date()
        locked = 0
        
        slots = self.slots.annotate(
            total_distributed=Coalesce(Sum('bookings__bags_booked', filter=Q(bookings__status='DISTRIBUTED')), 0),
            total_booked=Coalesce(Sum('bookings__bags_booked'), 0)
        )
        
        for slot in slots:
            if slot.date >= today:
                locked += (slot.max_bags - slot.total_distributed)
            else:
                locked += (slot.total_booked - slot.total_distributed)
                
        return self.total_stock - locked

    def __str__(self):
        return f"{self.name} ({self.branch})"


class Farmer(models.Model):
    # farmer_id is the KISAN ID, unique string
    farmer_id = EncryptedCharField(max_length=50, unique=True)
    name = EncryptedCharField(max_length=255)
    gender = models.CharField(max_length=20)
    phone_number = EncryptedCharField(max_length=15, default='9618641345') # Default test phone
    land_area = models.FloatField(default=0.0)
    gss_center = models.ForeignKey(GSSCenter, on_delete=models.SET_NULL, null=True, related_name='farmers')
    current_session_key = models.CharField(max_length=40, null=True, blank=True)
    latitude = models.FloatField(null=True, blank=True)
    longitude = models.FloatField(null=True, blank=True)
    penalty_until = models.DateTimeField(null=True, blank=True)
    
    @property
    def total_center_land(self):
        if not self.gss_center:
            return 1.0
        from django.db.models import Sum
        total = self.gss_center.farmers.aggregate(total=Sum('land_area'))['total']
        return total if total and total > 0 else 1.0

    @property
    def allocated_bags(self):
        BAGS_PER_ACRE = 2
        import math
        return max(1, math.ceil(self.land_area * BAGS_PER_ACRE))
        
    @property
    def remaining_allocation(self):
        from django.db.models import Sum, Q
        import math
        booked = self.bookings.filter(Q(status='BOOKED') | Q(status='DISTRIBUTED')).aggregate(total=Sum('bags_booked'))['total'] or 0
        return max(0, math.ceil(self.allocated_bags) - booked)

    def __str__(self):
        return f"{self.name} ({self.farmer_id})"


class DistributorAgent(models.Model):
    ssoid = EncryptedCharField(max_length=100, unique=True)
    name = EncryptedCharField(max_length=255, null=True, blank=True)
    phone_number = EncryptedCharField(max_length=15)
    gss_center = models.ForeignKey(GSSCenter, on_delete=models.CASCADE, related_name='distributors', null=True, blank=True)
    current_session_key = models.CharField(max_length=40, null=True, blank=True)

    def __str__(self):
        return f"{self.ssoid}"


class Slot(models.Model):
    gss_center = models.ForeignKey(GSSCenter, on_delete=models.CASCADE, related_name='slots')
    date = models.DateField(default=timezone.now, db_index=True)
    start_time = models.TimeField(null=True, blank=True)
    end_time = models.TimeField(null=True, blank=True)
    max_farmers = models.IntegerField(default=0)
    booked_farmers = models.IntegerField(default=0)
    max_bags = models.IntegerField(default=0)
    available_bags = models.IntegerField(default=0)

    class Meta:
        indexes = [
            models.Index(fields=['gss_center', 'date'], name='ks_slot_center_date_idx'),
        ]

    def __str__(self):
        return f"Slot at {self.gss_center.name} on {self.date} {self.start_time}-{self.end_time}"

    @property
    def is_full(self):
        return self.booked_farmers >= self.max_farmers or self.available_bags <= 0

    @property
    def completed_farmers(self):
        return self.bookings.filter(status='DISTRIBUTED').count()

    @property
    def pending_farmers(self):
        return self.bookings.filter(status='BOOKED').count()

    @property
    def distributed_bags(self):
        from django.db.models import Sum
        return self.bookings.filter(status='DISTRIBUTED').aggregate(total=Sum('bags_booked'))['total'] or 0


class Booking(models.Model):
    PAYMENT_CHOICES = (
        ('ONLINE', 'Online'),
        ('COD', 'Cash on Delivery')
    )
    STATUS_CHOICES = (
        ('PENDING', 'Pending'),
        ('COMPLETED', 'Completed')
    )
    FULFILLMENT_CHOICES = (
        ('HELD', 'Held'),
        ('BOOKED', 'Booked'),
        ('DISTRIBUTED', 'Distributed'),
        ('CANCELLED', 'Cancelled'),
        ('NO_SHOW', 'No Show')
    )

    farmer = models.ForeignKey(Farmer, on_delete=models.CASCADE, related_name='bookings')
    slot = models.ForeignKey(Slot, on_delete=models.CASCADE, related_name='bookings')
    reference_id = models.CharField(max_length=100, unique=True)
    bags_booked = models.IntegerField(default=1)
    payment_method = models.CharField(max_length=20, choices=PAYMENT_CHOICES, default='ONLINE')
    payment_status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='PENDING')
    status = models.CharField(max_length=20, choices=FULFILLMENT_CHOICES, default='BOOKED')
    transaction_id = models.CharField(max_length=100, null=True, blank=True)
    booking_date = models.DateTimeField(auto_now_add=True)
    held_until = models.DateTimeField(null=True, blank=True)
    late_notice_filed = models.BooleanField(default=False)
    late_notice_approved = models.BooleanField(default=False)
    agent_verified = models.BooleanField(default=False)
    bags_scanned = models.IntegerField(default=0)

    class Meta:
        indexes = [
            models.Index(fields=['farmer', 'status'], name='ks_booking_farmer_status_idx'),
            models.Index(fields=['slot', 'status'], name='ks_booking_slot_status_idx'),
            models.Index(fields=['status', 'held_until'], name='ks_booking_status_held_idx'),
        ]

    def __str__(self):
        return f"Booking {self.reference_id} for {self.farmer.name}"


class UreaBag(models.Model):
    STATUS_CHOICES = (
        ('DISPATCHED_TO_CENTRAL_HUB', 'Dispatched to a Central Hub'),
        ('DISPATCHED_TO_CENTER', 'Dispatched to a Distribution Centre'),
        ('OWNED_BY_CENTER', 'Owned by a Distribution Centre'),
        ('ACCEPTED_BY_FARMER', 'Accepted by a Farmer'),
    )

    bag_key = models.CharField(max_length=64, unique=True, db_index=True)
    status = models.CharField(
        max_length=40,
        choices=STATUS_CHOICES,
        default='DISPATCHED_TO_CENTRAL_HUB'
    )
    gss_center = models.ForeignKey(
        GSSCenter,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='urea_bags'
    )
    farmer = models.ForeignKey(
        Farmer,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='urea_bags'
    )
    booking = models.ForeignKey(
        Booking,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='scanned_urea_bags'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    dispatched_to_center_at = models.DateTimeField(null=True, blank=True)
    received_by_center_at = models.DateTimeField(null=True, blank=True)
    accepted_by_farmer_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"UreaBag {self.bag_key} ({self.get_status_display()})"

class BlacklistedDevice(models.Model):
    ip_address = models.GenericIPAddressField()
    device_id = models.CharField(max_length=64)
    reason = models.CharField(max_length=255)
    timestamp = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Banned IP: {self.ip_address} Device: {self.device_id}"
