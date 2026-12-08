import logging
from datetime import timedelta
import aiohttp
from homeassistant.components.media_player import MediaPlayerEntity, MediaPlayerEntityFeature, MediaPlayerState
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, CoordinatorEntity, UpdateFailed
from homeassistant.exceptions import HomeAssistantError

_LOGGER = logging.getLogger(__name__)

def channels(device, direction):
    return sorted((int(k), v["name"]) for k,v in device.get("channels",{}).get(direction,{}).items() if str(k).isdigit() and isinstance(v,dict) and v.get("name"))

def sources(devices, receiver):
    result = {"Geen verbinding": None}
    for name,d in devices.items():
        if name != receiver and d.get("online"):
            for _,ch in channels(d,"transmitters"):
                result[f"{name} – {ch}"] = (name,ch)
    return result

async def async_setup_entry(hass, entry, async_add_entities):
    session = async_get_clientsession(hass)
    base = entry.data["url"]
    headers = {"Authorization": "Bearer " + entry.data["token"]}
    async def request(method, path, **kwargs):
        async with session.request(method, base+path, headers=headers, timeout=aiohttp.ClientTimeout(total=60), **kwargs) as response:
            response.raise_for_status()
            return await response.json()
    async def update():
        try:
            data = await request("GET","/devices")
            if not isinstance(data,dict): raise ValueError("Invalid devices response")
            return {d["name"]:d for d in data.values() if isinstance(d,dict) and d.get("name")}
        except (aiohttp.ClientError, TimeoutError, ValueError) as err:
            raise UpdateFailed(str(err)) from err
    coordinator = DataUpdateCoordinator(hass,_LOGGER,name="Dante Media Manager",config_entry=entry,update_method=update,update_interval=timedelta(seconds=10))
    known = set()
    def discover():
        if not coordinator.last_update_success: return
        new = []
        for name,d in (coordinator.data or {}).items():
            if name not in known and channels(d,"receivers"):
                known.add(name)
                new.append(DantePlayer(coordinator,entry.entry_id,name,request))
        if new: async_add_entities(new)
    await coordinator.async_config_entry_first_refresh()
    entry.async_on_unload(coordinator.async_add_listener(discover))
    discover()

class DantePlayer(CoordinatorEntity, MediaPlayerEntity):
    _attr_supported_features = MediaPlayerEntityFeature.SELECT_SOURCE
    _attr_icon = "mdi:audio-input-xlr"
    def __init__(self, coordinator, entry_id, name, request):
        super().__init__(coordinator)
        self._name = name
        self._request = request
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
        subs = {s.get("rx_channel_number"):s for s in self.device.get("subscriptions",[]) if isinstance(s,dict)}
        routes = [subs.get(i) for i,_ in channels(self.device,"receivers")]
        if not any(routes): return "Geen verbinding"
        pairs = {(s.get("tx_device"),s.get("tx_channel")) if s else (None,None) for s in routes}
        if len(pairs)==1:
            tx,ch = next(iter(pairs))
            if tx and ch: return f"{tx} – {ch}"
        return "Aangepast"
    @property
    def state(self):
        return MediaPlayerState.IDLE if self.source=="Geen verbinding" else MediaPlayerState.ON
    async def async_select_source(self, source):
        if not self.available: raise HomeAssistantError("Receiver offline")
        opts = sources(self.coordinator.data or {},self._name)
        if source not in opts: raise HomeAssistantError("Source unavailable")
        try:
            result = await self._request("POST","/route",json={"receiver":self._name,"source":opts[source]})
            if not result.get("ok"): raise HomeAssistantError(str(result))
        except (aiohttp.ClientError, TimeoutError, ValueError) as err:
            raise HomeAssistantError(str(err)) from err
        finally:
            await self.coordinator.async_request_refresh()
