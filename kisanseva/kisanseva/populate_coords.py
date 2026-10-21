import os
import django
import random

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'kisanseva.settings')
django.setup()

from KisanSevaAPP.models import Farmer, GSSCenter

# Jaipur approximate bounding box
MIN_LAT = 26.7
MAX_LAT = 27.1
MIN_LON = 75.5
MAX_LON = 76.0

def random_coord():
    lat = random.uniform(MIN_LAT, MAX_LAT)
    lon = random.uniform(MIN_LON, MAX_LON)
    return lat, lon

def run():
    print("Populating GSSCenters...")
    for center in GSSCenter.objects.all():
        lat, lon = random_coord()
        center.latitude = lat
        center.longitude = lon
        center.save()
        
    print("Populating Farmers...")
    for farmer in Farmer.objects.all():
        lat, lon = random_coord()
        farmer.latitude = lat
        farmer.longitude = lon
        farmer.save()
        
    print("Done!")

if __name__ == '__main__':
    run()
