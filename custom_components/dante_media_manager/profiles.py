from .api import channels
from .identity import identity

def group_sources(devices,receiver,rx,group,profiles):
    ids=[i for i,_ in rx]
    result={"Geen verbinding":dict.fromkeys(ids)}
    if not ids: return result
    mode=group["mode"] if group else "multi"
    for name,p in profiles.items():
        d=next((x for x in devices.values() if identity(x)==p["device"]),None)
        if not d or d["name"]==receiver.get("name"): continue
        tx=dict(channels(d,"transmitters"))
        selected=p["channels"]
        if not all(i in tx for i in selected): continue
        if len(selected)==1 and mode!="stereo":
            mapped=selected*len(ids)
        elif len(selected)==len(ids) and mode!="mono":
            mapped=selected
        else: continue
        result[name]={i:(d["name"],tx[j]) for i,j in zip(ids,mapped)}
    if mode!="stereo":
        for d in devices.values():
            if d["name"]==receiver.get("name"): continue
            for _,ch in channels(d,"transmitters"):
                result.setdefault(f'{d["name"]} – {ch}',dict.fromkeys(ids,(d["name"],ch)))
    return result
