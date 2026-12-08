import logging
import asyncio
from homeassistant.helpers.storage import Store
from datetime import timedelta
import aiohttp
from homeassistant.components.media_player import MediaPlayerEntity, MediaPlayerEntityFeature, MediaPlayerState
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, CoordinatorEntity, UpdateFailed
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers import entity_registry as er
from .identity import identity, device_info
from .api import NetAudio, channels, routes, sources
from .profiles import group_sources

_LOGGER = logging.getLogger(__name__)

async def async_setup_entry(hass, entry, async_add_entities):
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
    known = set()
    groups = entry.options.get('groups',{})
    profiles = entry.options.get('profiles',{})
    store = Store(hass, 1, 'dante_media_manager.'+entry.entry_id)
    remembered = await store.async_load() or {}
    registry = dr.async_get(hass)
    entities = er.async_get(hass)
    def discover():
        if not coordinator.last_update_success: return
        new = []
        for name,d in (coordinator.data or {}).items():
            if not channels(d,"receivers") and not channels(d,"transmitters"):
                continue
            key = identity(d)
            info = device_info(entry.entry_id, d)
            registry.async_get_or_create(config_entry_id=entry.entry_id, **info)
            if key not in known and channels(d,"receivers"):
                unique = entry.entry_id+"_"+key
                old_id = entities.async_get_entity_id("media_player","dante_media_manager",entry.entry_id+"_"+name)
                if old_id and not entities.async_get_entity_id("media_player","dante_media_manager",unique):
                    entities.async_update_entity(old_id,new_unique_id=unique)
                known.add(key)
                configured = groups.get(key)
                desired = {unique+'_group_'+g['id'] for g in configured} if configured else {unique}
                for entity in er.async_entries_for_config_entry(entities,entry.entry_id):
                    if entity.domain == 'media_player' and entity.platform == 'dante_media_manager' and (entity.unique_id == unique or entity.unique_id.startswith(unique+'_group_')) and entity.unique_id not in desired:
                        entities.async_remove(entity.entity_id)
                if configured:
                    for group in configured:
                        new.append(DantePlayer(coordinator,entry.entry_id,key,api,d,group,profiles))
                else:
                    new.append(DantePlayer(coordinator,entry.entry_id,key,api,d,None,profiles))
        if new: async_add_entities(new)
    await coordinator.async_config_entry_first_refresh()
    entry.async_on_unload(coordinator.async_add_listener(discover))
    discover()

class DantePlayer(CoordinatorEntity, MediaPlayerEntity):
    _attr_supported_features = MediaPlayerEntityFeature.SELECT_SOURCE
    _attr_icon = "mdi:audio-input-xlr"
    _attr_has_entity_name = True
    _attr_name = None
    def __init__(self, coordinator, entry_id, key, api, initial, group, profiles):
        super().__init__(coordinator)
        self._key = key
        self._entry_id = entry_id
        self._initial = initial
        self._api = api
        self._group = group
        self._profiles = profiles
        self._attr_name = group["name"] if group else None
        self._attr_unique_id = entry_id+"_"+key+("_group_"+group["id"] if group else "")
    @property
    def device(self):
        return next((d for d in (self.coordinator.data or {}).values() if identity(d)==self._key),{})
    @property
    def _name(self):
        return self.device.get("name",self._initial["name"])
    @property
    def device_info(self):
        return DeviceInfo(**device_info(self._entry_id,self.device or self._initial))
    @property
    def available(self):
        return super().available and self.device.get("online") is True
    def rx_channels(self, device):
        available = dict(channels(device,"receivers"))
        if self._group:
            return [(i,available[i]) for i in self._group["rx"] if i in available]
        return list(available.items())
    def options(self, devices, receiver):
        return group_sources(devices,receiver,self.rx_channels(receiver),self._group,self._profiles)
    @property
    def source_list(self):
        return list(self.options(self.coordinator.data or {},self.device))
    @property
    def source(self):
        current = routes(self.device)
        rx = self.rx_channels(self.device)
        actual = {i:current.get(i) for i,_ in rx}
        for name,target in self.options(self.coordinator.data or {},self.device).items():
            if actual == target: return name
        return "Aangepast"
    @property
    def state(self):
        return MediaPlayerState.IDLE if self.source=="Geen verbinding" else MediaPlayerState.ON
    @property
    def extra_state_attributes(self):
        current = routes(self.device)
        return {"dante_name":self._name,"ip_address":self.device.get("ipv4"),"mac_address":self.device.get("mac_address") or self.device.get("mac"),"routing": {name: " – ".join(map(str,current[i])) if i in current else "Geen verbinding" for i,name in self.rx_channels(self.device)}}
    async def async_select_source(self, source):
        async with self._api.lock:
            completed = []
            try:
                devices = await self._api.devices()
                receiver = next((d for d in devices.values() if identity(d)==self._key),{})
                receiver_name = receiver.get("name")
                if receiver.get("online") is not True: raise HomeAssistantError("Receiver offline")
                opts = self.options(devices,receiver)
                if source not in opts: raise HomeAssistantError("Source unavailable")
                mapping = opts[source]
                if self._group and set(mapping)!=set(self._group["rx"]):
                    raise HomeAssistantError("Configured RX channels missing")
                if any(tx and devices.get(tx[0],{}).get("online") is not True for tx in mapping.values()):
                    raise HomeAssistantError("Transmitter offline")
                current = routes(receiver)
                for i,target in mapping.items():
                    if current.get(i) == target: continue
                    body = {"rx_device":receiver_name,"rx_channel":i}
                    if target is not None:
                        body.update(tx_device=target[0],tx_channel=target[1])
                    result = await self._api.request("POST","/subscribe" if target else "/unsubscribe",json=body)
                    if isinstance(result,dict) and (result.get("ok") is False or result.get("success") is False or result.get("error")):
                        raise ValueError(str(result))
                    completed.append(i)
                for attempt in range(5):
                    fresh = await self._api.devices()
                    actual = routes(fresh.get(receiver_name,{}))
                    if receiver_name in fresh and all(actual.get(i)==target for i,target in mapping.items()):
                        break
                    await asyncio.sleep(1)
                else:
                    raise ValueError('Routing verification failed; check NetAudio')
            except (aiohttp.ClientError, TimeoutError, ValueError) as err:
                raise HomeAssistantError(f"Routing failed; completed RX channels: {completed}: {err}") from err
            finally:
                await self.coordinator.async_request_refresh()
