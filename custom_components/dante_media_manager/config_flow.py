import aiohttp
from uuid import uuid4
from homeassistant.helpers.storage import Store
from homeassistant.helpers.selector import SelectSelector, SelectSelectorConfig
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
            cached = await Store(self.hass,1,'dante_media_manager.'+self.config_entry.entry_id).async_load() or {}
            for name,d in cached.items():
                if name not in self.devices and not any(identity(x)==identity(d) for x in self.devices.values()):
                    self.devices[name] = {**d,'online':False}
        except (aiohttp.ClientError, TimeoutError, ValueError):
            return self.async_abort(reason="cannot_connect")
        self.settings = dict(self.config_entry.options)
        self.groups = dict(self.settings.get("groups",{}))
        self.profiles = dict(self.settings.get("profiles",{}))
        if user_input:
            self.action = user_input["action"]
            if self.action == "metering":
                return await self.async_step_metering()
            if self.action == "manage_groups":
                return await self.async_step_manage_receiver()
            if self.action == "edit_profile":
                return await self.async_step_edit_profile()
            if self.action == "profile":
                return await self.async_step_profile()
            if self.action == "delete_profile":
                return await self.async_step_delete_profile()
            return await self.async_step_receiver()
        return self.async_show_form(step_id="init",data_schema=vol.Schema({vol.Required("action"):SelectSelector(SelectSelectorConfig(options=[{"value":"metering","label":"Configure audio metering"},{"value":"manage_groups","label":"Manage existing receiver groups"},{"value":"groups","label":"Configure receiver layout (replace groups)"},{"value":"edit_profile","label":"Edit source profile"},{"value":"profile","label":"Add or replace source profile"},{"value":"delete_profile","label":"Delete source profile"}]))}))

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
        return self.async_show_form(step_id="profile",data_schema=vol.Schema({vol.Required("transmitter", **({"default":self.profiles[self.old_profile]["device"]} if getattr(self,"old_profile",None) and self.profiles[self.old_profile]["device"] in [c["value"] for c in choices] else {})):SelectSelector(SelectSelectorConfig(options=choices))}))

    async def async_step_profile_channels(self,user_input=None):
        from .identity import identity
        from .api import channels
        from homeassistant.helpers.selector import SelectSelector, SelectSelectorConfig
        tx=dict(channels(next(d for d in self.devices.values() if identity(d)==self.tx),"transmitters"))
        errors={}
        if user_input:
            name=user_input["name"].strip()
            selected=[int(i) for i in user_input["tx"]]
            if not name or name in ("Geen verbinding","Aangepast") or not selected or not set(selected)<=set(tx) or (getattr(self,"old_profile",None) and name!=self.old_profile and name in self.profiles):
                errors["base"]="invalid_group"
            else:
                if getattr(self,"old_profile",None) and self.old_profile!=name:
                    self.profiles.pop(self.old_profile,None)
                self.profiles[name]={"device":self.tx,"channels":selected}
                return self.save()
        return self.async_show_form(step_id="profile_channels",data_schema=vol.Schema({vol.Required("name",default=getattr(self,"old_profile","")):str,vol.Required("tx",default=[str(i) for i in self.profiles.get(getattr(self,"old_profile",""),{}).get("channels",[]) if i in tx] if self.profiles.get(getattr(self,"old_profile",""),{}).get("device")==self.tx else []):SelectSelector(SelectSelectorConfig(options=[{"value":str(i),"label":n} for i,n in tx.items()],multiple=True))}),errors=errors)

    async def async_step_delete_profile(self,user_input=None):
        if not self.profiles: return self.async_abort(reason="no_devices")
        if user_input:
            self.profiles.pop(user_input["name"],None)
            return self.save()
        return self.async_show_form(step_id="delete_profile",data_schema=vol.Schema({vol.Required("name"):vol.In(list(self.profiles))}))

    async def async_step_manage_receiver(self,user_input=None):
        from .identity import identity
        from .api import channels
        choices = [{"value":identity(d),"label":d["name"]} for d in self.devices.values() if channels(d,"receivers")]
        if not choices: return self.async_abort(reason="no_devices")
        if user_input:
            self.receiver = user_input["receiver"]
            self.rx = dict(channels(next(d for d in self.devices.values() if identity(d)==self.receiver),"receivers"))
            self.pending = list(self.groups.get(self.receiver,[]))
            return await self.async_step_manage_group()
        return self.async_show_form(step_id="manage_receiver",data_schema=vol.Schema({vol.Required("receiver"):SelectSelector(SelectSelectorConfig(options=choices))}))

    async def async_step_manage_group(self,user_input=None):
        choices = [{"value":"__new__","label":"Add group"}]+[{"value":g["id"],"label":g["name"]+" ("+", ".join(self.rx.get(i,str(i)) for i in g["rx"])+")"} for g in self.pending]
        if user_input:
            self.selected_group = next((g for g in self.pending if g["id"]==user_input["group"]),None)
            if self.selected_group and user_input["operation"]=="delete":
                return await self.async_step_confirm_group_delete()
            return await self.async_step_edit_group()
        return self.async_show_form(step_id="manage_group",data_schema=vol.Schema({vol.Required("group"):SelectSelector(SelectSelectorConfig(options=choices)),vol.Required("operation",default="edit"):SelectSelector(SelectSelectorConfig(options=["edit","delete"]))}))

    async def async_step_confirm_group_delete(self,user_input=None):
        if user_input:
            if not user_input["confirm"]: return await self.async_step_manage_group()
            self.pending = [g for g in self.pending if g["id"]!=self.selected_group["id"]]
            if self.pending: self.groups[self.receiver]=self.pending
            else: self.groups.pop(self.receiver,None)
            return self.save()
        return self.async_show_form(step_id="confirm_group_delete",data_schema=vol.Schema({vol.Required("confirm",default=False):bool}))

    async def async_step_edit_group(self,user_input=None):
        old = self.selected_group or {}
        others = [g for g in self.pending if g["id"]!=old.get("id")]
        used = {i for g in others for i in g["rx"]}
        remaining = {i:n for i,n in self.rx.items() if i not in used}
        errors = {}
        if user_input:
            name = user_input["name"].strip()
            rx = [int(i) for i in user_input["rx"]]
            mode = user_input["mode"]
            if not name or not rx or len(set(rx))!=len(rx) or not set(rx)<=set(remaining) or (mode=="stereo" and len(rx)!=2) or any(g["name"].casefold()==name.casefold() for g in others):
                errors["base"]="invalid_group"
            else:
                group={"id":old.get("id") or uuid4().hex,"name":name,"rx":rx,"mode":mode}
                self.groups[self.receiver]=[group if g["id"]==old.get("id") else g for g in self.pending] if old else self.pending+[group]
                return self.save()
        if not remaining: return self.async_abort(reason="no_devices")
        return self.async_show_form(step_id="edit_group",data_schema=vol.Schema({vol.Required("name",default=old.get("name","")):str,vol.Required("rx",default=[str(i) for i in old.get("rx",[]) if i in remaining]):SelectSelector(SelectSelectorConfig(options=[{"value":str(i),"label":n} for i,n in remaining.items()],multiple=True)),vol.Required("mode",default=old.get("mode","mono")):SelectSelector(SelectSelectorConfig(options=["mono","stereo","multi"]))}),errors=errors)

    async def async_step_edit_profile(self,user_input=None):
        if not self.profiles: return self.async_abort(reason="no_devices")
        if user_input:
            self.old_profile = user_input["name"]
            return await self.async_step_profile()
        return self.async_show_form(step_id="edit_profile",data_schema=vol.Schema({vol.Required("name"):vol.In(list(self.profiles))}))

    async def async_step_metering(self,user_input=None):
        from .identity import identity
        from .api import channels
        current=self.settings.get("metering",{})
        choices=[{"value":identity(d),"label":d["name"]} for d in self.devices.values() if channels(d,"receivers") or channels(d,"transmitters")]
        known={c["value"] for c in choices}
        if user_input is not None:
            self.settings["metering"]=user_input
            return self.save()
        return self.async_show_form(step_id="metering",data_schema=vol.Schema({
            vol.Required("devices",default=[k for k in current.get("devices",[]) if k in known]):SelectSelector(SelectSelectorConfig(options=choices,multiple=True)),
            vol.Required("threshold",default=current.get("threshold",-50)):vol.All(vol.Coerce(float),vol.Range(min=-100,max=0)),
            vol.Required("delay",default=current.get("delay",3)):vol.All(vol.Coerce(float),vol.Range(min=0,max=60)),
        }))

    def save(self):
        return self.async_create_entry(title="",data={**self.settings,"groups":self.groups,"profiles":self.profiles})
