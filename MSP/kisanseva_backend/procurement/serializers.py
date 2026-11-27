from rest_framework import serializers
from procurement.models import (
    JanaadhaarFamilyGroup, Farmer, RepresentativeLink, Crop, Center, Officer,
    Slot, Booking, Verification, Procurement, Payment, Notification, AuditLog,
    EligibilityManualReview
)


class JanaadhaarFamilyGroupSerializer(serializers.ModelSerializer):
    members_count = serializers.IntegerField(source='total_members', read_only=True)

    class Meta:
        model = JanaadhaarFamilyGroup
        fields = ['id', 'janaadhaar_no', 'created_at', 'members_count']


class FarmerMiniSerializer(serializers.ModelSerializer):
    class Meta:
        model = Farmer
        fields = ['id', 'farmer_id', 'full_name', 'gender', 'mobile_no', 'assigned_gss_area', 'branch_area', 'land_bigha']


class FarmerSerializer(serializers.ModelSerializer):
    family_group = JanaadhaarFamilyGroupSerializer(read_only=True)
    has_valid_land_record = serializers.BooleanField(read_only=True)

    class Meta:
        model = Farmer
        fields = [
            'id', 'farmer_id', 'full_name', 'gender', 'mobile_no',
            'assigned_gss_area', 'branch_area', 'land_bigha',
            'is_active', 'family_group', 'has_valid_land_record', 'created_at'
        ]


class RepresentativeLinkSerializer(serializers.ModelSerializer):
    responsible_farmer = FarmerMiniSerializer(read_only=True)
    linked_farmer = FarmerMiniSerializer(read_only=True)

    class Meta:
        model = RepresentativeLink
        fields = ['id', 'responsible_farmer', 'linked_farmer', 'status', 'linked_at', 'unlinked_at']


class CropSerializer(serializers.ModelSerializer):
    class Meta:
        model = Crop
        fields = [
            'id', 'crop_code', 'name', 'name_hi', 'department_agency',
            'season', 'unit', 'yield_multiplier_per_bigha', 'family_max_cap',
            'msp_rate', 'is_in_season'
        ]


class CenterSerializer(serializers.ModelSerializer):
    crops = CropSerializer(many=True, read_only=True)

    class Meta:
        model = Center
        fields = [
            'id', 'center_code', 'name', 'branch_name',
            'latitude', 'longitude', 'address', 'is_active', 'crops'
        ]


class OfficerSerializer(serializers.ModelSerializer):
    center_name = serializers.CharField(source='center.name', read_only=True)
    center_id = serializers.IntegerField(source='center.id', read_only=True)

    class Meta:
        model = Officer
        fields = [
            'id', 'sso_id', 'officer_name', 'mobile_no',
            'center_id', 'center_name', 'role', 'is_active'
        ]


class SlotSerializer(serializers.ModelSerializer):
    center_name = serializers.CharField(source='center.name', read_only=True)
    crop_name = serializers.CharField(source='crop.name', read_only=True)
    remaining_farmers = serializers.IntegerField(read_only=True)
    remaining_weight = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True)
    is_full = serializers.BooleanField(read_only=True)

    class Meta:
        model = Slot
        fields = [
            'id', 'center', 'center_name', 'crop', 'crop_name',
            'date', 'start_time', 'end_time', 'max_farmers', 'max_weight',
            'booked_farmers', 'booked_weight', 'remaining_farmers', 'remaining_weight',
            'status', 'delay_minutes', 'delay_reason', 'is_full', 'created_at'
        ]


class VerificationSerializer(serializers.ModelSerializer):
    worker_name = serializers.CharField(source='worker.officer_name', read_only=True)

    class Meta:
        model = Verification
        fields = [
            'id', 'stage', 'decision', 'rejection_reason',
            'provisional_weight', 'worker_name', 'timestamp'
        ]


class ProcurementSerializer(serializers.ModelSerializer):
    operator_name = serializers.CharField(source='operator.officer_name', read_only=True)

    class Meta:
        model = Procurement
        fields = [
            'id', 'declared_weight', 'accepted_weight', 'rate_per_quintal',
            'total_amount', 'operator_name', 'timestamp'
        ]


class PaymentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Payment
        fields = [
            'id', 'dbt_reference', 'amount', 'status',
            'expected_completion_time', 'updated_at'
        ]


class BookingSerializer(serializers.ModelSerializer):
    farmer = FarmerMiniSerializer(read_only=True)
    crop_name = serializers.CharField(source='crop.name', read_only=True)
    crop_unit = serializers.CharField(source='crop.unit', read_only=True)
    center_name = serializers.CharField(source='slot.center.name', read_only=True)
    center_address = serializers.CharField(source='slot.center.address', read_only=True)
    slot_date = serializers.DateField(source='slot.date', read_only=True)
    slot_start = serializers.TimeField(source='slot.start_time', read_only=True)
    slot_end = serializers.TimeField(source='slot.end_time', read_only=True)
    verification = VerificationSerializer(read_only=True)
    procurement = ProcurementSerializer(read_only=True)
    payment = serializers.SerializerMethodField()

    class Meta:
        model = Booking
        fields = [
            'id', 'reference_id', 'farmer', 'crop_name', 'crop_unit',
            'center_name', 'center_address', 'slot_date', 'slot_start', 'slot_end',
            'declared_weight', 'accepted_weight', 'status', 'held_until',
            'qr_token', 'token_expires_at', 'checked_in_at', 'confirmed_at',
            'rejection_reason', 'verification', 'procurement', 'payment', 'created_at'
        ]

    def get_payment(self, obj):
        if hasattr(obj, 'procurement') and hasattr(obj.procurement, 'payment'):
            return PaymentSerializer(obj.procurement.payment).data
        return None


class AuditLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = AuditLog
        fields = '__all__'


class EligibilityManualReviewSerializer(serializers.ModelSerializer):
    farmer_id = serializers.CharField(source='farmer.farmer_id', read_only=True)
    farmer_name = serializers.CharField(source='farmer.full_name', read_only=True)
    crop_name = serializers.CharField(source='crop.name', read_only=True, default='')

    class Meta:
        model = EligibilityManualReview
        fields = [
            'id', 'farmer_id', 'farmer_name', 'crop_name',
            'reason', 'status', 'admin_notes', 'created_at', 'updated_at'
        ]
