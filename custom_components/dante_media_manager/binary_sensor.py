from .metering import add_meters
from homeassistant.components.binary_sensor import BinarySensorEntity, BinarySensorDeviceClass
from .diagnostic import DanteDiagnostic, discover_entities

class DanteOnline(DanteDiagnostic, BinarySensorEntity):
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    @property
    def available(self):
        return self.coordinator.last_update_success and isinstance(self.device.get("online"),bool)
    @property
    def is_on(self):
        return self.device.get("online")

async def async_setup_entry(hass, entry, async_add_entities):
    discover_entities(entry,async_add_entities,lambda c,e,d:[DanteOnline(c,e,d,"online","Connectivity")])
    add_meters(entry,async_add_entities,True)
