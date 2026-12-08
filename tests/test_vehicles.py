"""Tests for tracked vehicles (config subentries)."""

from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.config_entries import ConfigSubentryData
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.vegvesen_vehicle_lookup.api import (
    VegvesenConnectionError,
    VegvesenNotFoundError,
)
from custom_components.vegvesen_vehicle_lookup.const import (
    CONF_API_KEY,
    CONF_LOOKUP_DEVICE,
    CONF_NAME,
    CONF_REGNR,
    DOMAIN,
    SERVICE_LOOKUP,
    SUBENTRY_TYPE_VEHICLE,
)

API = "custom_components.vegvesen_vehicle_lookup.api.VegvesenApi.async_lookup"


def _vehicle(regnr: str) -> dict:
    return {
        "kjoretoyId": {"kjennemerke": f"{regnr[:2]} {regnr[2:]}"},
        "periodiskKjoretoyKontroll": {"kontrollfrist": "2028-05-13"},
    }


async def _lookup(regnr: str) -> dict:
    return _vehicle(regnr)


@pytest.fixture
def entry(hass) -> MockConfigEntry:
    """An API-key entry with two vehicles."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={CONF_API_KEY: "secret"},
        subentries_data=[
            ConfigSubentryData(
                subentry_type=SUBENTRY_TYPE_VEHICLE,
                title="Bil",
                unique_id="EN44897",
                data={CONF_REGNR: "EN44897", CONF_NAME: "Bil"},
            ),
            ConfigSubentryData(
                subentry_type=SUBENTRY_TYPE_VEHICLE,
                title="SX 14079",
                unique_id="SX14079",
                data={CONF_REGNR: "SX14079"},
            ),
        ],
    )
    entry.add_to_hass(hass)
    return entry


async def test_each_vehicle_gets_its_own_device(hass, entry) -> None:
    """Every vehicle subentry is looked up and gets its own device and sensors."""
    with patch(API, new=AsyncMock(side_effect=_lookup)) as lookup:
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    assert {c.args[0] for c in lookup.await_args_list} == {"EN44897", "SX14079"}
    assert hass.states.get("sensor.bil_registration_number").state == "EN 44897"
    assert hass.states.get("sensor.sx_14079_registration_number").state == "SX 14079"
    assert hass.states.get("sensor.bil_next_inspection_date").state == "2028-05-13"

    dev_reg = dr.async_get(hass)
    ent_reg = er.async_get(hass)
    sub_ids = {s.unique_id: s.subentry_id for s in entry.subentries.values()}
    bil = ent_reg.async_get("sensor.bil_registration_number")
    assert bil.config_subentry_id == sub_ids["EN44897"]
    device = dev_reg.async_get(bil.device_id)
    assert device.name == "Bil"
    assert hass.states.get("button.bil_lookup_now")


async def test_failing_vehicle_does_not_block_others(hass, entry) -> None:
    """A vehicle whose lookup fails stays unavailable; the entry still loads."""

    async def lookup(regnr: str) -> dict:
        if regnr == "SX14079":
            raise VegvesenConnectionError("boom")
        return _vehicle(regnr)

    with patch(API, new=AsyncMock(side_effect=lookup)):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    assert hass.states.get("sensor.bil_registration_number").state == "EN 44897"
    assert hass.states.get("sensor.sx_14079_registration_number").state == "unavailable"
    assert hass.states.get("sensor.sx_14079_last_lookup_status").state == (
        "connection_error"
    )


async def test_refresh_button(hass, entry) -> None:
    """The per-vehicle button looks that vehicle up again."""
    with patch(API, new=AsyncMock(side_effect=_lookup)) as lookup:
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        lookup.reset_mock()
        await hass.services.async_call(
            "button", "press", {"entity_id": "button.bil_lookup_now"}, blocking=True
        )
        await hass.async_block_till_done()
    lookup.assert_awaited_once_with("EN44897")


async def _start_vehicle_flow(hass, entry):
    return await hass.config_entries.subentries.async_init(
        (entry.entry_id, SUBENTRY_TYPE_VEHICLE), context={"source": "user"}
    )


async def test_add_vehicle_flow(hass) -> None:
    """Adding a vehicle normalizes the plate and reloads the entry."""
    entry = MockConfigEntry(domain=DOMAIN, data={CONF_API_KEY: "secret"})
    entry.add_to_hass(hass)
    with patch(API, new=AsyncMock(side_effect=_lookup)):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

        result = await _start_vehicle_flow(hass, entry)
        assert result["type"] is FlowResultType.FORM
        result = await hass.config_entries.subentries.async_configure(
            result["flow_id"], {CONF_REGNR: "sx 14079", CONF_NAME: " Bobil "}
        )
        await hass.async_block_till_done()

    assert result["type"] is FlowResultType.CREATE_ENTRY
    sub = next(iter(entry.subentries.values()))
    assert sub.unique_id == "SX14079"
    assert sub.title == "Bobil"
    assert sub.data == {CONF_REGNR: "SX14079", CONF_NAME: "Bobil"}
    assert hass.states.get("sensor.bobil_registration_number").state == "SX 14079"


async def test_add_vehicle_flow_errors(hass, entry) -> None:
    """Invalid, unknown and duplicate plates are rejected."""
    with patch(API, new=AsyncMock(side_effect=_lookup)):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    result = await _start_vehicle_flow(hass, entry)
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], {CONF_REGNR: "123"}
    )
    assert result["errors"] == {CONF_REGNR: "invalid_regnr"}

    with patch(API, new=AsyncMock(side_effect=VegvesenNotFoundError("x"))):
        result = await hass.config_entries.subentries.async_configure(
            result["flow_id"], {CONF_REGNR: "AB12345"}
        )
    assert result["errors"] == {CONF_REGNR: "not_found"}

    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], {CONF_REGNR: "EN 44897"}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_remove_vehicle(hass, entry) -> None:
    """Removing a vehicle removes its device and entities."""
    with patch(API, new=AsyncMock(side_effect=_lookup)):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        bil_id = next(
            s.subentry_id for s in entry.subentries.values() if s.title == "Bil"
        )
        assert hass.config_entries.async_remove_subentry(entry, bil_id)
        await hass.async_block_till_done()

    assert er.async_get(hass).async_get("sensor.bil_registration_number") is None
    assert hass.states.get("sensor.sx_14079_registration_number").state == "SX 14079"


async def test_lookup_device_hidden_when_vehicles_exist(hass, entry) -> None:
    """With vehicles and no explicit option, the manual lookup device is removed."""
    dev_reg = dr.async_get(hass)
    # A lookup device left over from before vehicles were added
    dev_reg.async_get_or_create(
        config_entry_id=entry.entry_id, identifiers={(DOMAIN, entry.entry_id)}
    )
    with patch(API, new=AsyncMock(side_effect=_lookup)):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    assert not [
        d
        for d in dr.async_entries_for_config_entry(dev_reg, entry.entry_id)
        if (DOMAIN, entry.entry_id) in d.identifiers
    ]
    assert not hass.states.async_entity_ids("text")
    assert hass.states.get("sensor.bil_registration_number").state == "EN 44897"

    with pytest.raises(ServiceValidationError) as err:
        await hass.services.async_call(
            DOMAIN, SERVICE_LOOKUP, {"regnr": "AB12345"}, blocking=True
        )
    assert err.value.translation_key == "lookup_disabled"


async def test_lookup_device_option_keeps_it(hass, entry) -> None:
    """The option turns the manual lookup device on next to the vehicles."""
    hass.config_entries.async_update_entry(entry, options={CONF_LOOKUP_DEVICE: True})
    with patch(API, new=AsyncMock(side_effect=_lookup)):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    assert hass.states.get("text.vegvesen_vehicle_lookup_vehicle_registration_number")
    assert hass.states.get("sensor.bil_registration_number")
