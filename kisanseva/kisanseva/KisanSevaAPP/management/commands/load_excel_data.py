import hashlib
import os
import openpyxl
from django.core.management.base import BaseCommand
from django.conf import settings
from django.db import transaction
from KisanSevaAPP.models import GSSCenter, Farmer, DistributorAgent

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


def deterministic_coords(seed_text: str, branch: str = '', spread: float = 0.0008):
    base_lat, base_lon = BRANCH_COORDINATES.get((branch or '').strip(), DEFAULT_COORDINATE)
    h = int(hashlib.md5(seed_text.encode('utf-8')).hexdigest()[:6], 16)
    off_lat = ((h % 100) - 50) * spread
    off_lon = (((h // 100) % 100) - 50) * spread
    return round(base_lat + off_lat, 6), round(base_lon + off_lon, 6)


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
            lat, lon = deterministic_coords(name, branch, spread=0.0009)
            new_centers.append(GSSCenter(
                name=name,
                branch=branch,
                total_stock=stock,
                cumulative_stock=stock,
                latitude=lat,
                longitude=lon,
                city=branch or 'Jaipur',
            ))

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
            center_obj = center_map.get(gss_name)
            f_lat, f_lon = deterministic_coords(
                fid,
                center_obj.branch if center_obj else '',
                spread=0.0005,
            )
            if center_obj and center_obj.latitude and center_obj.longitude:
                h_f = int(hashlib.md5(fid.encode('utf-8')).hexdigest()[:4], 16)
                f_lat = round(center_obj.latitude + ((h_f % 40) - 20) * 0.0006, 6)
                f_lon = round(center_obj.longitude + (((h_f // 40) % 40) - 20) * 0.0006, 6)
            new_farmers.append(Farmer(
                farmer_id=fid,
                name=name,
                gender=gender,
                land_area=land_area,
                gss_center=center_obj,
                latitude=f_lat,
                longitude=f_lon,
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
