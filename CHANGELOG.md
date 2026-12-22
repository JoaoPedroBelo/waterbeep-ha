# Changelog

All notable changes to this project are documented here. The format is based on
[Keep a Changelog](https://keepachangelog.com/en/1.0.0/) and this project adheres
to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.4.6]

### Fixed
- With debug logging on, every failed poll now says what the Waterbeep site
  answered, not only the first one. Home Assistant only logs the first failure.

## [0.4.5]

### Fixed
- When the Waterbeep site answers without its login form (maintenance or an error
  page), the integration no longer takes it for a wrong password and stops until you
  sign in again. It keeps trying twice a day and recovers by itself when the site is
  back. The log now says what the site answered.
  Not yet seen recovering from a real outage.

## [0.4.4]

### Security
- **The account User Code (a Portuguese NIF) no longer appears in the integration's
  title.** Home Assistant writes that title to its own log when the setup fails,
  for example when Waterbeep asks for a two-factor code, so the full number could
  end up in a shared log. The title now shows only the last three digits. Existing
  installations are updated on the next start; a title you chose yourself is not
  touched. If you have shared a Home Assistant log, check it for
  `Waterbeep (<your NIF>)`.

## [0.4.3]

### Fixed
- **Water dashboard stopped receiving new days on Home Assistant 2026.12.**
  Home Assistant 2026.12 rejects external statistics that do not set
  `mean_type` and `unit_class`, so the daily `waterbeep:consumption` import
  failed with a "Failed to import Waterbeep consumption statistics" warning.
  The import now sets both on Home Assistant 2025.11 and newer, and keeps the
  old `has_mean` key on older versions (#17, thanks @gjohansson-ST). The
  sensors were not affected.
  Checked against Home Assistant 2026.12.0's own validation code; not yet
  tested end to end with a real account.

## [0.4.2]

### Security
- **The account User Code (a Portuguese NIF) is no longer written to the logs in
  full.** The four `debug`-level login/2FA messages now mask it to the last three
  digits, so enabling debug logging or sharing a log to get support no longer
  exposes the identifier.

### Fixed
- **Documentation described entities the integration does not ship.** The README,
  `docs/ARCHITECTURE.md` and `info.md` claimed a sixth `total_increasing` "Total
  Consumption" sensor and, in `info.md`, litre units and an hourly interval. The
  integration ships five sensors (none `total_increasing`) and feeds the
  Energy/Water dashboard through the `waterbeep:consumption` external statistic;
  the docs now match.

### Changed
- **`hacs.json`**: added `"country": "PT"` (the integration only serves
  Aquamatrix/EPAL customers in Portugal) and raised the Home Assistant floor to
  `2026.3.0`, the first version that reads the in-tree `brand/` images.
- Removed the duplicate `custom_components/waterbeep/hacs.json`, which was
  installed into the component directory but never read.

## [0.4.1]

### Fixed
- **The automatic 2FA of v0.4.0 never actually ran.** Two separate faults, both
  confirmed against the live service:
  - A login that re-renders the login form was treated as "wrong password", but
    it is not: stale cookies make Waterbeep serve the plain login page instead
    of the two-factor challenge. The poll therefore failed with
    `Login rejected - check UserCode and Password` and never raised the
    challenge the automatic path keys off — while the very same stored
    credentials produced a challenge seconds later. The login is now retried
    once with a cleared cookie jar before any auth failure is declared, and the
    rejected response is logged (URL, 2FA markers, body length) so a future
    variant is diagnosable.
  - The reauth path still demanded a click. The "where should the code be sent"
    picker was shown *before* any attempt to read the inbox, so a reauth
    triggered by a failed poll — exactly the case that has to complete
    unattended — stalled waiting for a human. With the Resend inbox configured
    and an email channel on offer, that channel is now chosen without a prompt;
    the picker still appears when the feature is off or only SMS is available.

  Verified end to end in production: challenge → code requested by email → read
  from the Resend inbox → submitted → poll resumed, in 11 seconds, no
  interaction.

## [0.4.0]

### Added
- **Optional unattended two-factor codes.** Waterbeep's risk-based 2FA used to
  stop the twice-daily poll until someone typed the one-time code into the
  reauth prompt. Configure a [Resend](https://resend.com) API key and forward
  the Waterbeep code email to a Resend inbound address, and the integration now
  requests the code by email, reads it back through Resend's *Received emails*
  API, and clears the challenge itself — no prompt, no interaction.
  - **Pull-based**: Home Assistant polls the Resend API, so it never needs to be
    reachable from the internet (Resend's `email.received` webhook is unused).
  - Only mail newer than the moment the code was requested is accepted, so an
    earlier attempt's code can never be replayed; the wait is capped at 3 min.
  - Every failure path (no email, rejected key, Resend outage, SMS-only
    challenge) degrades to the existing "enter the code" prompt.
  - Opt-in and reversible: the API key can be entered at setup or later via
    **Configure**, and clearing it switches the feature back off. Optional
    `from` / `to` filters narrow which inbound mail is considered.
- An **options flow** (**Settings → Devices & Services → Waterbeep →
  Configure**) for the settings above; changing them reloads the entry.

## [0.3.2]

### Fixed
- Requesting the 2FA one-time code failed with "Failed to reach the Waterbeep
  service" (the v0.2.2 fix addressed a different, non-root cause). The server
  binds the 2FA challenge to its ASP.NET session cookie, and the reauth flow
  logs in when the flow is *created* — by the time the user picks a delivery
  channel that session has expired, and `SubmitContact` against the dead
  session makes Waterbeep return HTTP 500. The flow now re-issues the challenge
  (fresh session cookies + `Token`/`EntityCode`) immediately before requesting
  the code.
- 2FA send/submit failures now log the underlying HTTP error (previously
  swallowed), so future issues are diagnosable from the HA log.

## [0.3.1]

### Fixed
- Recent days could be stuck at 0 on the Energy dashboard. Waterbeep publishes a
  day's total with a delay, so a day can still read 0 shortly after it closes and
  fill in later. The importer used a forward-only cursor: it locked a day in on
  first sight (0 included) and never revisited it, so late-arriving values were
  lost. It now re-imports a trailing 7-day window on every poll — anchored on the
  cumulative sum of the last stable day so history stays monotonic — letting late
  values overwrite the earlier 0s.

## [0.3.0]

### Fixed
- The Energy/Water dashboard now matches the official Waterbeep chart day-for-day.
  Previously the `Total Consumption` sensor fed the dashboard a live
  `total_increasing` value, but Waterbeep data is **backdated** — so every day's
  usage was attributed to the poll hour, collapsing the daily distribution into a
  single spike. Consumption is now imported as a long-term **external statistic**
  (`waterbeep:consumption`), timestamped at each day's local midnight, so history
  is placed on the correct days (the full 30-day window on a fresh install, with
  no import spike).

### Changed
- **Breaking:** the `Total Consumption` sensor has been removed. Point the
  Energy dashboard's water source at the **Waterbeep Consumption**
  (`waterbeep:consumption`) statistic instead. The informative Daily / 7-Day /
  30-Day / Monthly / Per-Capita sensors are unchanged.
- The integration now depends on the `recorder` (required for statistics import).

## [0.2.2]

### Fixed
- Two-factor verification no longer fails with "Failed to reach the Waterbeep
  service" when picking a delivery channel. The `SubmitContact`/`SubmitOTP`
  requests now carry the antiforgery `__RequestVerificationToken` scraped from
  the challenge page — like every other request on the site — instead of being
  rejected with HTTP 400. The config flow also logs the underlying error so a
  genuine connection failure is diagnosable from the Home Assistant log.

## [0.2.1]

### Changed
- Re-authentication now reuses the stored password automatically and goes
  straight to the two-factor code step. The password form only appears if the
  stored password is actually rejected — no more redundant password prompt on a
  routine 2FA re-verification.

## [0.2.0]

### Added
- Two-factor authentication support. Waterbeep now enforces risk-based 2FA: a
  login from an untrusted IP is challenged with a one-time code (SMS or email).
  The integration surfaces this through Home Assistant's re-authentication flow —
  pick a delivery channel, then enter the 6-digit code — and re-trusts the
  connection so twice-daily polling resumes.

### Changed
- Authentication and 2FA failures now raise `ConfigEntryAuthFailed`, so Home
  Assistant prompts for re-authentication instead of retrying silently.

### Fixed
- Setup no longer crashes with a misleading "no antiforgery token on the landing
  page" error when Waterbeep challenges the login with 2FA.

## [0.1.1]

### Added
- Local brand images (`brand/icon.png`, `icon@2x.png`, `logo.png`, `logo@2x.png`)
  served directly by Home Assistant 2026.3+.

## [0.1.0]

### Added
- Initial scaffold of the Waterbeep (EPAL) Home Assistant integration.
- Cloud-polling `DataUpdateCoordinator` architecture (mirrors the BMW Wallbox integration).
- `api.py` client: ASP.NET Core antiforgery + cookie-session login flow
  (`Account/Login`) and `Dashboard/GetLastSevenDaysChart` AJAX call.
- Config flow (User Code + Password) validated by a live login, plus options
  flow for the update interval.
- Sensors: Daily Consumption, 7-Day Consumption. Binary sensor: Service Available.
- English and Portuguese translations.
- CI: tests, HACS + hassfest validation, release workflows.

### TODO
- Capture real response bodies to finalise field mapping (see
  `custom_components/waterbeep/docs/API.md`).
- Add meter index (m³), 30-day, per-person, billing and leak sensors once their
  endpoints are captured.
