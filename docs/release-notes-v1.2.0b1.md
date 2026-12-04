# v1.2.0 beta 1: debug mode

Pre-release for testing. It adds no new device. It makes it possible to see why a device is rejected
and to report problems with a redacted diagnostics file. Follow-up to issue #24.

## Added

- **Rejected devices show their type and model.** When the Air+ cloud setup stops with "model not
  supported", the message and a warning in the Home Assistant log list the model and cloud type that
  your account reports, for example `AC3421/13 (type Water)`. Only those two values are shown, and
  only if they look like model/type strings; names, device IDs, e-mail and tokens never appear.
- **Download diagnostics** (device page or integration page): versions, setup option, cloud type,
  model, connection state, the device's register values and which of them the model mapping does not
  know yet. Account data, device and user IDs, tokens, signing keys, e-mail addresses, serial numbers,
  MAC/IP addresses and Wi-Fi names are redacted.
- If an account has one supported and one unsupported device, the supported one is still offered.

## Tests

- 5 new tests: rejection message and log contain no identifiers, mixed accounts still offer the
  supported device, odd values are never passed through, diagnostics redact identifiers and keep
  register values, diagnostics work without a loaded coordinator. They fail on v1.1.9.
  85 HA tests pass.

## Not included

- PureProtect Water (AC3420, AC3421) is still **not** supported. This beta only collects the values
  needed to add it.
- Pull request #20 (retry setup when the service is unreachable) is not part of this beta because it
  is still a draft.

## Thanks

- **@mitri111**: reported the PureProtect Water models (#24) and volunteered to test.
- **@anschuetz**: AC3210/12 report, test and suggested change (#21, v1.1.9).
- **@autowert66**: DaConnect 403 fix (PR #15, v1.1.7); retry-on-outage PR #20 is under review.
- **@hencar74**, **@Luke2105-Loft59**, **@vraptunovich**, **@ShorMeneses** and earlier contributors are credited in the README.

## Install (pre-release)

In HACS open Philips Air+, enable **Show beta versions** in its menu (⋮ → Redownload), choose
**v1.2.0-beta.1**, restart Home Assistant. Then repeat the Air+ cloud setup once.
