from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import EntityCategory
from .identity import identity, device_info

class DanteDiagnostic(CoordinatorEntity):
    _attr_has_entity_name = True
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    def __init__(self, coordinator, entry, device, suffix, name):
        super().__init__(coordinator)
        self.key = identity(device)
        self.entry_id = entry.entry_id
        self.initial = device
        self._attr_unique_id = entry.entry_id + "_" + self.key + "_diag_" + suffix
        self._attr_name = name

    @property
    def device(self):
        return next((d for d in (self.coordinator.data or {}).values() if identity(d)==self.key), {})

    @property
    def device_info(self):
        return DeviceInfo(**device_info(self.entry_id,self.device or self.initial))

    @property
    def available(self):
        return super().available and bool(self.device) and self.device.get("online") is True

def discover_entities(entry, async_add_entities, factory):
    coordinator, _ = entry.runtime_data
    known = set()
    def discover():
        if not coordinator.last_update_success:
            return
        new = []
        for device in (coordinator.data or {}).values():
            for entity in factory(coordinator,entry,device):
                if entity.unique_id not in known:
                    known.add(entity.unique_id)
                    new.append(entity)
        if new:
            async_add_entities(new)
    entry.async_on_unload(coordinator.async_add_listener(discover))
    discover()
