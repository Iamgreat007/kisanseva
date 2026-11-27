import os
import sys
import hashlib
from decimal import Decimal
import openpyxl

# Add parent directory and kisanseva_backend to sys.path
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BACKEND_DIR = os.path.join(BASE_DIR, 'kisanseva_backend')
sys.path.insert(0, BACKEND_DIR)
sys.path.insert(0, BASE_DIR)

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'kisanseva_backend.settings')

import django
django.setup()

from procurement.models import Crop, Center, Officer

# Centroid coordinates for the 21 Rajasthan branches (Jaipur region)
BRANCH_COORDINATES = {
    'Bagru': (26.8145, 75.5458),
    'Bassi': (26.8331, 76.0428),
    'Chaksu': (26.6022, 75.9525),
    'Chomu': (27.1728, 75.7222),
    'Dudu': (26.6806, 75.2347),
    'Govindgarh': (27.2882, 75.6667),
    'Harmara': (26.9944, 75.7656),
    'J. Ramgarh': (27.0267, 76.0125),
    'Jalsu': (27.1350, 75.6880),
    'Jhotwara': (26.9482, 75.7511),
    'Kishanpole': (26.9200, 75.8200),
    'Kotkhawda': (26.5412, 76.0350),
    'Kotputli': (27.7037, 76.2014),
    'Paota': (27.5367, 76.1044),
    'Phagi': (26.5794, 75.5714),
    'Renwal': (27.1611, 75.3614),
    'Sambhar': (26.9103, 75.1925),
    'Sanganer': (26.8042, 75.7725),
    'Shahpura': (27.3872, 75.9614),
    'Tunga': (26.7900, 76.1500),
    'Viratnagar': (27.4300, 76.1800),
}
DEFAULT_COORDINATE = (26.9124, 75.7873)


