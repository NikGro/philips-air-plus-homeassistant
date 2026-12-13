# v1.2.2 beta 4: experimental controls and a useful debug log for AC3420 / AC3421

Pre-release for testing, follow-up to issue #24.

## What the tester's last data showed

- The 13 Dec debug log contained no register values (only polling lines), so it could not show what the app writes. This beta fixes that.
- Temperature, humidity and tank state in Home Assistant matched the device (20.4 C, 50 %, tank OK). The "temperature falls to 0" Michael saw is in the **Philips app charts**; a short empty-tank period in the earlier diagnostics still reported 20.6 C / 51 %. Whether the device stops measuring after a long time without water is not established.
- The constant 20 he remembers is the removed register `D0313B`; it is not a water temperature, and nothing shows that the device heats water.

## Added

- **Debug log of register changes:** with debug logging on, every register that changes and every `desired` value in the shadow is logged (`Air+ shadow update/documents: reported changes={...} desired={...}`). No device IDs or tokens. Change one setting in the app and the log shows exactly which register and value.
- **Experimental controls, disabled by default** (AC3420/AC3421 only; enable them in the entity list): target humidity (30-80 %, step 5), light mode (off / air quality / mood light), key beep (on / off). They write `D03128`, `D03130` and `D03135` the same way power and mode are written. **Not verified on a device:** if a control does nothing, the log line "Air+ experimental write ..." and the following shadow lines show why.
- Every other register stays read-only; the write whitelist is checked per register and value.

## Removed

- The unavailable leftovers of the alpha ("Humidification mode (guess)") can be deleted in Home Assistant.

## Please test

1. Enable one experimental control (Settings, Devices, Philips Air+, entities, show disabled) and change it. Does the device and the app follow? Does the sensor value follow?
2. If not, post the debug log (see issue #24).
