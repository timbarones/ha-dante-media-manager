import aiohttp
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.helpers.aiohttp_client import async_get_clientsession

class DanteConfigFlow(config_entries.ConfigFlow, domain="dante_media_manager"):
    VERSION = 1

    async def async_step_user(self, user_input=None):
        errors = {}
        if user_input is not None:
            url = user_input["url"].rstrip("/")
            try:
                if not url.startswith(("http://", "https://")):
                    raise ValueError("Invalid URL")
                session = async_get_clientsession(self.hass)
                async with session.get(url + "/devices", headers={"Authorization": "Bearer " + user_input["token"]}, timeout=aiohttp.ClientTimeout(total=10)) as response:
                    response.raise_for_status()
                    data = await response.json()
                    if not isinstance(data, dict):
                        raise ValueError("Invalid response")
                await self.async_set_unique_id(url)
                self._abort_if_unique_id_configured()
                return self.async_create_entry(title="Dante Media Manager", data={"url": url, "token": user_input["token"]})
            except (aiohttp.ClientError, TimeoutError, ValueError):
                errors["base"] = "cannot_connect"
        return self.async_show_form(step_id="user", data_schema=vol.Schema({vol.Required("url", default="http://homeassistant.local:1880/dante-media"): str, vol.Required("token"): str}), errors=errors)
