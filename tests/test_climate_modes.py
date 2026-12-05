from unittest.mock import AsyncMock, MagicMock

import pytest
from homeassistant.components.climate import HVACMode

from custom_components.electrolux_ac.climate import ElectroluxClimate

DEFAULT = [HVACMode.OFF, HVACMode.COOL, HVACMode.DRY, HVACMode.FAN_ONLY]


def make(capabilities, states=None):
    appliance = MagicMock()
    appliance.capabilities = capabilities
    appliance._states = states or {}
    appliance.execute_command = AsyncMock()
    return ElectroluxClimate(appliance)


def modes(*names):
    return {"mode": {"values": {n: {} for n in names}}}


@pytest.mark.parametrize("capabilities,expected", [
    (modes("COOL", "DRY", "FANONLY", "HEAT"), DEFAULT + [HVACMode.HEAT]),
    (modes("COOL", "DRY", "FANONLY"), DEFAULT),
    (modes("heat", "Cool"), [HVACMode.OFF, HVACMode.COOL, HVACMode.HEAT]),
    (modes("OFF", "AUTO", "COOL"), [HVACMode.OFF, HVACMode.COOL]),
    ({}, DEFAULT),
    ({"mode": {"values": {}}}, DEFAULT),
    (modes("AUTO"), DEFAULT),
])
def test_hvac_modes_follow_capabilities(capabilities, expected):
    assert make(capabilities).hvac_modes == expected


def test_heat_state_is_reported():
    climate = make({}, {"applianceState": "RUNNING", "mode": "HEAT"})
    assert climate.hvac_mode == HVACMode.HEAT


def test_switched_off_unit_in_heat_mode_is_off():
    climate = make({}, {"applianceState": "OFF", "mode": "HEAT"})
    assert climate.hvac_mode == HVACMode.OFF


async def test_set_heat_turns_on_then_sends_heat():
    climate = make(modes("HEAT"))
    climate.async_write_ha_state = MagicMock()
    await climate.async_set_hvac_mode(HVACMode.HEAT)
    assert [c.args for c in climate._appliance.execute_command.call_args_list] == [
        ("executeCommand", "ON"), ("mode", "HEAT")]


@pytest.mark.parametrize("reported,expected", [
    ("DRY", HVACMode.DRY),
    ("FANONLY", HVACMode.FAN_ONLY),
    ("fanonly", HVACMode.FAN_ONLY),
    ("AUTO", HVACMode.OFF),
])
def test_running_mode_is_reported(reported, expected):
    climate = make({}, {"applianceState": "RUNNING", "mode": reported})
    assert climate.hvac_mode == expected


@pytest.mark.parametrize("hvac_mode,command", [
    (HVACMode.COOL, "COOL"),
    (HVACMode.DRY, "DRY"),
    (HVACMode.FAN_ONLY, "FANONLY"),
])
async def test_set_mode_turns_on_then_sends_appliance_name(hvac_mode, command):
    climate = make({})
    climate.async_write_ha_state = MagicMock()
    await climate.async_set_hvac_mode(hvac_mode)
    assert [c.args for c in climate._appliance.execute_command.call_args_list] == [
        ("executeCommand", "ON"), ("mode", command)]
