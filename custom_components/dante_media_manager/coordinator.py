import logging
from datetime import timedelta
import aiohttp
from homeassistant.helpers.storage import Store
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from .api import NetAudio
from .identity import identity

_LOGGER = logging.getLogger(__name__)

async def setup_coordinator(hass, entry):
    api = NetAudio(async_get_clientsession(hass),entry.data["url"],entry.data.get("verify_ssl",True))
    async def update():
        try:
            fresh = await api.devices()
            for name,d in remembered.items():
                if name not in fresh and not any(identity(x)==identity(d) for x in fresh.values()):
                    fresh[name] = {**d,'online':False}
            changed = fresh != remembered
            remembered.clear()
            remembered.update(fresh)
            if changed:
                store.async_delay_save(lambda: dict(remembered), 10)
            return fresh
        except (aiohttp.ClientError, TimeoutError, ValueError) as err:
            raise UpdateFailed(str(err)) from err
    coordinator = DataUpdateCoordinator(hass,_LOGGER,name="Dante Media Manager",config_entry=entry,update_method=update,update_interval=timedelta(seconds=5))
    store = Store(hass, 1, 'dante_media_manager.'+entry.entry_id)
    remembered = await store.async_load() or {}
    await coordinator.async_config_entry_first_refresh()
    return coordinator, api
