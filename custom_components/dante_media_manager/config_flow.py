import aiohttp
import voluptuous as vol
from urllib.parse import urlsplit
from homeassistant import config_entries
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from .api import NetAudio

class DanteConfigFlow(config_entries.ConfigFlow, domain="dante_media_manager"):
    VERSION = 1

    async def async_step_user(self, user_input=None):
        errors = {}
        if user_input is not None:
            url = user_input["url"].strip().rstrip("/")
            try:
                parsed = urlsplit(url)
                if parsed.scheme not in ("http", "https") or not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment:
                    raise ValueError("Invalid URL")
                api = NetAudio(async_get_clientsession(self.hass), url, user_input["verify_ssl"])
                await api.devices()
                await self.async_set_unique_id(url)
                self._abort_if_unique_id_configured()
                return self.async_create_entry(title="Dante Media Manager", data={"url":url,"verify_ssl":user_input["verify_ssl"]})
            except (aiohttp.ClientError, TimeoutError, ValueError):
                errors["base"] = "cannot_connect"
        return self.async_show_form(step_id="user", data_schema=vol.Schema({vol.Required("url", default="https://192.168.4.13:4781"):str,vol.Required("verify_ssl",default=True):bool}),errors=errors)

    @staticmethod
    def async_get_options_flow(config_entry):
        return DanteOptionsFlow()

class DanteOptionsFlow(config_entries.OptionsFlow):
    async def async_step_init(self, user_input=None):
        from homeassistant.helpers.selector import SelectSelector, SelectSelectorConfig
        from .identity import identity
        from .api import channels
        try:
            api = NetAudio(async_get_clientsession(self.hass),self.config_entry.data["url"],self.config_entry.data.get("verify_ssl",True))
            self.devices = await api.devices()
        except (aiohttp.ClientError, TimeoutError, ValueError):
            return self.async_abort(reason="cannot_connect")
        self.settings = dict(self.config_entry.options)
        self.groups = dict(self.settings.get("groups",{}))
        self.profiles = dict(self.settings.get("profiles",{}))
        if user_input:
            self.action = user_input["action"]
            if self.action == "profile":
                return await self.async_step_profile()
            if self.action == "delete_profile":
                return await self.async_step_delete_profile()
            return await self.async_step_receiver()
        return self.async_show_form(step_id="init",data_schema=vol.Schema({vol.Required("action"):SelectSelector(SelectSelectorConfig(options=[{"value":"groups","label":"Configure receiver groups"},{"value":"profile","label":"Add or replace source profile"},{"value":"delete_profile","label":"Delete source profile"}]))}))

    async def async_step_receiver(self,user_input=None):
        from .identity import identity
        from .api import channels
        from homeassistant.helpers.selector import SelectSelector, SelectSelectorConfig
        choices = [{"value":identity(d),"label":d["name"]} for d in self.devices.values() if channels(d,"receivers")]
        if not choices: return self.async_abort(reason="no_devices")
        if user_input:
            self.receiver = user_input["receiver"]
            self.rx = dict(channels(next(d for d in self.devices.values() if identity(d)==self.receiver),"receivers"))
            self.mode = user_input["mode"]
            if self.mode == "all":
                self.groups.pop(self.receiver,None)
                return self.save()
            if self.mode == "individual":
                self.groups[self.receiver] = [{"id":str(i),"name":n,"rx":[i],"mode":"mono"} for i,n in self.rx.items()]
                return self.save()
            self.pending = []
            return await self.async_step_group()
        return self.async_show_form(step_id="receiver",data_schema=vol.Schema({vol.Required("receiver"):SelectSelector(SelectSelectorConfig(options=choices)),vol.Required("mode",default="all"):SelectSelector(SelectSelectorConfig(options=[{"value":"all","label":"Whole device"},{"value":"individual","label":"One player per channel"},{"value":"groups","label":"Custom groups"}]))}))

    async def async_step_group(self,user_input=None):
        from homeassistant.helpers.selector import SelectSelector, SelectSelectorConfig
        used = {i for g in self.pending for i in g["rx"]}
        remaining = {i:n for i,n in self.rx.items() if i not in used}
        errors = {}
        if user_input:
            rx = [int(i) for i in user_input["rx"]]
            name = user_input["name"].strip()
            mode = user_input["mode"]
            if not name or not rx or not set(rx)<=set(remaining) or (mode=="stereo" and len(rx)!=2) or any(g["name"]==name for g in self.pending):
                errors["base"]="invalid_group"
            else:
                self.pending.append({"id":"-".join(map(str,sorted(rx))),"name":name,"rx":rx,"mode":mode})
                if not user_input["more"] or set(rx)==set(remaining):
                    self.groups[self.receiver]=self.pending
                    return self.save()
                return await self.async_step_group()
        return self.async_show_form(step_id="group",data_schema=vol.Schema({vol.Required("name"):str,vol.Required("rx"):SelectSelector(SelectSelectorConfig(options=[{"value":str(i),"label":n} for i,n in remaining.items()],multiple=True)),vol.Required("mode",default="mono"):SelectSelector(SelectSelectorConfig(options=["mono","stereo","multi"])),vol.Required("more",default=True):bool}),errors=errors)

    async def async_step_profile(self,user_input=None):
        from .identity import identity
        from .api import channels
        from homeassistant.helpers.selector import SelectSelector, SelectSelectorConfig
        choices=[{"value":identity(d),"label":d["name"]} for d in self.devices.values() if channels(d,"transmitters")]
        if not choices: return self.async_abort(reason="no_devices")
        if user_input:
            self.tx = user_input["transmitter"]
            return await self.async_step_profile_channels()
        return self.async_show_form(step_id="profile",data_schema=vol.Schema({vol.Required("transmitter"):SelectSelector(SelectSelectorConfig(options=choices))}))

    async def async_step_profile_channels(self,user_input=None):
        from .identity import identity
        from .api import channels
        from homeassistant.helpers.selector import SelectSelector, SelectSelectorConfig
        tx=dict(channels(next(d for d in self.devices.values() if identity(d)==self.tx),"transmitters"))
        errors={}
        if user_input:
            name=user_input["name"].strip()
            selected=[int(i) for i in user_input["tx"]]
            if not name or name in ("Geen verbinding","Aangepast") or not selected or not set(selected)<=set(tx):
                errors["base"]="invalid_group"
            else:
                self.profiles[name]={"device":self.tx,"channels":selected}
                return self.save()
        return self.async_show_form(step_id="profile_channels",data_schema=vol.Schema({vol.Required("name"):str,vol.Required("tx"):SelectSelector(SelectSelectorConfig(options=[{"value":str(i),"label":n} for i,n in tx.items()],multiple=True))}),errors=errors)

    async def async_step_delete_profile(self,user_input=None):
        if not self.profiles: return self.async_abort(reason="no_devices")
        if user_input:
            self.profiles.pop(user_input["name"],None)
            return self.save()
        return self.async_show_form(step_id="delete_profile",data_schema=vol.Schema({vol.Required("name"):vol.In(list(self.profiles))}))

    def save(self):
        return self.async_create_entry(title="",data={**self.settings,"groups":self.groups,"profiles":self.profiles})
