# TEHRAN AIR

A Persian RTL dashboard for Tehran air quality and weather.

## Air-quality data

- The only air-quality data provider is the IQAir AirVisual API: [IQAir Tehran](https://www.iqair.com/air-quality/iran/tehran/tehran).
- The updater requests Tehran city data from the IQAir API every 15 minutes using the `IQAIR_API_KEY` GitHub Actions secret.
- The city endpoint returns a city-level AQI. It must not be described as a reading from one named physical station.
- PM2.5 and PM10 concentrations are displayed only when the API plan returns those fields; otherwise the dashboard shows them as unavailable.
- No Tehran municipal portal, OpenAQ, WAQI, or Open-Meteo air-quality fallback is used.
- If the API key is missing or IQAir is unavailable, the updater leaves the last snapshot untouched. The dashboard's freshness check prevents stale data from being presented as live.
- TEHRAN SCHOOL can read the same published JSON snapshot from the TEHRAN AIR GitHub Pages site.

## Required setup

Create an IQAir AirVisual API key, then add it to the repository as an Actions secret named `IQAIR_API_KEY`:

**Repository → Settings → Secrets and variables → Actions → New repository secret**

Never put the key in `index.html`, a committed file, or a public message.

## Freshness and limitations

The shared snapshot includes UTC and Tehran-local fetch timestamps. Consumers treat data older than 90 minutes as unavailable, not live. IQAir notes that monitoring stations have different update cycles and are generally updated hourly. API data availability and detail depend on the selected API plan.

This site is informational and is not an official emergency alert service.

## GitHub Pages

In **Settings → Pages**, set **Build and deployment → Source** to **GitHub Actions**. The workflow publishes the site on pushes and on its 15-minute schedule.
