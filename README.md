# TEHRAN AIR

A Persian RTL dashboard for Tehran air quality and weather.

## Shared air-quality data

- Air quality is fetched by GitHub Actions from the Open-Meteo Air Quality API for central Tehran (35.6892, 51.3890).
- The scheduled workflow writes a timestamped snapshot to `data/air-quality.json` every 15 minutes and deploys it with the site.
- TEHRAN SCHOOL reads that public JSON file from the TEHRAN AIR GitHub Pages site, so both dashboards display the same published snapshot.
- The dashboard displays US AQI, European AQI, PM2.5 and PM10 when available.
- These AQI values are model-based estimates, not direct measurements from Tehran municipality monitoring stations. For official station measurements, users can consult [Tehran AirNow](https://airnow.tehran.ir/).

## Freshness and limitations

The shared snapshot includes UTC and Tehran-local fetch timestamps. Consumers should treat data older than 90 minutes as unavailable, not live. If Open-Meteo is unreachable or returns invalid data, the update job fails and does not replace the previous valid snapshot. The website should not label old data as current.

Weather and five-day forecast continue to be requested from Open-Meteo by the browser. Forecast availability and update timing depend on the upstream models. This site is informational and is not an official emergency alert service.

## GitHub Pages

In **Settings → Pages**, set **Build and deployment → Source** to **GitHub Actions**. The workflow publishes the site on pushes and on its 15-minute schedule.
