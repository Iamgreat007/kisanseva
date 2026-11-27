import uuid
from decimal import Decimal
from django.db import models
from django.utils import timezone


class JanaadhaarFamilyGroup(models.Model):
    """
    Family grouping entity keyed by shared Janaadhar Card No.
    Enforces family aggregate cap and prevents gaming across members.
    """
    janaadhaar_no = models.CharField(max_length=30, unique=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Janaadhaar Family Group"
        verbose_name_plural = "Janaadhaar Family Groups"

    def __str__(self):
        return f"Janaadhaar: {self.janaadhaar_no}"

    def total_members(self):
        return self.farmers.count()


class Farmer(models.Model):
    """
    Individual Farmer entity derived from Master Farmers Database.
    Farmers authenticate individually using their Farmer ID.
    """
    GENDER_CHOICES = [
        ('Male', 'Male'),
        ('Female', 'Female'),
        ('Other', 'Other'),
    ]

    farmer_id = models.CharField(max_length=30, unique=True, db_index=True)
    family_group = models.ForeignKey(
        JanaadhaarFamilyGroup,
        on_delete=models.CASCADE,
        related_name='farmers'
    )
    full_name = models.CharField(max_length=150)
    gender = models.CharField(max_length=10, choices=GENDER_CHOICES, default='Male')
    mobile_no = models.CharField(max_length=20, db_index=True)
    assigned_gss_area = models.CharField(max_length=100, null=True, blank=True, db_index=True)
    branch_area = models.CharField(max_length=100, null=True, blank=True, db_index=True)
    land_bigha = models.DecimalField(max_digits=8, decimal_places=2, default=Decimal('0.00'))
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Farmer"
        verbose_name_plural = "Farmers"
        ordering = ['farmer_id']

    def __str__(self):
        return f"{self.full_name} ({self.farmer_id}) - {self.assigned_gss_area or 'Unassigned'}"

    @property
    def has_valid_land_record(self):
        return bool(self.assigned_gss_area and self.branch_area and self.land_bigha > Decimal('0.00'))


class RepresentativeLink(models.Model):
    """
    Links a responsible farmer account with up to 4 other Farmer IDs
    (e.g. elderly parent or family member) who authorized them to deliver produce.
    """
    STATUS_CHOICES = [
        ('PENDING_OTP', 'Pending OTP Verification'),
        ('ACTIVE', 'Active'),
        ('REVOKED', 'Revoked'),
    ]

    responsible_farmer = models.ForeignKey(
        Farmer,
        on_delete=models.CASCADE,
        related_name='linked_representatives'
    )
    linked_farmer = models.ForeignKey(
        Farmer,
        on_delete=models.CASCADE,
        related_name='represented_by'
    )
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='ACTIVE')
    linked_at = models.DateTimeField(auto_now_add=True)
    unlinked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        unique_together = ('responsible_farmer', 'linked_farmer')
        verbose_name = "Representative Link"
        verbose_name_plural = "Representative Links"

    def __str__(self):
        return f"{self.responsible_farmer.full_name} -> {self.linked_farmer.full_name} ({self.status})"


class Crop(models.Model):
    """
    Unified Crop Catalog usable across all procurement centers and departments.
    """
    SEASON_CHOICES = [
        ('Rabi', 'Rabi'),
        ('Kharif', 'Kharif'),
        ('Zaid', 'Zaid'),
    ]

    crop_code = models.CharField(max_length=30, unique=True, db_index=True)
    name = models.CharField(max_length=100)
    name_hi = models.CharField(max_length=100, blank=True)
    department_agency = models.CharField(max_length=150)
    season = models.CharField(max_length=20, choices=SEASON_CHOICES, default='Rabi')
    unit = models.CharField(max_length=20, default='Quintal')
    yield_multiplier_per_bigha = models.DecimalField(max_digits=6, decimal_places=2, default=Decimal('3.00'))
    family_max_cap = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('150.00'))
    msp_rate = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('2275.00'))
    is_in_season = models.BooleanField(default=True)

    class Meta:
        verbose_name = "Crop"
        verbose_name_plural = "Crops"

    def __str__(self):
        return f"{self.name} ({self.name_hi}) - {self.department_agency}"


