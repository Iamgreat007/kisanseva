import os
import sys
import time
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

from django.db import transaction
from procurement.models import JanaadhaarFamilyGroup, Farmer, EligibilityManualReview


def import_farmers(xlsx_path=None, limit=None):
    if xlsx_path is None:
        xlsx_path = os.path.join(os.path.dirname(__file__), 'Updated_Master_Farmers_Database.xlsx')

    if not os.path.exists(xlsx_path):
        raise FileNotFoundError(f"Farmers xlsx not found at {xlsx_path}")

    start_time = time.time()
    print(f"Opening {xlsx_path} (this is a large file, ~44,200 rows)...")
    wb = openpyxl.load_workbook(xlsx_path, read_only=True)
    sheet = wb['Farmers Database']

    janaadhaar_set = set()
    raw_rows = []

    for i, row in enumerate(sheet.iter_rows(values_only=True)):
        if i == 0:
            continue  # header
        if limit and i > limit:
            break

        farmer_id = str(row[1]).strip() if row[1] else None
        janaadhaar_no = str(row[2]).strip() if row[2] else None
        full_name = str(row[3]).strip() if row[3] else ''
        gender = str(row[4]).strip() if row[4] else 'Male'
        land_bigha = Decimal(str(row[5])) if row[5] is not None else Decimal('0.00')
        assigned_gss_area = str(row[6]).strip() if row[6] else None
        branch_area = str(row[7]).strip() if row[7] else None

        if not farmer_id or not janaadhaar_no:
            continue

        janaadhaar_set.add(janaadhaar_no)
        raw_rows.append((farmer_id, janaadhaar_no, full_name, gender, land_bigha, assigned_gss_area, branch_area))

    wb.close()
    read_elapsed = time.time() - start_time
    print(f"Read {len(raw_rows)} farmer rows and {len(janaadhaar_set)} unique Janaadhaar IDs in {read_elapsed:.2f}s.")

    # 1. Bulk insert JanaadhaarFamilyGroup
    print("Bulk creating JanaadhaarFamilyGroups...")
    existing_groups = set(JanaadhaarFamilyGroup.objects.values_list('janaadhaar_no', flat=True))
    new_groups = [
        JanaadhaarFamilyGroup(janaadhaar_no=j_no)
        for j_no in janaadhaar_set
        if j_no not in existing_groups
    ]
    if new_groups:
        JanaadhaarFamilyGroup.objects.bulk_create(new_groups, batch_size=2000)
    print(f"Total JanaadhaarFamilyGroups in DB: {JanaadhaarFamilyGroup.objects.count()}")

    # Build group lookup dict
    group_map = {g.janaadhaar_no: g.id for g in JanaadhaarFamilyGroup.objects.all()}

    # 2. Bulk insert Farmers
    print("Preparing Farmer records for batch ingestion...")
    existing_farmer_ids = set(Farmer.objects.values_list('farmer_id', flat=True))
    farmer_objs = []
    manual_review_records = []

    for farmer_id, j_no, full_name, gender, land_bigha, gss, branch in raw_rows:
        if farmer_id in existing_farmer_ids:
            continue

        # Format deterministic 10-digit mobile number starting with 98
        # e.g. Farmer ID 99990000001 -> +91 9800000001
        last_8 = farmer_id[-8:]
        mobile_no = f"+9198{last_8}"

        group_id = group_map.get(j_no)
        f_obj = Farmer(
            farmer_id=farmer_id,
            family_group_id=group_id,
            full_name=full_name,
            gender=gender,
            mobile_no=mobile_no,
            assigned_gss_area=gss,
            branch_area=branch,
            land_bigha=land_bigha,
            is_active=True
        )
        farmer_objs.append(f_obj)

        # Flag for manual review if GSS / branch or land is missing
        if not gss or not branch or land_bigha <= Decimal('0.00'):
            manual_review_records.append((farmer_id, "Missing Assigned GSS / Branch Area in Master Farmers Database"))

    print(f"Bulk inserting {len(farmer_objs)} new Farmers in batches of 2,000...")
    batch_size = 2000
    for b_idx in range(0, len(farmer_objs), batch_size):
        chunk = farmer_objs[b_idx:b_idx + batch_size]
        Farmer.objects.bulk_create(chunk, batch_size=batch_size)
        print(f"  Inserted batch {b_idx + len(chunk)} / {len(farmer_objs)}")

    # 3. Queue Manual Reviews for incomplete farmers
    if manual_review_records:
        print(f"Enqueuing {len(manual_review_records)} farmers for Master Admin manual review queue...")
        flagged_farmers = Farmer.objects.filter(farmer_id__in=[r[0] for r in manual_review_records])
        review_objs = [
            EligibilityManualReview(
                farmer=f,
                reason="MISSING_GSS_OR_LAND_RECORD",
                status="PENDING",
                admin_notes="Assigned GSS Area / Branch Area was missing from the authoritative Master Farmers seed."
            )
            for f in flagged_farmers
        ]
        EligibilityManualReview.objects.bulk_create(review_objs, batch_size=1000)

    total_time = time.time() - start_time
    final_farmers = Farmer.objects.count()
    final_groups = JanaadhaarFamilyGroup.objects.count()
    final_reviews = EligibilityManualReview.objects.count()
    print("\n" + "=" * 60)
    print("FARMER & JANAADHAAR IMPORT COMPLETE")
    print(f"Source File: {os.path.basename(xlsx_path)} (44,200 rows)")
    print(f"Total Farmers in DB:       {final_farmers} (Expected: 44,200)")
    print(f"Total Family Groups in DB: {final_groups} (Expected: 22,100)")
    print(f"Farmers in Manual Review:  {final_reviews} (Expected: 100)")
    print(f"Total Execution Time:      {total_time:.2f}s")
    print("=" * 60)


if __name__ == '__main__':
    import_farmers()
