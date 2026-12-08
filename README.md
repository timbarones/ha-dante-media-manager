# Dante Media Manager

Current stable version: **2.0.4**. Unofficial Home Assistant integration for NetAudio Dante routing. No Node-RED or MQTT required.

## Installation
Add this repository as a custom integration repository in HACS or a compatible Marketplace repository installer. Install, restart Home Assistant and add Dante Media Manager under Devices & services. Enter the NetAudio API URL (HTTPS port 4781). Disable certificate verification only for a trusted local self-signed endpoint.

## Features
- Receiver media players, configurable channel groups and source profiles.
- Device diagnostics, optional RX/TX metering and peak hold. Passive metering values may be estimates.
- Dante Mushroom Card with visual editor, live channel labels, source buttons and optional dropdown.
- Modular entity controls, touch sliders, conditional locking and state colors.
- Automatic versioned dashboard resource synchronization in Lovelace storage mode; YAML resources remain manual.

## Notes
Routing is polled and changes are verified; multi-channel changes are not atomic. Dashboard locking is not a backend authorization mechanism. Stable 2.0.4 is promoted from beta.5.6 without functional changes; not all features have been independently live-tested. Not an official Audinate integration.
