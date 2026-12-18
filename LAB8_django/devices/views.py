from django.db.models import Count, Q
from django.shortcuts import render

from .models import Device


def dashboard(request):
	totals = Device.objects.aggregate(
		total=Count('pk'),
		online=Count('pk', filter=Q(status=Device.Status.ONLINE)),
		offline=Count('pk', filter=Q(status=Device.Status.OFFLINE)),
		locations=Count('location', distinct=True, filter=~Q(location='')),
	)
	return render(request, 'devices/dashboard.html', {
		'totals': totals,
		'recent_devices': Device.objects.order_by('-created_at', '-pk')[:5],
	})


def device_list(request):
	search = request.GET.get('search', '').strip()
	device_type = request.GET.get('device_type', '').strip()
	status = request.GET.get('status', '').strip()
	devices = Device.objects.order_by('device_id')
	if search:
		devices = devices.filter(
			Q(device_name__icontains=search) | Q(device_id__icontains=search)
			| Q(ip_address__icontains=search) | Q(location__icontains=search)
		)
	if device_type:
		devices = devices.filter(device_type=device_type)
	if status:
		devices = devices.filter(status=status)
	return render(request, 'devices/device_list.html', {
		'devices': devices,
		'search': search,
		'selected_type': device_type,
		'selected_status': status,
		'device_types': Device.DeviceType.choices,
		'statuses': Device.Status.choices,
	})
