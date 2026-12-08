import logging
from datetime import timedelta
import aiohttp
from homeassistant.components.media_player import MediaPlayerEntity, MediaPlayerEntityFeature, MediaPlayerState
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, CoordinatorEntity, UpdateFailed
from homeassistant.exceptions import HomeAssistantError
from .api import NetAudio, channels, routes, sources

_LOGGER = logging.getLogger(__name__)

async def async_setup_entry(hass, entry, async_add_entities):
    api = NetAudio(async_get_clientsession(hass),entry.data["url"],entry.data.get("verify_ssl",True))
    async def update():
        try:
            return await api.devices()
        except (aiohttp.ClientError, TimeoutError, ValueError) as err:
            raise UpdateFailed(str(err)) from err
    coordinator = DataUpdateCoordinator(hass,_LOGGER,name="Dante Media Manager",config_entry=entry,update_method=update,update_interval=timedelta(seconds=5))
    known = set()
    def discover():
        if not coordinator.last_update_success: return
        new = []
        for name,d in (coordinator.data or {}).items():
            if name not in known and channels(d,"receivers"):
                known.add(name)
                new.append(DantePlayer(coordinator,entry.entry_id,name,api))
        if new: async_add_entities(new)
    await coordinator.async_config_entry_first_refresh()
    entry.async_on_unload(coordinator.async_add_listener(discover))
    discover()

class DantePlayer(CoordinatorEntity, MediaPlayerEntity):
    _attr_supported_features = MediaPlayerEntityFeature.SELECT_SOURCE
    _attr_icon = "mdi:audio-input-xlr"
    def __init__(self, coordinator, entry_id, name, api):
        super().__init__(coordinator)
        self._name = name
        self._api = api
        self._attr_name = "Dante "+name
        self._attr_unique_id = entry_id+"_"+name
    @property
    def device(self):
        return (self.coordinator.data or {}).get(self._name,{})
    @property
    def available(self):
        return super().available and self.device.get("online") is True
    @property
    def source_list(self):
        return list(sources(self.coordinator.data or {},self._name))
    @property
    def source(self):
        current = routes(self.device)
        pairs = {current.get(i) for i,_ in channels(self.device,"receivers")}
        if not pairs or pairs == {None}: return "Geen verbinding"
        if len(pairs)==1 and None not in pairs:
            tx,ch = next(iter(pairs))
            return f"{tx} – {ch}"
        return "Aangepast"
    @property
    def state(self):
        return MediaPlayerState.IDLE if self.source=="Geen verbinding" else MediaPlayerState.ON
    @property
    def extra_state_attributes(self):
        current = routes(self.device)
        return {"routing": {name: " – ".join(map(str,current[i])) if i in current else "Geen verbinding" for i,name in channels(self.device,"receivers")}}
    async def async_select_source(self, source):
        async with self._api.lock:
            completed = []
            try:
                devices = await self._api.devices()
                receiver = devices.get(self._name,{})
                if receiver.get("online") is not True: raise HomeAssistantError("Receiver offline")
                opts = sources(devices,self._name)
                if source not in opts: raise HomeAssistantError("Source unavailable")
                target = opts[source]
                current = routes(receiver)
                for i,_ in channels(receiver,"receivers"):
                    if current.get(i) == target: continue
                    body = {"rx_device":self._name,"rx_channel":i}
                    if target is not None:
                        body.update(tx_device=target[0],tx_channel=target[1])
                    result = await self._api.request("POST","/subscribe" if target else "/unsubscribe",json=body)
                    if isinstance(result,dict) and (result.get("ok") is False or result.get("success") is False or result.get("error")):
                        raise ValueError(str(result))
                    completed.append(i)
            except (aiohttp.ClientError, TimeoutError, ValueError) as err:
                raise HomeAssistantError(f"Routing failed; completed RX channels: {completed}: {err}") from err
            finally:
                await self.coordinator.async_request_refresh()
