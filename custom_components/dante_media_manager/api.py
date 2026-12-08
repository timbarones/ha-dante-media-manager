import asyncio
import aiohttp

class NetAudio:
    def __init__(self, session, url, verify_ssl):
        self.session = session
        self.url = url.rstrip("/")
        self.verify_ssl = verify_ssl
        self.lock = asyncio.Lock()

    async def request(self, method, path, **kwargs):
        async with self.session.request(method, self.url + path, ssl=self.verify_ssl, timeout=aiohttp.ClientTimeout(total=10), **kwargs) as response:
            if response.status >= 400 and path.startswith('/metering/'):
                detail = (await response.text())[:2048]
                raise aiohttp.ClientResponseError(response.request_info,response.history,status=response.status,message=detail or response.reason,headers=response.headers)
            response.raise_for_status()
            return await response.json(content_type=None)

    async def devices(self):
        data = await self.request("GET", "/devices")
        if not isinstance(data, dict):
            raise ValueError("Invalid NetAudio devices response")
        return {d["name"]: d for d in data.values() if isinstance(d, dict) and d.get("name")}

def channels(device, direction):
    return sorted((int(k), v["name"]) for k,v in device.get("channels",{}).get(direction,{}).items() if str(k).isdigit() and isinstance(v,dict) and v.get("name"))

def routes(device):
    result = {}
    for sub in device.get("subscriptions") or []:
        if isinstance(sub, dict) and sub.get("tx_device") and sub.get("tx_channel"):
            try:
                result[int(sub["rx_channel_number"])] = (sub["tx_device"], sub["tx_channel"])
            except (KeyError, ValueError, TypeError):
                continue
    return result

def sources(devices, receiver):
    result = {"Geen verbinding": None}
    for name,d in devices.items():
        if name != receiver and d.get("online") is True:
            for _,ch in channels(d,"transmitters"):
                result[f"{name} – {ch}"] = (name,ch)
    return result
