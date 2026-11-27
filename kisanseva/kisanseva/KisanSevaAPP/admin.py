from django.contrib import admin
from .models import GSSCenter, Farmer, DistributorAgent, Slot, Booking, UreaBag, BlacklistedDevice

admin.site.register(GSSCenter)
admin.site.register(Farmer)
admin.site.register(DistributorAgent)
admin.site.register(Slot)
admin.site.register(Booking)
admin.site.register(UreaBag)
admin.site.register(BlacklistedDevice)
