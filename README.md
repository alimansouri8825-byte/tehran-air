# TEHRAN AIR

A Persian RTL dashboard for Tehran air quality and weather.

## Air-quality data

- The sole air-quality provider is the public [Open-Meteo Air Quality API](https://open-meteo.com/en/docs/air-quality-api).
- No account, API key, token, or GitHub secret is required.
- The updater requests Tehran coordinates from the CAMS global atmospheric-composition model every 15 minutes.
- AQI, PM2.5, and PM10 are model estimates, not direct measurements from municipal monitoring stations. The global CAMS product has approximately 45 km spatial resolution and follows its model update schedule; running this workflow every 15 minutes does not mean the underlying model is refreshed every 15 minutes.
- No IQAir, Tehran municipal portal, OpenAQ, or WAQI source is used.
- If the API is unavailable, the updater fails rather than inventing values. The dashboard's freshness check prevents stale snapshots from being presented as live.
- TEHRAN SCHOOL can read the same published JSON snapshot from the TEHRAN AIR GitHub Pages site.

## Freshness and limitations

The shared snapshot includes UTC and Tehran-local fetch timestamps. Consumers treat data older than 90 minutes as unavailable, not live. Open-Meteo data is provided as-is and is not an official emergency alert service.

## GitHub Pages

In **Settings → Pages**, set **Build and deployment → Source** to **GitHub Actions**. The workflow publishes the site on pushes and on its 15-minute schedule.
