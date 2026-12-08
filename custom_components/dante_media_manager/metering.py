import asyncio
import logging
from datetime import timedelta
from time import monotonic, time
from math import isfinite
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
        self.debug = {}
        self.attempted = {}
        self.conflicts = set()
        self.raw_cache = {}
        self.api_error = None
        self.settings = entry.options.get("metering",{})
        self.lock = asyncio.Lock()

    def selected(self):
        return {identity(d):d for d in (self.devices.data or {}).values() if identity(d) in self.settings.get("devices",[]) and d.get("online") is True}

    async def _change(self,action,name):
        response = await self.api.request("POST","/metering/"+action,json={"device":name,"client_id":self.client})
        if not isinstance(response,dict) or response.get("success") is not True:
            raise ValueError(f"Unexpected {action} response: {response}")
        return response

    async def _async_update_data(self):
        async with self.lock:
            try:
                return await self.read_meters()
            except (aiohttp.ClientError,TimeoutError,ValueError) as err:
                self.history.clear()
                self.raw_cache = {}
                self.api_error = str(err)
                return {}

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
        self.conflicts.intersection_update(desired)
        for name in desired:
            if name in self.conflicts:
                continue
            if now-self.attempted.get(name,-1000)>=30:
                self.attempted[name]=now
                try:
                    response = await self._change("start",name)
                    self.started[name]=now
                    self.debug[name]={"start_response":response,"error":None}
                except (aiohttp.ClientError,TimeoutError,ValueError) as err:
                    self.debug[name]={"error":str(err)}
                    if isinstance(err,aiohttp.ClientResponseError) and err.status==409:
                        self.conflicts.add(name)
                        self.started.pop(name,None)
                    _LOGGER.warning("Metering start failed for %s: %s",name,err)
        if not selected:
            self.history.clear()
            self.raw_cache = {}
            return {}
        cache = await self.api.request("GET","/metering/cache")
        if not isinstance(cache,dict):
            raise ValueError("Invalid metering cache")
        self.raw_cache = cache
        self.api_error = None
        result = {}
        for key,d in selected.items():
            sample = cache.get(d.get("server_name") or d["name"]) or cache.get(d["name"]) or cache.get(d["name"]+".local.")
            if not isinstance(sample,dict):
                continue
            stamp = sample.get("wall_time")
            if not isinstance(stamp,(int,float)) or not isfinite(stamp) or not -5 <= time()-stamp <= 10:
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
                    db = float(db) if isinstance(db,(int,float)) and not isinstance(db,bool) and isfinite(db) else None
                    if state=="clipping" and detailed:
                        db=0.0
                    signal = state=="clipping" or (db is not None and db>=self.settings.get("threshold",-50))
                    if db is None and state=="signal_present":
                        signal=True
                    token=(key,direction,index)
                    old=self.history.get(token,{})
                    last=now if signal else old.get("last")
                    present=signal or (last is not None and now-last<self.settings.get("delay",3))
                    level=db
                    peak=old.get("peak")
                    peak_at=old.get("peak_at",now)
                    if level is not None and (peak is None or level>=peak or now-peak_at>=3):
                        peak,peak_at=level,now
                    if level is None and now-peak_at>=3:
                        peak=None
                    self.history[token]={"last":last,"peak":peak,"peak_at":peak_at}
                    result[token]={"raw":reading.get("raw"),"level":level,"peak":peak,"signal":present,"clipping":state=="clipping" if detailed else None,"mode":sample.get("metering_source"),"state":state}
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
        return super().available and bool(self.reading) and (self.kind!="clipping" or self.reading.get("clipping") is not None)

class MeterLevel(MeterEntity,SensorEntity):
    _attr_native_unit_of_measurement="dBFS"
    _attr_icon="mdi:audio-waveform"
    _attr_entity_registry_enabled_default=True
    @property
    def native_value(self):
        return self.reading.get(self.kind)
    @property
    def extra_state_attributes(self):
        key,direction,index=self.token
        device=next((d for d in (self.coordinator.devices.data or {}).values() if identity(d)==key),{})
        channel_name=dict(channels(device,"receivers" if direction=="rx" else "transmitters")).get(index) if device else None
        return {"dante_channel_name":channel_name,"dante_direction":self.token[1],"dante_channel":self.token[2],"metering_mode":self.reading.get("mode"),"estimated":self.reading.get("mode")=="signal_presence"}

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
            if not binary:
                status=MeterStatus(meter,entry,d)
                if status.unique_id not in known:
                    known.add(status.unique_id)
                    new.append(status)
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

class MeterStatus(CoordinatorEntity,SensorEntity):
    _attr_has_entity_name=True
    _attr_entity_category=EntityCategory.DIAGNOSTIC
    _attr_name="Metering mode"
    def __init__(self,c,entry,d):
        super().__init__(c)
        self.key=identity(d)
        self.info=DeviceInfo(**device_info(entry.entry_id,d))
        self._attr_unique_id=entry.entry_id+"_"+self.key+"_meter_status"
    @property
    def device_info(self):
        return self.info
    @property
    def sample(self):
        d=next((d for d in (self.coordinator.devices.data or {}).values() if identity(d)==self.key),{})
        name=d.get("name","")
        server=d.get("server_name") or name
        return self.coordinator.raw_cache.get(server) or self.coordinator.raw_cache.get(name) or self.coordinator.raw_cache.get(name+".local.") or {}
    @property
    def native_value(self):
        return self.sample.get("metering_source") or ("API error" if self.coordinator.api_error else "No data")
    @property
    def extra_state_attributes(self):
        d=next((d for d in (self.coordinator.devices.data or {}).values() if identity(d)==self.key),{})
        name=d.get("server_name") or d.get("name")
        return {"start":self.coordinator.debug.get(name),"api_error":self.coordinator.api_error,"stream_requested":name in self.coordinator.started,"last_sample":self.sample.get("observed_at")}
