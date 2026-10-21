import os
import django
import json
import urllib.request
import time

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "kisanseva.settings")
django.setup()

from KisanSevaAPP.models import GSSCenter

def populate_cities():
    centers = GSSCenter.objects.filter(latitude__isnull=False, longitude__isnull=False)
    for center in centers:
        if center.city and center.city != 'Hyderabad':
            # Skip if already populated with something other than default
            continue
            
        print(f"Fetching city for {center.name} ({center.latitude}, {center.longitude})...")
        try:
            url = f"https://nominatim.openstreetmap.org/reverse?format=json&lat={center.latitude}&lon={center.longitude}&zoom=10"
            req = urllib.request.Request(url, headers={'User-Agent': 'KisanSeva-App/1.0'})
            with urllib.request.urlopen(req) as response:
                data = json.loads(response.read().decode())
                address = data.get('address', {})
                city = address.get('city') or address.get('town') or address.get('village') or address.get('county') or address.get('state_district')
                
                if city:
                    center.city = city
                    center.save()
                    print(f"  -> Found city: {city}")
                else:
                    print("  -> Could not resolve city.")
        except Exception as e:
            print(f"  -> Error: {e}")
            
        time.sleep(1) # Nominatim policy requires 1 sec delay between requests

if __name__ == "__main__":
    populate_cities()
    print("Done!")
