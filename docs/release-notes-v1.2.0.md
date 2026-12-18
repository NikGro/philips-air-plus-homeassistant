# v1.2.0: debug mode and a more robust setup

## Added

- **Rejected devices show their type and model** (issue #24). When the Air+ cloud setup stops with
  "model not supported", the message and a warning in the Home Assistant log list the model and cloud
  type your account reports, for example `AC3421/13 (type Water)`. Only those two values are shown, and
  only if they look like model/type strings; names, device IDs, e-mail and tokens never appear. A
  supported device in the same account is still offered.
- **Download diagnostics** (device page or integration page): versions, setup option, cloud type, model,
  connection state, the device's register values and the registers the model mapping does not know yet.
  Account data, device and user IDs, tokens, signing keys, e-mail addresses, serial numbers, MAC/IP
  addresses and Wi-Fi names are redacted. Please still skim the file before posting it.

## Fixed

- **A temporary Air+ outage no longer asks you to log in again** (PR #20 by @autowert66). A DNS failure,
  a refused connection, a timeout or an HTTP 5xx/429 while authenticating used to be reported as an
  expired login: Home Assistant started a re-authentication flow and left the "Authentication expired"
  repair behind until a reload. These are now treated as "try again later", the entry keeps its
  credentials and Home Assistant retries. If the current token is still valid when an early refresh
  fails, it keeps being used.

## Tests

- 103 HA tests pass (77 in v1.1.8, 80 in v1.1.9, plus 5 for the debug mode and 18 from PR #20). The five
  debug-mode tests fail on v1.1.9.

## Not included

- PureProtect Water (AC3420, AC3421) is **not** supported yet. Issue #24 is waiting for the type/model
  values from a real account; this release makes them visible.

## Thanks

- **@autowert66**: retry-on-outage fix (PR #20), DaConnect 403 fix (PR #15, v1.1.7).
- **@mitri111**: reported the PureProtect Water models (#24) and volunteered to test.
- **@anschuetz**: AC3210/12 report, test and suggested change (#21, v1.1.9; PR #22).
- **@hencar74**: AC2221 report and tests (#16, v1.1.6/v1.1.8).
- **@Luke2105-Loft59**: long-running AC1715/10 tests, DST and deprecation findings (#5).
- **@vraptunovich**, **@ShorMeneses** and earlier contributors are credited in the README.

## Update

Update Philips Air+ to **v1.2.0** in HACS and restart Home Assistant once. If you installed
v1.2.0-beta.1, this replaces it. Existing entries are unchanged.
