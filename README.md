# Philips Air+ Home Assistant Integration

> **Vibe-coded community project:** this fork is developed largely with AI
> assistance and has not been broadly tested on real hardware. Expect rough
> edges, back up your Home Assistant configuration and report problems with
> redacted logs. The new PureProtect cloud backend has automated tests and a
> verified read-only cloud connection; full control and long-term operation
> still need validation in a real Home Assistant installation.

Fork of [ShorMeneses/philips-airplus-homeassistant](https://github.com/ShorMeneses/philips-airplus-homeassistant),
with additional device support and a separate Air+ cloud connection for
**PureProtect 3200 Series (AC3210/12), 3200i (AC3220/10 / AC3221)**, experimentally **PureProtect Water (AC3420/10, AC3421/13)**, the **900 Series (AC0950/10)**, the **Series 5000 humidifier (HU5710/00, cloud type Stargazer)**, **AC2221/13** (PureProtect Quiet 2200 Series) and the older **Series 4000i (AC4236)** (cloud type AC4236).

## Why two connection paths?

| Device | Setup option | Implementation |
| --- | --- | --- |
| AC1715/10, AC1715/11, AC1715/70, AC0650/10, AC0651/10 | **DaConnect: email + verification code (older devices)** | Original cloud/MQTT backend and mappings in `models.yaml` |
| PureProtect 3200 / 3200i, reported as AC3210/12 / AC3220/10 / Unicorn | **Air+ cloud: email + verification code (recommended)** | Separate Air+ API, automatic token renewal and AWS MQTT shadows |
| AC2221/13, reported as type `Cobra` | **Air+ cloud: email + verification code** | Same Air+ backend and register mapping as the Unicorn models. Confirmed on a real AC2221/13 by a user (issue #16); not tested by the maintainer |

Adding a model to `models.yaml` is enough when discovery and the original MQTT
protocol already work. **AC1715/10** is such a case: its mapping matches the
upstream AC1715/11 configuration. **[@vraptunovich](https://github.com/vraptunovich) contributed this support in
[PR #1](https://github.com/NikGro/philips-air-plus-homeassistant/pull/1)** and
reported successful fan and sensor tests on a real device.

The PureProtect was absent from the original device registry, so a model entry
alone could not connect it. It needed a different login/token flow, device list,
MQTT credentials and message protocol. Both paths still use a simple email-code
setup; no packet capture, PC app or DevTools is required for email login.

## Install or update

1. Add `https://github.com/NikGro/philips-air-plus-homeassistant` in HACS as a
   custom repository, category **Integration**.
2. Install/update **Philips Air+** to [v1.2.0](https://github.com/NikGro/philips-air-plus-homeassistant/releases/tag/v1.2.0)
   and restart Home Assistant.
3. Open **Settings → Devices & services → Add integration → Philips Air+**.
4. Choose the device-specific option above, enter your Philips account email
   and its six-digit verification code, then select the linked purifier.

**Existing AC1715/10 entries:** keep the old email-login entry; updating and
restarting should load the added mapping. **Unsuccessful PureProtect entries
from v1.0.x:** remove that entry and add it again through **Air+ cloud**.
Existing entries retain their original backend when updated. OAuth PKCE remains
available as an advanced legacy alternative.

For manual installation, copy `custom_components/philips_airplus` into your
HA configuration's `custom_components` directory and restart. The purifier must
already be linked to the same account in the official app.

## Features and limits

Fan on/off and preset modes, PM2.5, fan level and filter-life sensors; allergen
index where supported. The new Air+ backend obtains fresh signed credentials on
reconnect and displays reported device state rather than assuming a command was
executed. Filter resets and standby monitoring are not exposed for Unicorn until
their commands are verified; legacy devices retain their configured features.

Air+ setup retrieves a signing value from a pinned, SHA-256-verified research
reference and stores it with the account identifier in the local HA config entry.
GitHub raw content must be reachable during setup; runtime uses Philips/Gigya
HTTPS and regional AWS IoT on port 443. This backend keeps JWTs and signed URLs
in memory. Treat configuration backups as account-sensitive.

### Series 4000i (AC4236) on the Air+ cloud

The AC4236 (sold as Series 4000i) is linked to the Air+ app, but its cloud shadow uses the keys of the
older CoAP devices (`pwr`, `mode`, `om`, `pm25`, `iaql`, `fltsts0`, ...) instead of
`D03xxx` registers. With the Air+ cloud option it gets:

| Entity | Shadow keys | Notes |
|---|---|---|
| Fan | `pwr`, `mode`, `om` | Presets Auto, Sleep, Allergy Sleep, Speed1, Speed2, Turbo. The speed slider steps through Sleep, Speed1, Speed2 and Turbo. |
| PM2.5, allergen index, TVOC | `pm25`, `iaql`, `tvoc` | |
| Pre-filter, HEPA filter, active carbon filter | `fltsts0/1/2`, `flttotal0/1/2` | Percentage and hours left. A filter slot that reports `65535` or type `none` is empty; its sensors appear once it reports values. |
| Error code | `err` | Shown as a hex code. The meaning of the codes is not known. |
| Wi-Fi signal | `rssi` | dBm |
| Child lock, display light | `cl`, `uil` | Switches |
| Display brightness | `aqil` | Select with 0, 25, 50, 75 and 100 %. A value set in the app, such as 10, is shown as an extra option. |
| Preferred index | `ddp` | Allergen index (`0`), PM2.5 (`1`), gas/TVOC (`2`) |

Mode, speed, switch and brightness values come from the AC4236 class and its
`PhilipsGenericFan` base class in
[philips-airpurifier-coap](https://github.com/kongo09/philips-airpurifier-coap).
The `ddp` values come from its map for models with a gas sensor, because the
AC4236 reports and accepts `2`. The integration only writes the keys and values
listed in the model profile and rejects anything else before publishing.

### Air+ cloud models without a mapping

A cloud model without a mapping no longer stops the setup. It is added read-only
with a "Raw data" diagnostic sensor and with the shadow messages in the debug log.
Both show the same as the diagnostics file: only fields and values on the allow
list in `redact.py`. Other fields are counted, their names and values are not shown.
Attach the integration diagnostics to an issue so the model can be mapped.
Keep the sensor enabled: with all entities disabled the integration does not
connect and the diagnostics hold no shadow. Once a later version maps the model,
the Raw data sensor is removed.

## Testing and troubleshooting

**Known behaviour, AC2221/13:** with preset Speed5 the device reports fan level 18, the same value as Turbo, and Medium reports 3. The `fan_level` sensor is therefore ambiguous for Speed5; the preset itself (register `D0310C`) is unambiguous.

For **AC1715/10**, use **DaConnect**, then check fan/preset controls and compare
sensor values with the official app. The new Air+ option adds models it has no
mapping for in read-only mode; that does not disprove the AC1715 mapping. Filter
resets are not needed for testing.

**Debug mode (v1.2.0 and newer):**
- **Model without a mapping:** The Air+ cloud setup adds it in read-only mode (older versions stop with "not supported") and the Home Assistant log (warning level) lists the model and cloud type your account reports, for example `AC3421/13 (type Water)`. Copy that line into your issue. Only these two values are shown; no names, IDs or account data.
- **Diagnostics file:** After setup, open the device (or **Settings → Devices & services → Philips Air+ → ⋮**) and choose **Download diagnostics**. The file contains versions, setup option, cloud type, model, connection state and the reviewed fields of the device state (allow list in `redact.py`) with their values. Other fields are only counted. Config entry data and options are not included. Please still skim it before posting.

When reporting a problem, include the integration/HA versions, selected setup
option, exact error, and whether the device is missing from discovery, has no
entities, or has incorrect/unavailable values. For a short reproduction, set these
loggers to `debug` via **Developer tools → Actions → `logger.set_level`**, reload
and reproduce once, then restore `info`:

```yaml
action: logger.set_level
data:
  custom_components.philips_airplus.model_manager: debug
  custom_components.philips_airplus.coordinator: debug
  custom_components.philips_airplus.mqtt_client: debug
```

Useful excerpts include model identification (`ctn`), connection/entity errors
and relevant Config/Status/filter-port properties before/after one power or mode
change. **Redact account/device IDs, emails, serials, MAC/IP values, tokens,
Authorization/Signature headers, client IDs and signed URL queries.** Keep model
names, property keys and sensor/mode values.

See [AC1715/10 feedback and test instructions](https://github.com/NikGro/philips-air-plus-homeassistant/issues/2)
and [PureProtect research/read-only diagnostics](docs/ac3221-cloud-investigation.md).
The exact Google Home server interface and a firmware download are not established.

## Development and credits

CI runs 103 protocol/integration tests with Home Assistant 2026.10.1 and 10 offline
diagnostic tests, plus the PowerShell self-test. DaConnect regressions include
real Paho threads connected only to a loopback MQTT fixture; other tests use
synthetic identifiers and mock transports. They do not control a real purifier.
See [v1.2.2 beta 10 notes](docs/release-notes-v1.2.2b10.md), [v1.2.2 beta 9 notes](docs/release-notes-v1.2.2b9.md), [v1.2.2 beta 8 notes](docs/release-notes-v1.2.2b8.md), [v1.2.2 beta 7 notes](docs/release-notes-v1.2.2b7.md), [v1.2.2 beta 6 notes](docs/release-notes-v1.2.2b6.md), [v1.2.2 beta 5 notes](docs/release-notes-v1.2.2b5.md), [v1.2.2 beta 4 notes](docs/release-notes-v1.2.2b4.md), [v1.2.2 beta 3 notes](docs/release-notes-v1.2.2b3.md), [v1.2.2 beta 2 notes](docs/release-notes-v1.2.2b2.md), [v1.2.2 beta 1 notes](docs/release-notes-v1.2.2b1.md), [v1.2.1 notes](docs/release-notes-v1.2.1.md), [v1.2.0 notes](docs/release-notes-v1.2.0.md), [v1.2.0 beta 1 notes](docs/release-notes-v1.2.0b1.md), [v1.1.9 notes](docs/release-notes-v1.1.9.md), [v1.1.8 notes](docs/release-notes-v1.1.8.md), [v1.1.7 notes](docs/release-notes-v1.1.7.md), [v1.1.6 notes](docs/release-notes-v1.1.6.md), [v1.1.5 notes](docs/release-notes-v1.1.5.md), [v1.1.4 notes](docs/release-notes-v1.1.4.md), [v1.1.3 notes](docs/release-notes-v1.1.3.md), [v1.1.2 notes](docs/release-notes-v1.1.2.md) and [v1.1.1 lifecycle fixes and testing instructions](docs/release-notes-v1.1.1.md).

Thanks to **@ShorMeneses** for the original integration, **@vraptunovich** for
AC1715/10 support, **@autowert66** for finding and fixing the DaConnect 403
([PR #15](https://github.com/NikGro/philips-air-plus-homeassistant/pull/15)) and for the retry-on-outage fix
([PR #20](https://github.com/NikGro/philips-air-plus-homeassistant/pull/20)),
**@hencar74** for the AC2221 report and tests
([#16](https://github.com/NikGro/philips-air-plus-homeassistant/issues/16)),
**@mitri111** for the PureProtect Water report, for testing every beta and for the mood light and target humidity findings
([#24](https://github.com/NikGro/philips-air-plus-homeassistant/issues/24)),
**@droebbel** for the Series 5000 humidifier (HU5710/00) report, the detailed device logs and the first code proposal
([#36](https://github.com/NikGro/philips-air-plus-homeassistant/issues/36)),
**@juanalcp** for the 900 Series (AC0950/10) support, tested on his own device
([PR #38](https://github.com/NikGro/philips-air-plus-homeassistant/pull/38)),
**@PawelKozarzewski** for the temperature and humidity sensors
([PR #28](https://github.com/NikGro/philips-air-plus-homeassistant/pull/28)),
**@anschuetz** for the AC3210/12 report and test
([#21](https://github.com/NikGro/philips-air-plus-homeassistant/issues/21)),
**@Luke2105-Loft59** for the long-running AC1715/10 test reports and the DST and deprecation finds
([#5](https://github.com/NikGro/philips-air-plus-homeassistant/issues/5)), @vkostakos, @markusstephany, @rgpublic and @renaudallard for
prior contributions. The new login also uses research from
[kwesolowski/node-red-contrib-philips-airplus](https://github.com/kwesolowski/node-red-contrib-philips-airplus).
See [third-party notices](tools/THIRD_PARTY_NOTICE.md) and [LICENSE](LICENSE).