class Center(models.Model):
    """
    Procurement Distribution Center (PACS) from Officer Directory.
    """
    center_code = models.CharField(max_length=50, unique=True, db_index=True)
    name = models.CharField(max_length=150, db_index=True)
    branch_name = models.CharField(max_length=100, db_index=True)
    latitude = models.FloatField(default=26.9124)
    longitude = models.FloatField(default=75.7873)
    address = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    crops = models.ManyToManyField(Crop, related_name='centers', blank=True)

    class Meta:
        verbose_name = "Procurement Center"
        verbose_name_plural = "Procurement Centers"
        ordering = ['name']

    def __str__(self):
        return f"{self.name} PACS ({self.branch_name})"


class Officer(models.Model):
    """
    Officer/Agent entity with SSO ID and role-scoped permissions.
    """
    ROLE_CHOICES = [
        ('CENTER_MANAGER', 'Center Manager'),
        ('QUALITY_VERIFIER', 'Quality Verifier'),
        ('DOCUMENT_VERIFIER', 'Document Verifier'),
        ('OPERATOR', 'Procurement Operator'),
        ('ADMIN', 'District/Master Admin'),
    ]

    sso_id = models.CharField(max_length=50, db_index=True)
    officer_name = models.CharField(max_length=150)
    mobile_no = models.CharField(max_length=20)
    center = models.ForeignKey(
        Center,
        on_delete=models.CASCADE,
        related_name='officers',
        null=True,
        blank=True
    )
    role = models.CharField(max_length=30, choices=ROLE_CHOICES, default='OPERATOR')
    is_active = models.BooleanField(default=True)

    class Meta:
        verbose_name = "Officer / Agent"
        verbose_name_plural = "Officers / Agents"
        unique_together = ('sso_id', 'center')

    def __str__(self):
        return f"{self.officer_name} ({self.sso_id}) - {self.get_role_display()}"


