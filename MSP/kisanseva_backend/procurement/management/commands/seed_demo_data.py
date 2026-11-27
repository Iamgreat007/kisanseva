import os
import sys
from django.core.management.base import BaseCommand
from django.conf import settings


class Command(BaseCommand):
    help = "Deliberately seeds demo slots, bookings, verifications, and payments (Disabled by default)"

    def add_arguments(self, parser):
        parser.add_argument(
            '--confirm',
            action='store_true',
            help='Explicit confirmation required to seed demo transactions into the database'
        )

    def handle(self, *args, **options):
        if not options['confirm']:
            self.stdout.write(self.style.WARNING("\n" + "=" * 60))
            self.stdout.write(self.style.WARNING("DEMO SEED DISABLED BY DEFAULT (§2 Requirement)"))
            self.stdout.write("This command creates sample demo slots, bookings, and payments.")
            self.stdout.write("To deliberately seed this sample operational data, run:")
            self.stdout.write(self.style.SUCCESS("    python manage.py seed_demo_data --confirm"))
            self.stdout.write(self.style.WARNING("=" * 60 + "\n"))
            return

        seed_dir = getattr(settings, 'MSP_ROOT_DIR', settings.BASE_DIR.parent) / 'seed'
        sys.path.insert(0, str(seed_dir))

        from seed_demo_data import seed_demo_data
        self.stdout.write(self.style.MIGRATE_HEADING("Seeding demo slots, bookings, and transactions..."))
        seed_demo_data()
        self.stdout.write(self.style.SUCCESS("[OK] Demo seed data populated successfully."))
