from pathlib import Path
import logging
from urllib.parse import urlsplit
from homeassistant.const import EVENT_HOMEASSISTANT_STARTED
from homeassistant.core import CoreState
from homeassistant.loader import async_get_integration
from homeassistant.components.http import StaticPathConfig
from homeassistant.const import Platform
from .coordinator import setup_coordinator
from .metering import MeterCoordinator

_LOGGER = logging.getLogger(__name__)
CARD_URL = "/dante_media_manager/dante-mushroom-card.js"

async def sync_card_resource(hass):
    try:
        from homeassistant.components.lovelace.const import LOVELACE_DATA
        from homeassistant.components.lovelace.resources import ResourceStorageCollection
        data = hass.data.get(LOVELACE_DATA)
        resources = getattr(data, "resources", None)
        if not isinstance(resources, ResourceStorageCollection):
            _LOGGER.debug("Lovelace resources not in storage mode; leaving configuration unchanged")
            return
        await resources.async_get_info()
        integration = await async_get_integration(hass, "dante_media_manager")
        url = f"{CARD_URL}?v={integration.version}"
        matches = [item for item in resources.async_items() if urlsplit(item.get("url", "")).path == CARD_URL and not urlsplit(item.get("url", "")).netloc]
        if not matches:
            await resources.async_create_item({"url": url, "res_type": "module"})
        else:
            first = matches[0]
            if first.get("url") != url or first.get("type") != "module":
                await resources.async_update_item(first["id"], {"url": url, "res_type": "module"})
            for duplicate in matches[1:]:
                await resources.async_delete_item(duplicate["id"])
    except Exception:
        _LOGGER.exception("Could not synchronize Dante card resource; existing manual resource can still be used")

PLATFORMS = [Platform.MEDIA_PLAYER, Platform.SENSOR, Platform.BINARY_SENSOR]

async def async_setup_entry(hass, entry):
    if not hass.data.get("dante_media_manager_card_registered"):
        await hass.http.async_register_static_paths([StaticPathConfig("/dante_media_manager/dante-mushroom-card.js",str(Path(__file__).parent / "www" / "dante-mushroom-card.js"),False)])
        hass.data["dante_media_manager_card_registered"] = True
        if hass.state == CoreState.running:
            await sync_card_resource(hass)
        else:
            async def on_started(event):
                await sync_card_resource(hass)
            hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STARTED, on_started)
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
