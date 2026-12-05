"""Platform for sensor integration."""
from __future__ import annotations

from homeassistant.components.climate import (
  FAN_AUTO,
  FAN_HIGH,
  FAN_LOW,
  FAN_MEDIUM,
  PRESET_NONE,
  PRESET_SLEEP,
  SWING_OFF,
  SWING_VERTICAL,
  ClimateEntity,
  ClimateEntityFeature,
  HVACMode,
)

from homeassistant.const import ATTR_TEMPERATURE, PRECISION_WHOLE

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.device_registry import DeviceInfo

from .const import (
  DOMAIN,
  TARGET_TEMPERATURE_STEP
)
from .util import temperature_unit, unit_suffix

import logging

SWING_MODES = [SWING_OFF, SWING_VERTICAL]

# The appliance's mode names (lowercased), in the order they are offered.
APPLIANCE_MODES = {
  'cool': HVACMode.COOL,
  'dry': HVACMode.DRY,
  'fanonly': HVACMode.FAN_ONLY,
  'heat': HVACMode.HEAT,
}
DEFAULT_HVAC_MODES = [HVACMode.OFF, HVACMode.COOL, HVACMode.DRY, HVACMode.FAN_ONLY]

_LOGGER = logging.getLogger(__name__)

async def async_setup_entry(
  hass: HomeAssistant,
  config_entry: ConfigEntry,
  async_add_entities: AddEntitiesCallback,
) -> None:
  hub = hass.data[DOMAIN][config_entry.entry_id]

  new_devices = []
  for appliance in hub.appliances:
    try:
      await appliance.wait_for_state()
    except Exception:
      _LOGGER.warning("Skipping appliance %s — state not ready", appliance.appliance_id)
      continue
    if (appliance.appliance_info.get("deviceType") or '').upper() == "PORTABLE_AIR_CONDITIONER":
      new_devices.append(ElectroluxClimate(appliance))
  if new_devices:
    async_add_entities(new_devices)

