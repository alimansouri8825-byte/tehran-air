# TEHRAN AIR

A Persian RTL dashboard for Tehran air quality and weather.

## Shared air-quality data

- The primary air-quality source is the Tehran Air Quality Control Company's official AirNow portal, which publishes live and 24-hour air-quality information from monitoring stations across Tehran: [AirNow Tehran](https://airnow.tehran.ir/) and [the company's portal](https://air.tehran.ir/).
- GitHub Actions checks the official Tehran portals every 15 minutes and publishes a timestamped snapshot to `data/air-quality.json`.
- If the official Tehran portals cannot be reached by the automated runner, the updater uses Open-Meteo Air Quality API as a clearly labelled backup estimate. This fallback is a model estimate, not a reading from a physical monitoring station.
- The dashboard shows the actual source for each snapshot and distinguishes official station measurements from model estimates.
- TEHRAN SCHOOL can read the same published JSON snapshot from the TEHRAN AIR GitHub Pages site.

## Freshness and limitations

The shared snapshot includes UTC and Tehran-local fetch timestamps. Consumers treat data older than 90 minutes as unavailable, not live. The updater does not require a WAQI token and does not use WAQI.

Official station readings can differ between individual stations and from model estimates. This site is informational and is not an official emergency alert service.

## GitHub Pages

In **Settings → Pages**, set **Build and deployment → Source** to **GitHub Actions**. The workflow publishes the site on pushes and on its 15-minute schedule.
