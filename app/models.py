"""Pydantic models for NetPulse requests and responses."""

import ipaddress
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


DeviceType = Literal["router", "switch", "server"]
DeviceStatus = Literal["online", "offline"]


class DeviceCreate(BaseModel):
    """Validated input used to register a network device."""

    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "device_id": "RTR-101",
                    "name": "Branch Router",
                    "device_type": "router",
                    "ip_address": "192.168.10.1",
                    "status": "online",
                }
            ]
        }
    )

    device_id: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=200)
    device_type: DeviceType
    ip_address: str
    status: DeviceStatus = "online"

    @field_validator("device_id", "name", mode="before")
    @classmethod
    def strip_device_text(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @field_validator("ip_address")
    @classmethod
    def validate_ipv4_address(cls, value: str) -> str:
        """Accept IPv4 only and keep the standard normalized string form."""
        try:
            address = ipaddress.ip_address(value)
        except ValueError as error:
            raise ValueError("ip_address must be a valid IPv4 address") from error

        # ip_address() accepts IPv6 too, so check the parsed address family explicitly.
        if not isinstance(address, ipaddress.IPv4Address):
            raise ValueError("ip_address must be an IPv4 address")
        return str(address)


class DeviceResponse(BaseModel):
    """Public representation of a registered device."""

    device_id: str
    name: str
    device_type: DeviceType
    ip_address: str
    status: DeviceStatus


class DeviceSummary(BaseModel):
    """Counts and unique types of registered devices."""

    total_devices: int
    online_count: int
    offline_count: int
    device_types: list[DeviceType]


class StatusUpdate(BaseModel):
    """Validated input for changing only a device's status."""

    model_config = ConfigDict(
        json_schema_extra={"examples": [{"status": "offline"}]}
    )

    status: DeviceStatus


class AlertResponse(BaseModel):
    """An alert created after a device goes offline."""

    device_id: str
    message: str
    timestamp: datetime


class DeviceTypeAnalytics(BaseModel):
    device_type: str
    total: int
    online: int
    offline: int


class DeviceAlertCount(BaseModel):
    device_id: str
    name: str
    alert_count: int


class LatestDeviceAlert(BaseModel):
    id: int
    device_id: str
    name: str
    message: str
    timestamp: datetime


class DeviceAnalytics(BaseModel):
    total_devices: int
    online_devices: int
    offline_devices: int
    by_type: list[DeviceTypeAnalytics]
    by_status: dict[str, int]
    total_alerts: int
    alerts_per_device: list[DeviceAlertCount]
    repeated_alert_devices: list[DeviceAlertCount]
    latest_alerts: list[LatestDeviceAlert]