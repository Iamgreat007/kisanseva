import os
import openpyxl
from django.core.management.base import BaseCommand
from django.conf import settings
from django.db import transaction
from KisanSevaAPP.models import GSSCenter, Farmer, DistributorAgent


def _read_sheet_rows(filepath, header_row_1based=1, sheet_name=None):
    wb = openpyxl.load_workbook(filepath, read_only=True, data_only=True)
    ws = wb[sheet_name] if (sheet_name and sheet_name in wb.sheetnames) else wb.active
    rows_iter = ws.iter_rows(values_only=True)
    headers = None
    for idx, row in enumerate(rows_iter, start=1):
        if idx == header_row_1based:
            headers = [str(c).strip() if c is not None else '' for c in row]
            break
    if not headers:
        wb.close()
        return []
    result = []
    for row in rows_iter:
        if not any(row):
            continue
        result.append({headers[i]: (row[i] if i < len(row) else None) for i in range(len(headers))})
    wb.close()
    return result


class Command(BaseCommand):
    help = 'Load data from Excel databases into SQL (fast batched bulk_create for remote Postgres/Neon)'

    def handle(self, *args, **kwargs):
        base_dir = os.environ.get('KISANSEVA_DATA_DIR')
        if not base_dir or not os.path.exists(base_dir):
            candidate_dirs = [
                os.path.abspath(os.path.join(settings.BASE_DIR, '..', '..')),
                os.path.abspath(os.path.join(settings.BASE_DIR, '..')),
                os.path.abspath(settings.BASE_DIR),
                os.getcwd(),
            ]
            for candidate in candidate_dirs:
                if os.path.exists(os.path.join(candidate, 'GSS_Branch_Bag_Inventory_v2.xlsx')):
                    base_dir = candidate
                    break

        if not base_dir:
            base_dir = os.path.abspath(os.path.join(settings.BASE_DIR, '..', '..'))

        gss_file = os.path.join(base_dir, 'GSS_Branch_Bag_Inventory_v2.xlsx')
        farmers_file = os.path.join(base_dir, 'Master_Farmers_Shifted_Database.xlsx')
        sso_file = os.path.join(base_dir, 'Officer_SSO_Directory_Database-v2.xlsx')

        # 1. GSS Centers (batched)
        self.stdout.write("Loading GSS Centers...")
        existing_centers = {c.name: c for c in GSSCenter.objects.all()}
        new_centers = []
        seen_names = set(existing_centers.keys())
        for row in _read_sheet_rows(gss_file, header_row_1based=5):
            raw_name = row.get('GSS Name')
            if raw_name is None or str(raw_name).strip() == '':
                continue
            name = str(raw_name).strip()
            if name in seen_names:
                continue
            seen_names.add(name)
            branch = str(row.get('Branch Name') or '').strip()
            raw_stock = row.get('Stock Available (Bags)') or 0
            try:
                stock = int(float(raw_stock))
            except (TypeError, ValueError):
                stock = 0
            new_centers.append(GSSCenter(name=name, branch=branch, total_stock=stock, cumulative_stock=stock))

        if new_centers:
            with transaction.atomic():
                GSSCenter.objects.bulk_create(new_centers, batch_size=500, ignore_conflicts=True)
        center_map = {c.name: c for c in GSSCenter.objects.all()}
        self.stdout.write(f"  GSS Centers ready: {len(center_map)}")

        # 2. Farmers (batched — zero pandas required, fast over remote Neon Postgres!)
        self.stdout.write("Loading Farmers...")
        existing_fids = {str(fid) for fid in Farmer.objects.values_list('farmer_id', flat=True)}
        new_farmers = []
        for row in _read_sheet_rows(farmers_file, header_row_1based=5):
            raw_fid = row.get('Farmer ID')
            if raw_fid is None or str(raw_fid).strip() == '':
                continue
            fid = str(int(raw_fid)) if isinstance(raw_fid, (int, float)) else str(raw_fid).strip()
            if fid in existing_fids:
                continue
            existing_fids.add(fid)
            name = str(row.get('Full Name') or '').strip()
            gender = str(row.get('Gender') or 'Other').strip()
            raw_land = row.get('Land Records (Bigha)') or 0.0
            try:
                land_area = float(raw_land)
            except (TypeError, ValueError):
                land_area = 0.0
            gss_name = str(row.get('Assigned GSS Area') or '').strip()
            new_farmers.append(Farmer(
                farmer_id=fid,
                name=name,
                gender=gender,
                land_area=land_area,
                gss_center=center_map.get(gss_name),
            ))

        if new_farmers:
            with transaction.atomic():
                Farmer.objects.bulk_create(new_farmers, batch_size=500, ignore_conflicts=True)
        self.stdout.write(f"  FasalSetu Farmers ready: {Farmer.objects.count()}")

        # 3. Distributor Agents (batched)
        self.stdout.write("Loading Distributor Agents...")
        existing_ssos = {str(s) for s in DistributorAgent.objects.values_list('ssoid', flat=True)}
        new_agents = []
        for row in _read_sheet_rows(sso_file, header_row_1based=1, sheet_name='Officer Database'):
            raw_sso = row.get('SSO ID')
            if raw_sso is None or str(raw_sso).strip() == '':
                continue
            ssoid = str(raw_sso).strip()
            if ssoid in existing_ssos:
                continue
            existing_ssos.add(ssoid)
            name = str(row.get('Officer Name') or '').strip()
            gss_name = str(row.get('Distribution Center Area') or '').strip()
            new_agents.append(DistributorAgent(
                ssoid=ssoid,
                name=name,
                phone_number='9618641345',
                gss_center=center_map.get(gss_name),
            ))

        if new_agents:
            with transaction.atomic():
                DistributorAgent.objects.bulk_create(new_agents, batch_size=500, ignore_conflicts=True)
        self.stdout.write(f"  Distributor Agents ready: {DistributorAgent.objects.count()}")

        self.stdout.write(self.style.SUCCESS('Successfully loaded all excel data!'))
