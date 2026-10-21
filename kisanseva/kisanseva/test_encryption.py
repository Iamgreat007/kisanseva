import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'kisanseva.settings')
django.setup()

from KisanSevaAPP.models import Farmer

farmer = Farmer.objects.first()
if not farmer:
    print("No farmers found.")
else:
    name_field = farmer.name
    print("Type of farmer.name:", type(name_field))
    print("Is it LazyDecryptedString?", name_field.__class__.__name__)
    print("Underlying encrypted_value:", repr(getattr(name_field, 'encrypted_value', None)))
    print("Underlying _decrypted_value (BEFORE access):", repr(getattr(name_field, '_decrypted_value', None)))
    
    # Accessing it
    decrypted_str = str(name_field)
    
    print("String representation:", decrypted_str)
    print("Underlying _decrypted_value (AFTER access):", repr(getattr(name_field, '_decrypted_value', None)))
