# TEHRAN AIR
A Persian RTL dashboard for Tehran air quality and weather.

## Data sources
- Air quality: Open-Meteo Air Quality API, requested directly by the browser. No API key or GitHub secret is required.
- Weather and five-day forecast: Open-Meteo Forecast API.

## Air-quality data note
The displayed US AQI and European AQI are model-based estimates from Open-Meteo, not direct measurements from Tehran municipality monitoring stations. PM2.5 is shown as a concentration alongside the AQI. For official station measurements, users can consult [Tehran AirNow](https://airnow.tehran.ir/).

The dashboard does not invent an AQI value when the upstream service is unavailable. The page refreshes air-quality data every 30 minutes and also supports manual refresh.

## GitHub Pages
In **Settings → Pages**, set **Build and deployment → Source** to **GitHub Actions**. The Deploy workflow publishes the site on pushes to `main`.

## Notes
Weather and air-quality data are requested from Open-Meteo directly by the browser. Forecast availability and update timing depend on the upstream models. This site is informational and is not an official emergency alert service.
