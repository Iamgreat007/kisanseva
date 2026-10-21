import os
import pandas as pd
from django.core.management.base import BaseCommand
from django.conf import settings
from KisanSevaAPP.models import GSSCenter, Farmer, DistributorAgent

class Command(BaseCommand):
    help = 'Load data from Excel databases into SQL'

    def handle(self, *args, **kwargs):
        # Resolve data directory: environment variable -> repository root candidates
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

        self.stdout.write("Loading GSS Centers...")
        gss_df = pd.read_excel(gss_file, header=4)
        for _, row in gss_df.iterrows():
            name = row.get('GSS Name')
            if pd.isna(name): continue
            branch = row.get('Branch Name', '')
            stock = row.get('Stock Available (Bags)', 0)
            if pd.isna(stock): stock = 0
            
            GSSCenter.objects.update_or_create(
                name=str(name).strip(),
                defaults={
                    'branch': str(branch).strip(),
                    'total_stock': int(stock)
                }
            )

        self.stdout.write("Loading Farmers...")
        farmers_df = pd.read_excel(farmers_file, header=4)
        for _, row in farmers_df.iterrows():
            farmer_id = row.get('Farmer ID')
            if pd.isna(farmer_id): continue
            name = row.get('Full Name', '')
            gender = row.get('Gender', 'Other')
            land_area = row.get('Land Records (Bigha)', 0)
            gss_name = str(row.get('Assigned GSS Area', '')).strip()

            gss = GSSCenter.objects.filter(name=gss_name).first()

            Farmer.objects.update_or_create(
                farmer_id=str(int(farmer_id)) if isinstance(farmer_id, float) else str(farmer_id).strip(),
                defaults={
                    'name': str(name).strip(),
                    'gender': str(gender).strip(),
                    'land_area': float(land_area) if not pd.isna(land_area) else 0.0,
                    'gss_center': gss
                }
            )

        self.stdout.write("Loading Distributor Agents...")
        sso_df = pd.read_excel(sso_file, sheet_name='Officer Database')
        for _, row in sso_df.iterrows():
            ssoid = row.get('SSO ID')
            if pd.isna(ssoid): continue
            name = row.get('Officer Name', '')
            gss_name = str(row.get('Distribution Center Area', '')).strip()
            
            gss = GSSCenter.objects.filter(name=gss_name).first()

            DistributorAgent.objects.update_or_create(
                ssoid=str(ssoid).strip(),
                defaults={
                    'name': str(name).strip(),
                    'phone_number': '9618641345', # Default mock phone
                    'gss_center': gss
                }
            )

        self.stdout.write(self.style.SUCCESS('Successfully loaded all excel data!'))
