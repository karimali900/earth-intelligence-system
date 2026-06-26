# Earth Intelligence System

Multi-sensor environmental monitoring platform for Egypt. Fuses Landsat-8 satellite data via Google Earth Engine with a bilingual (English/Arabic) dashboard featuring real-time NDVI, water resources, and land-cover classification.

## Features

- **Live GEE analytics** — NDVI statistics, water body monitoring, vegetation health
- **Satellite-derived boundaries** — Pixel-based land-cover classification (water/vegetation/urban/bare) for Nile Delta, Greater Cairo, and Upper Egypt via `reduceToVectors`
- **4 interactive basemaps** — OSM, ESRI Satellite, OpenTopoMap Terrain, CARTO Street
- **Bilingual UI** — English/Arabic with RTL support, persistent language choice
- **Real-time charts** — NDVI trend line + land-cover doughnut chart using Chart.js
- **Region selector** — Switch between Nile Delta, Greater Cairo, Upper Egypt overviews
- **Data export** — CSV download and HTML report generation
- **Dockerized** — FastAPI + Nginx + PostgreSQL + Redis + Prometheus stack

## Quick Start

```bash
# Clone
git clone https://github.com/karimali900/earth-intelligence-system.git
cd earth-intelligence-system

# Create .env from template
cp .env.example .env
# Edit .env with your GEE project name

# Run with Docker
docker compose up -d

# Or run directly
pip install -r requirements.txt
PYTHONPATH=. python src/api/app.py
```

Open http://localhost:5000/dashboard

## Tech Stack

**Backend:** Python 3.12+, FastAPI, Google Earth Engine  
**Frontend:** Leaflet.js, Chart.js, vanilla JS  
**Infrastructure:** Docker, Nginx, PostgreSQL/PostGIS, Redis, Prometheus  

## Project Structure

```
src/
  api/app.py          — FastAPI endpoints
  core/
    gee_bridge.py     — GEE classification & NDVI pipeline
    satellite.py      — Multi-sensor data processing
    config.py         — App configuration
  web/dashboard.html  — Bilingual dashboard
tests/
```

## Environment Variables

See `.env.example` for all required vars. Key ones:

| Variable | Description |
|----------|-------------|
| `GEE_PROJECT` | Google Earth Engine project ID |
| `DATABASE_URL` | PostgreSQL connection string |
| `SECRET_KEY` | FastAPI secret key |
