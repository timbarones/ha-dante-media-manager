import asyncio
import logging
from datetime import timedelta
from time import monotonic
import aiohttp
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, CoordinatorEntity, UpdateFailed
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import EntityCategory
from homeassistant.components.sensor import SensorEntity
from homeassistant.components.binary_sensor import BinarySensorEntity
from .identity import identity, device_info
from .api import channels

_LOGGER = logging.getLogger(__name__)

class MeterCoordinator(DataUpdateCoordinator):
    def __init__(self,hass,entry,devices,api):
        super().__init__(hass,_LOGGER,name="Dante metering",config_entry=entry,update_interval=timedelta(seconds=1))
        self.devices = devices
        self.api = api
        self.entry = entry
        self.client = "ha-"+entry.entry_id
        self.started = {}
        self.history = {}
        self.settings = entry.options.get("metering",{})
        self.lock = asyncio.Lock()

    def selected(self):
        return {identity(d):d for d in (self.devices.data or {}).values() if identity(d) in self.settings.get("devices",[]) and d.get("online") is True}

    async def _change(self,action,name):
        await self.api.request("POST","/metering/"+action,json={"device":name,"client_id":self.client})

    async def _async_update_data(self):
        async with self.lock:
            try:
                return await self.read_meters()
            except (aiohttp.ClientError,TimeoutError,ValueError) as err:
                self.history.clear()
                raise UpdateFailed(str(err)) from err

    async def read_meters(self):
        selected = self.selected() if self.devices.last_update_success else {}
        now = monotonic()
        desired = {d.get("server_name") or d["name"] for d in selected.values()}
        for name in set(self.started)-desired:
            try:
                await self._change("stop",name)
            except (aiohttp.ClientError,TimeoutError,ValueError):
                continue
            self.started.pop(name,None)
        for name in desired:
            if now-self.started.get(name,-1000)>=30:
                try:
                    await self._change("start",name)
                except (aiohttp.ClientError,TimeoutError,ValueError):
                    pass
                self.started[name]=now
        if not selected:
            self.history.clear()
            return {}
        cache = await self.api.request("GET","/metering/cache")
        if not isinstance(cache,dict):
            raise ValueError("Invalid metering cache")
        result = {}
        for key,d in selected.items():
            sample = cache.get(d.get("server_name") or d["name"]) or cache.get(d["name"]) or cache.get(d["name"]+".local.")
            if not isinstance(sample,dict):
                continue
            detailed = sample.get("metering_source")=="detailed"
            for direction,inventory in (("rx","receivers"),("tx","transmitters")):
                readings = sample.get(direction+"_normalized") or {}
                for index,_ in channels(d,inventory):
                    reading = readings.get(str(index))
                    if not isinstance(reading,dict):
                        continue
                    state = reading.get("state")
                    if state not in ("clipping","signal_present","below_threshold","muted","mute_or_floor"):
                        continue
                    db = reading.get("dbfs")
                    db = float(db) if isinstance(db,(int,float)) and not isinstance(db,bool) else None
                    if state=="clipping" and detailed:
                        db=0.0
                    signal = state=="clipping" or (db is not None and db>=self.settings.get("threshold",-50))
                    if db is None and state=="signal_present":
                        signal=True
                    token=(key,direction,index)
                    old=self.history.get(token,{})
                    last=now if signal else old.get("last")
                    present=signal or (last is not None and now-last<self.settings.get("delay",3))
                    level=db if detailed else None
                    peak=old.get("peak")
                    peak_at=old.get("peak_at",now)
                    if level is not None and (peak is None or level>=peak or now-peak_at>=3):
                        peak,peak_at=level,now
                    if not detailed or (level is None and now-peak_at>=3):
                        peak=None
                    self.history[token]={"last":last,"peak":peak,"peak_at":peak_at}
                    result[token]={"level":level,"peak":peak,"signal":present,"clipping":state=="clipping" if detailed else None,"mode":sample.get("metering_source"),"state":state}
        self.history={k:v for k,v in self.history.items() if k in result}
        return result

    async def stop(self):
        async with self.lock:
            for name in list(self.started):
                try:
                    await self._change("stop",name)
                except (aiohttp.ClientError,TimeoutError,ValueError):
                    _LOGGER.debug("Could not release metering client for %s",name)
            self.started.clear()

class MeterEntity(CoordinatorEntity):
    _attr_has_entity_name=True
    _attr_entity_category=EntityCategory.DIAGNOSTIC
    def __init__(self,c,entry,d,direction,index,name,kind):
        super().__init__(c)
        self.token=(identity(d),direction,index)
        self.info=DeviceInfo(**device_info(entry.entry_id,d))
        self.kind=kind
        self._attr_unique_id=entry.entry_id+"_"+identity(d)+f"_meter_{direction}_{index}_{kind}"
        self._attr_name=f"{direction.upper()} {name} {kind}"
    @property
    def device_info(self):
        return self.info
    @property
    def reading(self):
        return (self.coordinator.data or {}).get(self.token,{})
    @property
    def available(self):
        return super().available and self.reading.get(self.kind) is not None

class MeterLevel(MeterEntity,SensorEntity):
    _attr_native_unit_of_measurement="dBFS"
    _attr_icon="mdi:audio-waveform"
    _attr_entity_registry_enabled_default=False
    @property
    def native_value(self):
        return self.reading.get(self.kind)

class MeterSignal(MeterEntity,BinarySensorEntity):
    _attr_icon="mdi:signal"
    @property
    def is_on(self):
        return self.reading.get(self.kind)

def add_meters(entry,async_add_entities,binary):
    devices,_=entry.runtime_data
    meter=devices.meter
    known=set()
    def discover():
        new=[]
        for d in (devices.data or {}).values():
            if identity(d) not in meter.settings.get("devices",[]):
                continue
            for direction,inventory in (("rx","receivers"),("tx","transmitters")):
                for index,name in channels(d,inventory):
                    for kind in (("signal","clipping") if binary else ("level","peak")):
                        cls=MeterSignal if binary else MeterLevel
                        entity=cls(meter,entry,d,direction,index,name,kind)
                        if entity.unique_id not in known:
                            known.add(entity.unique_id)
                            new.append(entity)
        if new:
            async_add_entities(new)
    entry.async_on_unload(devices.async_add_listener(discover))
    discover()
