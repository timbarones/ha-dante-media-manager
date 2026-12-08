from homeassistant.components.diagnostics import async_redact_data

async def async_get_config_entry_diagnostics(hass, entry):
    coordinator, api = entry.runtime_data
    meter = coordinator.meter
    data = {
        "metering_settings": meter.settings,
        "start_results": meter.debug,
        "cache_error": meter.api_error,
        "cache": meter.raw_cache,
        "readings": [{"device":k[0],"direction":k[1],"channel":k[2],**v} for k,v in (meter.data or {}).items()],
    }
    try:
        data["stream_status"] = await api.request("GET","/metering/status")
    except Exception as err:
        data["stream_status_error"] = str(err)
    return async_redact_data(data, {"client_id","clients","source_ip","ipv4","mac_address","token","password","url"})
