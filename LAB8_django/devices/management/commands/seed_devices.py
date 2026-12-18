from django.core.management.base import BaseCommand
from django.db import transaction

from devices.models import Device


DEMO_DEVICES = (
    ('RTR-801', 'Chennai Core Router', 'Router', '10.8.1.1', 'Online', 'Chennai'),
    ('RTR-802', 'Bengaluru Edge Router', 'Router', '10.8.2.1', 'Online', 'Bengaluru'),
    ('RTR-803', 'Hyderabad Branch Router', 'Router', '10.8.3.1', 'Offline', 'Hyderabad'),
    ('RTR-804', 'Coimbatore Edge Router', 'Router', '10.8.4.1', 'Online', 'Coimbatore'),
    ('RTR-805', 'Mumbai Core Router', 'Router', '10.8.5.1', 'Online', 'Mumbai'),
    ('SW-801', 'Chennai Access Switch', 'Switch', '10.8.1.2', 'Online', 'Chennai'),
    ('SW-802', 'Bengaluru Floor Switch', 'Switch', '10.8.2.2', 'Offline', 'Bengaluru'),
    ('SW-803', 'Hyderabad Access Switch', 'Switch', '10.8.3.2', 'Online', 'Hyderabad'),
    ('SW-804', 'Coimbatore Floor Switch', 'Switch', '10.8.4.2', 'Online', 'Coimbatore'),
    ('SW-805', 'Mumbai Distribution Switch', 'Switch', '10.8.5.2', 'Offline', 'Mumbai'),
    ('SRV-801', 'Chennai Application Server', 'Server', '10.8.1.3', 'Online', 'Chennai'),
    ('SRV-802', 'Bengaluru Database Server', 'Server', '10.8.2.3', 'Online', 'Bengaluru'),
    ('SRV-803', 'Hyderabad Backup Server', 'Server', '10.8.3.3', 'Online', 'Hyderabad'),
    ('SRV-804', 'Coimbatore File Server', 'Server', '10.8.4.3', 'Offline', 'Coimbatore'),
    ('SRV-805', 'Mumbai Monitoring Server', 'Server', '10.8.5.3', 'Online', 'Mumbai'),
)


class Command(BaseCommand):
    help = 'Create missing NetPulse demo devices without changing existing records.'

    @transaction.atomic
    def handle(self, *args, **options):
        created_count = 0
        for device_id, name, device_type, ip_address, status, location in DEMO_DEVICES:
            _, created = Device.objects.get_or_create(
                device_id=device_id,
                defaults={
                    'device_name': name, 'device_type': device_type, 'ip_address': ip_address,
                    'status': status, 'location': location,
                },
            )
            created_count += int(created)
        self.stdout.write(
            f'Created: {created_count}; existing: {len(DEMO_DEVICES) - created_count}; '
            f'current total: {Device.objects.count()}'
        )