class Slot(models.Model):
    """
    Time-based procurement slot with dual capacity limits (max_farmers, max_weight).
    """
    STATUS_CHOICES = [
        ('OPEN', 'Open'),
        ('FULL', 'Full'),
        ('COMPLETED', 'Completed'),
        ('CANCELLED', 'Cancelled'),
        ('DELAYED', 'Delayed'),
    ]

    center = models.ForeignKey(Center, on_delete=models.CASCADE, related_name='slots')
    crop = models.ForeignKey(Crop, on_delete=models.CASCADE, related_name='slots')
    date = models.DateField(db_index=True)
    start_time = models.TimeField()
    end_time = models.TimeField()
    max_farmers = models.PositiveIntegerField(default=10)
    max_weight = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('500.00'))
    booked_farmers = models.PositiveIntegerField(default=0)
    booked_weight = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='OPEN', db_index=True)
    delay_minutes = models.PositiveIntegerField(default=0)
    delay_reason = models.TextField(blank=True)
    created_by = models.ForeignKey(Officer, on_delete=models.SET_NULL, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Procurement Slot"
        verbose_name_plural = "Procurement Slots"
        ordering = ['date', 'start_time']
        indexes = [
            models.Index(fields=['center', 'crop', 'date', 'status'], name='msp_slot_lookup_idx'),
            models.Index(fields=['date', 'status'], name='msp_slot_date_status_idx'),
        ]

    def __str__(self):
        return f"{self.center.name} | {self.crop.name} | {self.date} {self.start_time.strftime('%H:%M')}-{self.end_time.strftime('%H:%M')} ({self.status})"

    @property
    def remaining_farmers(self):
        return max(0, self.max_farmers - self.booked_farmers)

    @property
    def remaining_weight(self):
        return max(Decimal('0.00'), self.max_weight - self.booked_weight)

    @property
    def is_full(self):
        return self.remaining_farmers <= 0 or self.remaining_weight <= Decimal('0.00')


class Booking(models.Model):
    """
    State-machine booking entity for produce delivery slots.
    """
    STATUS_CHOICES = [
        ('AVAILABLE_SLOT', 'Available Slot'),
        ('HELD', 'Held'),
        ('CONFIRMED', 'Confirmed'),
        ('CHECKED_IN', 'Checked In'),
        ('VERIFICATION', 'In Verification'),
        ('ACCEPTED', 'Accepted'),
        ('PROCURED', 'Procured'),
        ('PAYMENT_PENDING', 'Payment Pending'),
        ('PAID', 'Paid'),
        # Exceptions:
        ('CANCELLED', 'Cancelled'),
        ('EXPIRED', 'Expired'),
        ('REJECTED', 'Rejected'),
        ('DELAYED', 'Delayed'),
        ('RESCHEDULED', 'Rescheduled'),
    ]

    reference_id = models.CharField(max_length=35, unique=True, db_index=True)
    farmer = models.ForeignKey(Farmer, on_delete=models.CASCADE, related_name='bookings')
    representative = models.ForeignKey(
        Farmer,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='representative_bookings'
    )
    crop = models.ForeignKey(Crop, on_delete=models.CASCADE, related_name='bookings')
    slot = models.ForeignKey(Slot, on_delete=models.CASCADE, related_name='bookings')
    declared_weight = models.DecimalField(max_digits=8, decimal_places=2)
    accepted_weight = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    status = models.CharField(max_length=25, choices=STATUS_CHOICES, default='HELD', db_index=True)
    held_until = models.DateTimeField(null=True, blank=True)
    idempotency_key = models.CharField(max_length=100, unique=True, null=True, blank=True, db_index=True)
    qr_token = models.TextField(blank=True)
    token_expires_at = models.DateTimeField(null=True, blank=True)
    checked_in_at = models.DateTimeField(null=True, blank=True)
    confirmed_at = models.DateTimeField(null=True, blank=True)
    rejection_reason = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Booking"
        verbose_name_plural = "Bookings"
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['farmer', 'status'], name='msp_book_farmer_status_idx'),
            models.Index(fields=['slot', 'status', 'held_until'], name='msp_book_slot_held_idx'),
            models.Index(fields=['farmer', 'crop', 'status'], name='msp_book_quota_idx'),
        ]

    def __str__(self):
        return f"{self.reference_id} - {self.farmer.full_name} ({self.crop.name}: {self.declared_weight} Q) [{self.status}]"


class Verification(models.Model):
    """
    Verification step performed by quality/document verification officers.
    """
    STAGE_CHOICES = [
        ('DOCUMENT', 'Document Verification'),
        ('PHYSICAL_QUALITY', 'Physical Quality Verification'),
    ]
    DECISION_CHOICES = [
        ('APPROVED', 'Approved'),
        ('REJECTED', 'Rejected'),
    ]

    booking = models.OneToOneField(Booking, on_delete=models.CASCADE, related_name='verification')
    worker = models.ForeignKey(Officer, on_delete=models.SET_NULL, null=True, blank=True)
    stage = models.CharField(max_length=30, choices=STAGE_CHOICES, default='PHYSICAL_QUALITY')
    decision = models.CharField(max_length=20, choices=DECISION_CHOICES)
    rejection_reason = models.TextField(blank=True)
    provisional_weight = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    timestamp = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Verification"
        verbose_name_plural = "Verifications"

    def __str__(self):
        return f"Verification for {self.booking.reference_id}: {self.decision}"


class Procurement(models.Model):
    """
    Completed procurement event recorded by center operator.
    """
    booking = models.OneToOneField(Booking, on_delete=models.CASCADE, related_name='procurement')
    operator = models.ForeignKey(Officer, on_delete=models.SET_NULL, null=True, blank=True)
    declared_weight = models.DecimalField(max_digits=8, decimal_places=2)
    accepted_weight = models.DecimalField(max_digits=8, decimal_places=2)
    rate_per_quintal = models.DecimalField(max_digits=8, decimal_places=2)
    total_amount = models.DecimalField(max_digits=12, decimal_places=2)
    timestamp = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Procurement Record"
        verbose_name_plural = "Procurement Records"

    def __str__(self):
        return f"Procurement {self.booking.reference_id} - Rs. {self.total_amount}"


