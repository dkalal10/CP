from io import StringIO

from django.contrib import admin
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from .admin import DeviceAdmin
from .models import Device


class DeviceModelAdminTests(TestCase):
	def setUp(self):
		self.device = Device.objects.create(
			device_id='RTR-001', device_name='Core Router', device_type=Device.DeviceType.ROUTER,
			ip_address='192.168.10.1', location='Chennai',
		)

	def test_default_and_readable_string(self):
		self.assertEqual(self.device.status, Device.Status.ONLINE)
		self.assertEqual(str(self.device), 'RTR-001 - Core Router')
		self.assertIsNotNone(self.device.created_at)

	def test_device_id_is_unique(self):
		with self.assertRaises(IntegrityError), transaction.atomic():
			Device.objects.create(
				device_id='RTR-001', device_name='Duplicate', device_type=Device.DeviceType.SERVER,
				ip_address='192.168.10.2', location='Mumbai',
			)

	def test_invalid_ip_is_rejected_by_model_validation(self):
		self.device.ip_address = 'invalid'
		with self.assertRaises(ValidationError):
			self.device.full_clean()

	def test_admin_registration_and_crud_links(self):
		self.assertIsInstance(admin.site._registry[Device], DeviceAdmin)
		user = get_user_model().objects.create_superuser(username='admin-test', email='')
		self.client.force_login(user)
		self.assertEqual(self.client.get(reverse('admin:devices_device_changelist')).status_code, 200)
		self.assertEqual(self.client.get(reverse('admin:devices_device_add')).status_code, 200)
		self.assertEqual(self.client.get(reverse('admin:devices_device_change', args=[self.device.pk])).status_code, 200)

	def test_admin_search_filter_and_add(self):
		user = get_user_model().objects.create_superuser(username='admin-search', email='')
		self.client.force_login(user)
		url = reverse('admin:devices_device_changelist')
		self.assertContains(self.client.get(url, {'q': 'Core'}), 'Core Router')
		self.assertNotContains(self.client.get(url, {'status__exact': 'Offline'}), 'Core Router')
		self.assertNotContains(self.client.get(url, {'device_type__exact': 'Switch'}), 'Core Router')
		response = self.client.post(reverse('admin:devices_device_add'), {
			'device_id': 'SW-TEST', 'device_name': 'Test Switch', 'device_type': 'Switch',
			'ip_address': '10.0.0.8', 'status': 'Offline', 'location': 'Mumbai',
		})
		self.assertEqual(response.status_code, 302)
		self.assertTrue(Device.objects.filter(device_id='SW-TEST', status='Offline').exists())
		created = Device.objects.get(device_id='SW-TEST')
		response = self.client.post(reverse('admin:devices_device_change', args=[created.pk]), {
			'device_id': 'SW-TEST', 'device_name': 'Updated Switch', 'device_type': 'Switch',
			'ip_address': '10.0.0.8', 'status': 'Online', 'location': 'Mumbai',
		})
		self.assertEqual(response.status_code, 302)
		created.refresh_from_db()
		self.assertEqual(created.device_name, 'Updated Switch')
		response = self.client.post(reverse('admin:devices_device_delete', args=[created.pk]), {'post': 'yes'})
		self.assertEqual(response.status_code, 302)
		self.assertFalse(Device.objects.filter(pk=created.pk).exists())


class DashboardInventoryTests(TestCase):
	def setUp(self):
		Device.objects.create(device_id='RTR-1', device_name='Core Router', device_type='Router', ip_address='10.1.1.1', status='Online', location='Chennai')
		Device.objects.create(device_id='SW-2', device_name='Access Switch', device_type='Switch', ip_address='10.2.2.2', status='Offline', location='Mumbai')
		Device.objects.create(device_id='SRV-3', device_name='App Server', device_type='Server', ip_address='10.3.3.3', status='Online', location='Chennai')

	def test_dashboard_totals_and_add_link(self):
		response = self.client.get(reverse('devices:dashboard'))
		self.assertEqual(response.context['totals'], {'total': 3, 'online': 2, 'offline': 1, 'locations': 2})
		self.assertContains(response, reverse('admin:devices_device_add'))
		self.assertContains(response, 'Core Router')

	def test_inventory_and_search_fields(self):
		url = reverse('devices:device_list')
		self.assertEqual(len(self.client.get(url).context['devices']), 3)
		for search in ('core', 'RTR-1', '10.1.1.1', 'chennai'):
			with self.subTest(search=search):
				self.assertIn('RTR-1', [device.device_id for device in self.client.get(url, {'search': search}).context['devices']])

	def test_combined_filters_and_empty_state(self):
		url = reverse('devices:device_list')
		response = self.client.get(url, {'device_type': 'Switch', 'status': 'Offline', 'search': 'mumbai'})
		self.assertEqual([device.device_id for device in response.context['devices']], ['SW-2'])
		self.assertContains(response, 'value="mumbai"')
		response = self.client.get(url, {'device_type': 'Router', 'status': 'Offline'})
		self.assertContains(response, 'No devices found')

	def test_empty_database(self):
		Device.objects.all().delete()
		response = self.client.get(reverse('devices:dashboard'))
		self.assertEqual(response.context['totals'], {'total': 0, 'online': 0, 'offline': 0, 'locations': 0})
		self.assertContains(response, 'No devices registered')
		self.assertContains(self.client.get(reverse('devices:device_list')), 'The inventory is empty.')


class SeedDevicesTests(TestCase):
	def test_seed_counts_and_repeatability(self):
		first, second = StringIO(), StringIO()
		call_command('seed_devices', stdout=first)
		call_command('seed_devices', stdout=second)
		self.assertIn('Created: 15; existing: 0; current total: 15', first.getvalue())
		self.assertIn('Created: 0; existing: 15; current total: 15', second.getvalue())
		self.assertEqual(Device.objects.filter(status='Online').count(), 11)
		self.assertEqual(Device.objects.filter(status='Offline').count(), 4)
		self.assertEqual(Device.objects.values('location').distinct().count(), 5)
		for device_type in Device.DeviceType.values:
			self.assertEqual(Device.objects.filter(device_type=device_type).count(), 5)
		self.assertEqual(Device.objects.filter(location='Chennai').count(), 3)
		self.assertEqual(Device.objects.filter(device_name__icontains='router').count(), 5)

	def test_seed_preserves_existing_device_with_matching_id(self):
		Device.objects.create(device_id='RTR-801', device_name='Learner device', device_type='Server',
							  ip_address='192.168.9.9', status='Offline', location='Learner location')
		output = StringIO()
		call_command('seed_devices', stdout=output)
		self.assertIn('Created: 14; existing: 1; current total: 15', output.getvalue())
		device = Device.objects.get(device_id='RTR-801')
		self.assertEqual((device.device_name, device.device_type, device.ip_address, device.status, device.location),
						 ('Learner device', 'Server', '192.168.9.9', 'Offline', 'Learner location'))