def get_center_coords(center_name, branch_name):
    base_lat, base_lng = BRANCH_COORDINATES.get(branch_name, DEFAULT_COORDINATE)
    # Generate reproducible subtle deterministic offset for each PACS
    h = int(hashlib.md5(center_name.encode('utf-8')).hexdigest()[:6], 16)
    offset_lat = ((h % 100) - 50) * 0.0008
    offset_lng = (((h // 100) % 100) - 50) * 0.0008
    return round(base_lat + offset_lat, 6), round(base_lng + offset_lng, 6)


def seed_crops():
    print("Seeding Unified Crop Catalog...")
    crops_data = [
        {
            'crop_code': 'WHEAT',
            'name': 'Wheat',
            'name_hi': 'गेहूं',
            'department_agency': 'Department of Food & Civil Supplies (DFCS)',
            'season': 'Rabi',
            'unit': 'Quintal',
            'yield_multiplier_per_bigha': Decimal('3.50'),
            'family_max_cap': Decimal('150.00'),
            'msp_rate': Decimal('2275.00'),
            'is_in_season': True,
        },
        {
            'crop_code': 'MUSTARD',
            'name': 'Mustard',
            'name_hi': 'सरसों',
            'department_agency': 'Cooperative Oilseeds Federation (TILAM SANGH)',
            'season': 'Rabi',
            'unit': 'Quintal',
            'yield_multiplier_per_bigha': Decimal('2.20'),
            'family_max_cap': Decimal('100.00'),
            'msp_rate': Decimal('5650.00'),
            'is_in_season': True,
        },
        {
            'crop_code': 'BAJRA',
            'name': 'Bajra (Pearl Millet)',
            'name_hi': 'बाजरा',
            'department_agency': 'Rajasthan State Agricultural Marketing Board (RSAMB)',
            'season': 'Kharif',
            'unit': 'Quintal',
            'yield_multiplier_per_bigha': Decimal('3.00'),
            'family_max_cap': Decimal('120.00'),
            'msp_rate': Decimal('2500.00'),
            'is_in_season': False,
        },
        {
            'crop_code': 'GRAM',
            'name': 'Gram (Chana)',
            'name_hi': 'चना',
            'department_agency': 'Department of Food & Civil Supplies (DFCS)',
            'season': 'Rabi',
            'unit': 'Quintal',
            'yield_multiplier_per_bigha': Decimal('2.00'),
            'family_max_cap': Decimal('90.00'),
            'msp_rate': Decimal('5440.00'),
            'is_in_season': True,
        },
        {
            'crop_code': 'COTTON',
            'name': 'Cotton',
            'name_hi': 'कपास',
            'department_agency': 'Rajasthan Cotton Cooperative Marketing Federation',
            'season': 'Kharif',
            'unit': 'Quintal',
            'yield_multiplier_per_bigha': Decimal('2.50'),
            'family_max_cap': Decimal('100.00'),
            'msp_rate': Decimal('7020.00'),
            'is_in_season': False,
        },
    ]

    crops = {}
    for c_data in crops_data:
        crop, created = Crop.objects.update_or_create(
            crop_code=c_data['crop_code'],
            defaults=c_data
        )
        crops[crop.crop_code] = crop
        status = "Created" if created else "Updated"
        print(f"  {status} crop: {crop.name} ({crop.department_agency})")
    return crops


def import_officers(xlsx_path=None):
    if xlsx_path is None:
        xlsx_path = os.path.join(os.path.dirname(__file__), 'Officer_SSO_Directory_Database.xlsx')

    if not os.path.exists(xlsx_path):
        raise FileNotFoundError(f"Officer xlsx not found at {xlsx_path}")

    crops = seed_crops()
    all_crops = list(crops.values())

    print(f"\nOpening {xlsx_path}...")
    wb = openpyxl.load_workbook(xlsx_path, read_only=True)
    sheet = wb['Officer Database']

    centers_dict = {}
    officer_records = []

    for i, row in enumerate(sheet.iter_rows(values_only=True)):
        if i == 0:
            continue  # header: SSO ID, Officer Name, Distribution Center (PACS), Branch Name, Mobile No.

        sso_id = str(row[0]).strip() if row[0] else None
        officer_name = str(row[1]).strip() if row[1] else ''
        pacs_name = str(row[2]).strip() if row[2] else ''
        branch_name = str(row[3]).strip() if row[3] else ''
        mobile_no = str(row[4]).strip() if row[4] else ''

        if not pacs_name:
            continue

        if pacs_name not in centers_dict:
            idx = len(centers_dict) + 1
            lat, lng = get_center_coords(pacs_name, branch_name)
            clean_pacs = "".join(c for c in pacs_name if c.isalnum()).upper()[:10]
            center_code = f"PACS-{clean_pacs}-{idx:03d}"
            centers_dict[pacs_name] = {
                'center_code': center_code,
                'name': pacs_name,
                'branch_name': branch_name,
                'latitude': lat,
                'longitude': lng,
                'address': f"{pacs_name} Primary Agricultural Credit Society (PACS), {branch_name} Branch, Rajasthan",
                'is_active': True,
            }

        officer_records.append({
            'sso_id': sso_id,
            'officer_name': officer_name,
            'pacs_name': pacs_name,
            'mobile_no': mobile_no,
        })

    wb.close()
    print(f"Parsed {len(centers_dict)} distinct PACS centers and {len(officer_records)} officers.")

    # 1. Bulk-insert Centers & crop links (fast over remote Neon Postgres)
    print("Populating Centers into database...")
    existing_centers = {c.name: c for c in Center.objects.all()}
    new_centers = [
        Center(
            center_code=c_data['center_code'],
            name=c_data['name'],
            branch_name=c_data['branch_name'],
            latitude=c_data['latitude'],
            longitude=c_data['longitude'],
            address=c_data['address'],
            is_active=True,
        )
        for pacs_name, c_data in centers_dict.items()
        if pacs_name not in existing_centers
    ]
    if new_centers:
        Center.objects.bulk_create(new_centers, batch_size=500, ignore_conflicts=True)

    created_centers = {c.name: c for c in Center.objects.all()}
    through_model = Center.crops.through
    crop_links = [
        through_model(center_id=c.id, crop_id=crop.id)
        for c in created_centers.values()
        for crop in all_crops
    ]
    if crop_links:
        through_model.objects.bulk_create(crop_links, batch_size=1000, ignore_conflicts=True)

    # 2. Bulk-insert Officers with full Center Manager operational authority
    print("Populating Officers into database...")
    existing_officers = set(Officer.objects.values_list('sso_id', 'center_id'))
    new_officers = []
    for o in officer_records:
        center_obj = created_centers.get(o['pacs_name'])
        key = (o['sso_id'], center_obj.id if center_obj else None)
        if key in existing_officers:
            continue
        existing_officers.add(key)
        new_officers.append(Officer(
            sso_id=o['sso_id'],
            center=center_obj,
            officer_name=o['officer_name'],
            mobile_no=o['mobile_no'],
            role='CENTER_MANAGER',
            is_active=True,
        ))
    if new_officers:
        Officer.objects.bulk_create(new_officers, batch_size=500, ignore_conflicts=True)

    final_centers = Center.objects.count()
    final_officers = Officer.objects.count()
    print("\n" + "=" * 60)
    print("OFFICER & CENTER IMPORT COMPLETE")
    print(f"Source File: {os.path.basename(xlsx_path)} (450 rows)")
    print(f"Total Centers in DB:  {final_centers} (Expected: 450)")
    print(f"Total Officers in DB: {final_officers} (Expected: 450)")
    print("=" * 60)


if __name__ == '__main__':
    import_officers()
