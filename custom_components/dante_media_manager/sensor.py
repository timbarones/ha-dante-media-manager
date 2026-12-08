from .metering import add_meters
from homeassistant.components.sensor import SensorEntity
from .diagnostic import DanteDiagnostic, discover_entities
from .api import channels, routes
from .identity import mac_address

def nested(d, key, field):
    value = d.get(key)
    return value.get(field) if isinstance(value,dict) else None

def count(d,direction):
    return len(channels(d,direction)) if isinstance(d.get("channels"),dict) and direction in d["channels"] else None

def interface_mac(d):
    direct = mac_address(d)
    if direct:
        return direct
    interfaces = d.get("interfaces")
    if isinstance(interfaces,list):
        for interface in interfaces:
            if isinstance(interface,dict) and interface.get("ipv4")==d.get("ipv4"):
                value = mac_address(interface)
                if value:
                    return value
        if len(interfaces)==1 and isinstance(interfaces[0],dict):
            return mac_address(interfaces[0])
    return None

FIELDS = [
    ("ip","IP address",lambda d:d.get("ipv4"),None),
    ("mac","MAC address",interface_mac,None),
    ("firmware","Manufacturer firmware",lambda d:d.get("manufacturer_firmware_version") or nested(d,"manufacturer_versions_record","manufacturer_firmware_version"),None),
    ("platform","Dante software version",lambda d:nested(d,"platform_versions_record","platform_software_version"),None),
    ("clock","Clock status",lambda d:nested(d,"clock_status","clock_state"),None),
    ("clock_role","Clock role",lambda d:d.get("clock_role"),None),
    ("sample_rate","Sample rate",lambda d:d.get("sample_rate_hz"),"Hz"),
    ("bit_depth","Bit depth",lambda d:d.get("encoding"),"bit"),
    ("latency","Active latency",lambda d:d.get("active_latency_ms"),"ms"),
    ("rx_count","RX channel count",lambda d:count(d,"receivers"),None),
    ("tx_count","TX channel count",lambda d:count(d,"transmitters"),None),
]

class DanteValue(DanteDiagnostic, SensorEntity):
    def __init__(self,c,e,d,key,name,getter,unit):
        super().__init__(c,e,d,key,name)
        self.getter = getter
        self._attr_native_unit_of_measurement = unit
    @property
    def native_value(self):
        value = self.getter(self.device)
        return value if isinstance(value,(str,int,float)) and not isinstance(value,bool) else None

class DanteRoute(DanteDiagnostic, SensorEntity):
    def __init__(self,c,e,d,index,name,status):
        super().__init__(c,e,d,f"rx_{index}_{'status' if status else 'source'}",name+(" subscription" if status else " source"))
        self.index = index
        self.status = status
    @property
    def available(self):
        return super().available and self.index in dict(channels(self.device,"receivers"))
    @property
    def subscription(self):
        return next((s for s in self.device.get("subscriptions") or [] if isinstance(s,dict) and str(s.get("rx_channel_number"))==str(self.index)),{})
    @property
    def native_value(self):
        if not isinstance(self.device.get("subscriptions"),list):
            return None
        route = routes(self.device).get(self.index)
        if not route:
            return "Geen verbinding"
        if not self.status:
            return " – ".join(map(str,route))
        status = self.subscription.get("status")
        return status.get("label") if isinstance(status,dict) else None
    @property
    def extra_state_attributes(self):
        sub = self.subscription
        status = sub.get("status")
        attrs = {"rx_channel":self.index,"tx_device":sub.get("tx_device"),"tx_channel":sub.get("tx_channel")}
        if isinstance(status,dict):
            attrs.update({k:status.get(k) for k in ("state","severity","detail","transport","code")})
        return attrs

def factory(c,e,d):
    for field in FIELDS:
        yield DanteValue(c,e,d,*field)
    for index,name in channels(d,"receivers"):
        yield DanteRoute(c,e,d,index,name,False)
        yield DanteRoute(c,e,d,index,name,True)

async def async_setup_entry(hass, entry, async_add_entities):
    discover_entities(entry,async_add_entities,factory)
    add_meters(entry,async_add_entities,False)
