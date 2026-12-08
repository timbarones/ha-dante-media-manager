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
