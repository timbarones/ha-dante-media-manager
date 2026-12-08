# Dante Media Manager

Custom Home Assistant integration for NetAudio Dante routing. Version 2.0.1 communicates directly with NetAudio; Node-RED and MQTT are not required.

## Installation
Add this repository as a custom integration repository in HACS or a compatible Marketplace repository installer. Install and restart Home Assistant. Add Dante Media Manager under Devices & services.

Enter the NetAudio API URL (HTTPS port 4781). Certificate verification defaults to enabled. Disable it only for a trusted local self-signed endpoint. If upgrading an existing 2.0.0 config entry, remove that entry and configure it again.

## Routing
One media player per receiver. Selecting a source routes the same transmitter channel to every receiver channel. Geen verbinding removes all subscriptions. Aangepast indicates mixed routing. No writes on startup. Updates poll every five seconds. Commands are serialized within each config entry. A failed multi-channel change may leave partial routing; inspect the routing attribute. No volume control, stereo profiles, SSE or configurable groups yet.

## Status
Experimental; live Home Assistant and NetAudio testing pending. Not an official Audinate integration.
