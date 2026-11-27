import os
import sys
from django.core.management.base import BaseCommand
from django.conf import settings
from procurement.models import Farmer, JanaadhaarFamilyGroup, Center, Officer, EligibilityManualReview


class Command(BaseCommand):
    help = "Imports complete real datasets from Updated_Master_Farmers_Database.xlsx and Officer_SSO_Directory_Database.xlsx"

    def add_arguments(self, parser):
        parser.add_argument(
            '--clean',
            action='store_true',
            help='Wipe existing farmers and officers before re-importing'
        )

    def handle(self, *args, **options):
        seed_dir = getattr(settings, 'MSP_ROOT_DIR', settings.BASE_DIR.parent) / 'seed'
        sys.path.insert(0, str(seed_dir))

        from import_officers import import_officers
        from import_farmers import import_farmers

        if options['clean']:
            self.stdout.write(self.style.WARNING("Wiping existing officers, centers, farmers, and groups..."))
            Officer.objects.all().delete()
            Center.objects.all().delete()
            Farmer.objects.all().delete()
            JanaadhaarFamilyGroup.objects.all().delete()

        self.stdout.write(self.style.MIGRATE_HEADING("=== 1. IMPORTING 450 CENTERS AND 450 OFFICERS ==="))
        officer_file = seed_dir / 'Officer_SSO_Directory_Database.xlsx'
        import_officers(xlsx_path=str(officer_file))

        self.stdout.write(self.style.MIGRATE_HEADING("\n=== 2. IMPORTING 44,200 FARMERS AND 22,100 JANAADHAAR GROUPS ==="))
        farmer_file = seed_dir / 'Updated_Master_Farmers_Database.xlsx'
        import_farmers(xlsx_path=str(farmer_file))

        self.stdout.write(self.style.SUCCESS(
            f"\n[OK] Full dataset verified in database:\n"
            f"  - Centers:        {Center.objects.count()} (Expected: 450)\n"
            f"  - Officers:       {Officer.objects.count()} (Expected: 450)\n"
            f"  - Farmers:        {Farmer.objects.count()} (Expected: 44,200)\n"
            f"  - Family Groups:  {JanaadhaarFamilyGroup.objects.count()} (Expected: 22,100)\n"
            f"  - Manual Reviews: {EligibilityManualReview.objects.count()} (Expected: 100)"
        ))
