# TEHRAN AIR
A Persian RTL dashboard for Tehran air quality and weather.

## Data sources
- Air quality: IQAir AirVisual Community API (city-level US AQI, China AQI and current weather fields where available).
- Weather and five-day forecast: Open-Meteo.

## Setup IQAir API
1. Create a free IQAir account and an Air Quality API key: https://dashboard.iqair.com/
2. In this GitHub repository, open **Settings → Secrets and variables → Actions → New repository secret**.
3. Set the name to `IQAIR_API_KEY` and paste the key as its value.
4. Open **Actions → Update Tehran air data → Run workflow** once. The workflow also runs hourly.
5. The key is used only by GitHub Actions and is not included in the public website.

The Community API has request limits and stations update on their own schedules. This site displays the source timestamp and does not invent an AQI value when data is unavailable.

## GitHub Pages
In **Settings → Pages**, set **Build and deployment → Source** to **GitHub Actions**. The Deploy workflow publishes the site on pushes to `main`.

## Notes
Weather is requested from Open-Meteo directly by the browser. Forecast availability and update timing depend on the upstream weather model. This site is informational and is not an official emergency alert service.
