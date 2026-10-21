import os
import re

phrases = [
    'Create Slot', 'Cancel', 'Start Time', 'End Time', 'Date',
    'Max Farmers Allowed', 'Bags to Allocate', 'Verify QR',
    'Reference ID', 'Agent Dashboard', 'Center:', 'Total Physical Stock',
    'Avail. to Allocate', 'Total Center Revenue', 'Create New Slot',
    'Verify QR / Reference ID', 'Upcoming Slots', 'Historical Slots',
    'Pending Late Notices', 'All Bookings', 'bags unbooked',
    'bags distributed', 'Farmers:', 'collected /', 'booked', 'Approve', 'Reject', 'Pending', 'Completed', 'Farmer:', 'Booking Ref:', 'Bags:'
]

for root, _, files in os.walk('KisanSevaAPP/templates'):
    for f in files:
        if f.endswith('.html'):
            filepath = os.path.join(root, f)
            with open(filepath, 'r', encoding='utf-8') as file:
                content = file.read()
            
            if '{% load i18n %}' not in content and '{% extends' in content:
                content = content.replace('{% extends "base.html" %}', '{% extends "base.html" %}\n{% load i18n %}')
                
            for p in phrases:
                # Basic string replacement for exact matches that are not already wrapped.
                content = re.sub(rf'(?<!{{% trans ")(?<!{{% trans \'){p}(?! %}})(?![a-zA-Z])', f'{{% trans "{p}" %}}', content)
                
            with open(filepath, 'w', encoding='utf-8') as file:
                file.write(content)
print('Done!')
