"""Shared entity helpers for Vegvesen Vehicle Lookup."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry, ConfigSubentry
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo

from .const import CONF_LOOKUP_DEVICE, DOMAIN, SUBENTRY_TYPE_VEHICLE


def build_device_info(entry_id: str) -> DeviceInfo:
    """Return the service device that groups all entities of an entry."""
    return DeviceInfo(
        identifiers={(DOMAIN, entry_id)},
        name="Vegvesen Vehicle Lookup",
        manufacturer="Statens vegvesen",
        model="Kjøretøydata API",
        entry_type=DeviceEntryType.SERVICE,
    )


def lookup_device_enabled(entry: ConfigEntry) -> bool:
    """Return whether the manual lookup device is shown for this entry.

    Without an explicit option it is shown only while no vehicles are added.
    """
    if (value := entry.options.get(CONF_LOOKUP_DEVICE)) is not None:
        return value
    return not any(
        sub.subentry_type == SUBENTRY_TYPE_VEHICLE for sub in entry.subentries.values()
    )


def vehicle_unique_prefix(entry: ConfigEntry, subentry: ConfigSubentry) -> str:
    """Return the unique-ID prefix for the entities of one vehicle subentry."""
    return f"{entry.entry_id}_{subentry.subentry_id}"


def build_vehicle_device_info(
    entry: ConfigEntry, subentry: ConfigSubentry
) -> DeviceInfo:
    """Return the device for one tracked vehicle (a vehicle subentry)."""
    return DeviceInfo(
        identifiers={(DOMAIN, vehicle_unique_prefix(entry, subentry))},
        name=subentry.title,
        manufacturer="Statens vegvesen",
        model="Kjøretøy",
        entry_type=DeviceEntryType.SERVICE,
    )