class ElectroluxClimate(ClimateEntity):
  _attr_should_poll = False

  _attr_precision = PRECISION_WHOLE
  _attr_supported_features = (
    ClimateEntityFeature.TARGET_TEMPERATURE
    | ClimateEntityFeature.FAN_MODE
    | ClimateEntityFeature.SWING_MODE
    | ClimateEntityFeature.PRESET_MODE
    | ClimateEntityFeature.TURN_ON
    | ClimateEntityFeature.TURN_OFF
  )
  _attr_preset_modes = [PRESET_NONE, PRESET_SLEEP]
  _attr_target_temperature_step = TARGET_TEMPERATURE_STEP
  _attr_fan_modes = [FAN_AUTO, FAN_LOW, FAN_MEDIUM, FAN_HIGH]
  _attr_swing_modes = SWING_MODES
  _attr_name = None
  _enable_turn_on_off_backwards_compatibility = False

  def __init__(self, appliance) -> None:
    """Initialize the sensor."""
    self._appliance = appliance

    self._attr_unique_id = f"{self._appliance.appliance_id}"

    self._attr_name = self._appliance.name

    self._attr_unit_of_measurement = temperature_unit(self._appliance._states)

  async def async_added_to_hass(self) -> None:
    """Run when this Entity has been added to HA."""
    self._appliance.register_callback(self.async_write_ha_state)

  async def async_will_remove_from_hass(self) -> None:
    """Entity being removed from hass."""
    self._appliance.remove_callback(self.async_write_ha_state)

  @property
  def device_info(self) -> DeviceInfo:
    """Information about this entity/device."""
    model = self._appliance.appliance_info.get('model')
    brand = self._appliance.appliance_info.get('brand')
    return DeviceInfo(
      identifiers={
        (DOMAIN, self._appliance.appliance_id)
      },
      name=self.name,
      model=model.capitalize() if model else None,
      manufacturer=brand.capitalize() if brand else None,
    )

  @property
  def available(self) -> bool:
    """Return True if appliance and hub is available."""
    return self._appliance.online and self._appliance.hub.online

  @property
  def current_temperature(self):
    suffix = unit_suffix(self._attr_unit_of_measurement)
    return self._appliance._states.get(f'ambientTemperature{suffix}')

  @property
  def fan_mode(self) -> str | None:
    fan_speed = (self._appliance._states.get('fanSpeedSetting') or '').lower()
    if fan_speed == 'auto':
      return FAN_AUTO
    elif fan_speed == 'low':
      return FAN_LOW
    elif fan_speed == 'middle':
      return FAN_MEDIUM
    elif fan_speed == 'high':
      return FAN_HIGH
    else:
      return None

  @property
  def fan_modes(self) -> list[str] | None:
    return self._attr_fan_modes

  @property
  def hvac_mode(self) -> HVACMode | None:
    appliance_state = (self._appliance._states.get('applianceState') or '').lower()
    mode = (self._appliance._states.get('mode') or '').lower()
    if appliance_state == 'off':
      return HVACMode.OFF
    return APPLIANCE_MODES.get(mode, HVACMode.OFF)

  @property
  def hvac_modes(self) -> list[HVACMode]:
    """Return the modes this unit reports, or the defaults if it reports none."""
    values = self._appliance.capabilities.get('mode', {}).get('values', {})
    reported = {name.lower() for name in values}
    modes = [mode for name, mode in APPLIANCE_MODES.items() if name in reported]
    return [HVACMode.OFF, *modes] if modes else DEFAULT_HVAC_MODES

  @property
  def min_temp(self) -> float:
    suffix = unit_suffix(self._attr_unit_of_measurement)
    default = 60 if suffix == "F" else 16
    return self._appliance.capabilities.get(f"targetTemperature{suffix}", {}).get("min", default)

  @property
  def max_temp(self) -> float:
    suffix = unit_suffix(self._attr_unit_of_measurement)
    default = 90 if suffix == "F" else 32
    return self._appliance.capabilities.get(f"targetTemperature{suffix}", {}).get("max", default)

  @property
  def target_temperature(self) -> float | None:
    suffix = unit_suffix(self._attr_unit_of_measurement)
    return self._appliance._states.get(f'targetTemperature{suffix}')

  @property
  def swing_mode(self) -> str | None:
    swing = (self._appliance._states.get('verticalSwing') or '').lower()
    if swing == 'off':
      return SWING_OFF
    elif swing == 'on':
      return SWING_VERTICAL
    else:
      return None

  @property
  def swing_modes(self) -> list[str] | None:
    return self._attr_swing_modes

  @property
  def temperature_unit(self) -> str:
    return self._attr_unit_of_measurement

  @property
  def preset_mode(self) -> str:
    if (self._appliance._states.get('sleepMode') or '').lower() == 'on':
      return PRESET_SLEEP
    return PRESET_NONE

  async def async_set_preset_mode(self, preset_mode: str) -> None:
    """Set sleep mode on or off."""
    value = "ON" if preset_mode == PRESET_SLEEP else "OFF"
    await self._appliance.execute_command("sleepMode", value)
    # sleepMode doesn't push live via SSE on all devices - reflect the
    # just-confirmed value locally instead of waiting for the next poll.
    self._appliance._states["sleepMode"] = value
    self.async_write_ha_state()

  async def async_set_hvac_mode(self, hvac_mode):
    """Set new target hvac mode."""
    _LOGGER.debug(
        "Setting HVAC mode to %s for device %s",
        hvac_mode,
        self._attr_name,
    )
    if hvac_mode == HVACMode.OFF:
      await self.async_turn_off()
      return
    await self.async_turn_on()
    if hvac_mode == HVACMode.FAN_ONLY:
      await self._appliance.execute_command("mode", "FANONLY")
    else:
      await self._appliance.execute_command("mode", hvac_mode.upper())
    self.async_write_ha_state()

  async def async_turn_on(self):
    _LOGGER.debug(
        "Turning on device %s",
        self._attr_name,
    )
    """Turn the entity on."""
    await self._appliance.execute_command("executeCommand", "ON")
    self.async_write_ha_state()

  async def async_turn_off(self):
    """Turn the entity off."""
    _LOGGER.debug(
        "Turning off device %s",
        self._attr_name,
    )
    await self._appliance.execute_command("executeCommand", "OFF")
    self.async_write_ha_state()

  async def async_set_swing_mode(self, swing_mode):
    """Set new target swing operation."""
    _LOGGER.debug(
        "Setting SWING mode to %s for device %s",
        swing_mode,
        self._attr_name,
    )
    # verticalSwing doesn't push live via SSE on all devices - reflect the
    # just-confirmed value locally instead of waiting for the next poll.
    if swing_mode == SWING_OFF:
      await self._appliance.execute_command("verticalSwing", "OFF")
      self._appliance._states["verticalSwing"] = "OFF"
    elif swing_mode == SWING_VERTICAL:
      await self._appliance.execute_command("verticalSwing", "ON")
      self._appliance._states["verticalSwing"] = "ON"
    self.async_write_ha_state()

  async def async_set_fan_mode(self, fan_mode):
    """Set new target fan mode."""
    _LOGGER.debug(
        "Setting fan mode to %s for device %s",
        fan_mode,
        self._attr_name,
    )
    if fan_mode == FAN_AUTO:
      await self._appliance.execute_command("fanSpeedSetting", "AUTO")
    elif fan_mode == FAN_LOW:
      await self._appliance.execute_command("fanSpeedSetting", "LOW")
    elif fan_mode == FAN_MEDIUM:
      await self._appliance.execute_command("fanSpeedSetting", "MIDDLE")
    elif fan_mode == FAN_HIGH:
      await self._appliance.execute_command("fanSpeedSetting", "HIGH")
    self.async_write_ha_state()

  async def async_set_temperature(self, **kwargs):
    """Set new target temperature."""
    temperature = kwargs.get(ATTR_TEMPERATURE)
    if temperature is None:
      return
    temperature = int(temperature)
    _LOGGER.debug(
        "Setting target temperature to %s for device %s",
        temperature,
        self._attr_name,
    )
    suffix = unit_suffix(self._attr_unit_of_measurement)
    await self._appliance.execute_command(f"targetTemperature{suffix}", temperature)
    self.async_write_ha_state()