class Payment(models.Model):
    """
    Status mirror of external DBT / Government Payment Gateway.
    """
    STATUS_CHOICES = [
        ('PENDING', 'Pending'),
        ('INITIATED', 'Initiated'),
        ('PROCESSING', 'Processing'),
        ('SUCCESSFUL', 'Successful'),
        ('FAILED', 'Failed'),
    ]

    procurement = models.OneToOneField(Procurement, on_delete=models.CASCADE, related_name='payment')
    dbt_reference = models.CharField(max_length=60, unique=True, db_index=True)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='PENDING')
    expected_completion_time = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Payment Status"
        verbose_name_plural = "Payment Statuses"

    def __str__(self):
        return f"Payment {self.dbt_reference} - {self.status} (Rs. {self.amount})"


class Notification(models.Model):
    """
    Internal notification queue item for SMS, WhatsApp, and Push adapters.
    """
    CHANNEL_CHOICES = [
        ('SMS', 'SMS'),
        ('WHATSAPP', 'WhatsApp'),
        ('PUSH', 'Push Notification'),
    ]
    EVENT_CHOICES = [
        ('PROCUREMENT_STARTED', 'Procurement Started'),
        ('DAY_BEFORE_REMINDER', 'Day Before Reminder'),
        ('ONE_HOUR_REMINDER', 'One Hour Reminder'),
        ('CENTER_DELAYED', 'Center Delayed'),
        ('SLOT_RESCHEDULED', 'Slot Rescheduled'),
        ('PAYMENT_UPDATED', 'Payment Updated'),
        ('BOOKING_CONFIRMED', 'Booking Confirmed'),
    ]
    STATUS_CHOICES = [
        ('QUEUED', 'Queued'),
        ('SENT', 'Sent'),
        ('DELIVERED', 'Delivered'),
        ('FAILED', 'Failed'),
    ]

    recipient_mobile = models.CharField(max_length=20)
    channel = models.CharField(max_length=20, choices=CHANNEL_CHOICES, default='SMS')
    event_type = models.CharField(max_length=50, choices=EVENT_CHOICES)
    payload = models.JSONField(default=dict)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='QUEUED')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Notification"
        verbose_name_plural = "Notifications"
        ordering = ['-created_at']

    def __str__(self):
        return f"[{self.channel}] {self.event_type} to {self.recipient_mobile} ({self.status})"


class AuditLog(models.Model):
    """
    Immutable audit log for all critical state mutations.
    """
    actor_type = models.CharField(max_length=30)  # FARMER, AGENT, ADMIN, SYSTEM
    actor_id = models.CharField(max_length=100)
    action = models.CharField(max_length=60)
    entity_type = models.CharField(max_length=60)
    entity_id = models.CharField(max_length=100)
    before_state = models.JSONField(null=True, blank=True)
    after_state = models.JSONField(null=True, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    timestamp = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Audit Log"
        verbose_name_plural = "Audit Logs"
        ordering = ['-timestamp']

    def __str__(self):
        return f"[{self.timestamp.strftime('%Y-%m-%d %H:%M')}] {self.actor_type}:{self.actor_id} -> {self.action} on {self.entity_type}#{self.entity_id}"


class EligibilityManualReview(models.Model):
    """
    Manual review queue for farmers with missing or unverified land records.
    """
    STATUS_CHOICES = [
        ('PENDING', 'Pending Review'),
        ('APPROVED', 'Approved'),
        ('REJECTED', 'Rejected'),
    ]

    farmer = models.ForeignKey(Farmer, on_delete=models.CASCADE, related_name='manual_reviews')
    crop = models.ForeignKey(Crop, on_delete=models.SET_NULL, null=True, blank=True)
    reason = models.CharField(max_length=100, default='MISSING_LAND_RECORD')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='PENDING', db_index=True)
    admin_notes = models.TextField(blank=True)
    reviewed_by = models.ForeignKey(Officer, on_delete=models.SET_NULL, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Eligibility Manual Review"
        verbose_name_plural = "Eligibility Manual Reviews"
        ordering = ['-created_at']

    def __str__(self):
        return f"Manual Review for {self.farmer.farmer_id} ({self.status})"
