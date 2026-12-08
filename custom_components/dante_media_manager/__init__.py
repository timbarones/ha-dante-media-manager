from pathlib import Path
from homeassistant.components.http import StaticPathConfig
from homeassistant.const import Platform
from .coordinator import setup_coordinator
from .metering import MeterCoordinator

PLATFORMS = [Platform.MEDIA_PLAYER, Platform.SENSOR, Platform.BINARY_SENSOR]

async def async_setup_entry(hass, entry):
    if not hass.data.get("dante_media_manager_card_registered"):
        await hass.http.async_register_static_paths([StaticPathConfig("/dante_media_manager/dante-mushroom-card.js",str(Path(__file__).parent / "www" / "dante-mushroom-card.js"),False)])
        hass.data["dante_media_manager_card_registered"] = True
    entry.runtime_data = await setup_coordinator(hass,entry)
    coordinator, api = entry.runtime_data
    coordinator.meter = MeterCoordinator(hass,entry,coordinator,api)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(reload_entry))
    return True

async def reload_entry(hass, entry):
    await hass.config_entries.async_reload(entry.entry_id)

async def async_unload_entry(hass, entry):
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        await entry.runtime_data[0].meter.stop()
    return unloaded
