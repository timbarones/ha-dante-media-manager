import re

def mac_address(d):
    for field in ("mac_address","mac","macAddress"):
        value = d.get(field)
        if isinstance(value,str):
            raw = re.sub(r"[:-]","",value).lower()
            if re.fullmatch(r"[0-9a-f]{12}",raw) and raw not in ("000000000000","ffffffffffff"):
                return ":".join(raw[i:i+2] for i in range(0,12,2))
    return None

def identity(d):
    mac = mac_address(d)
    return "mac_"+mac.replace(":","") if mac else d["name"]

def device_info(entry_id,d):
    info = {"identifiers":{("dante_media_manager",entry_id+"_"+identity(d))},"name":d["name"]}
    mac = mac_address(d)
    if mac:
        info["connections"] = {("mac",mac)}
    for field, candidates in (("manufacturer",("manufacturer","manufacturer_name","vendor")),("model",("model","model_name","product_name")),("sw_version",("firmware_version","software_version"))):
        for candidate in candidates:
            value = d.get(candidate)
            if isinstance(value,str) and value.strip():
                info[field] = value
                break
    return info
