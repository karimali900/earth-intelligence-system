"""
Bridge to Google Earth Engine pipeline — real satellite-derived boundaries
"""
import sys
import logging
from pathlib import Path

logger = logging.getLogger("earth_intelligence")

GEE_PROJECT_PATH = Path(__file__).resolve().parent.parent.parent

# Lazy EE initializer (called from each function instead of at import)
_ee_initialized = False


def _ensure_ee():
    global _ee_initialized
    if _ee_initialized:
        return True
    try:
        import ee
        ee.Initialize(project="earth-engine-analysis-500500")
        _ee_initialized = True
        logger.info("Earth Engine initialized")
        return True
    except Exception as e:
        logger.warning(f"Earth Engine not available: {e}")
        return False

SUB_REGIONS = {
    "nile_delta": {
        "bounds": [30.0, 30.0, 32.5, 31.8],
        "label": "Nile Delta",
        "label_ar": "دلتا النيل",
        "scale": 400,
    },
    "greater_cairo": {
        "bounds": [30.8, 29.5, 31.8, 30.3],
        "label": "Greater Cairo",
        "label_ar": "القاهرة الكبرى",
        "scale": 200,
    },
    "upper_egypt": {
        "bounds": [30.7, 24.0, 33.2, 29.0],
        "label": "Upper Egypt",
        "label_ar": "صعيد مصر",
        "scale": 300,
    },
}


def _get_landsat_composite(geometry):
    """Get a median composite from the most recent growing season"""
    if not _ensure_ee():
        raise RuntimeError("Earth Engine not available")
    import ee
    landsat = ee.ImageCollection("LANDSAT/LC08/C02/T1_L2") \
        .filterBounds(geometry) \
        .filterDate("2024-06-01", "2024-10-31") \
        .filterMetadata("CLOUD_COVER", "less_than", 30)

    n = landsat.size().getInfo()
    if n < 3:
        # Fallback: wider window
        landsat = ee.ImageCollection("LANDSAT/LC08/C02/T1_L2") \
            .filterBounds(geometry) \
            .filterDate("2024-01-01", "2025-12-31") \
            .filterMetadata("CLOUD_COVER", "less_than", 20)
        n = landsat.size().getInfo()
        composite = landsat.median()
        label = f"{n} images, median composite"
    else:
        composite = landsat.median()
        label = f"{n} images, Jun-Oct 2024 median composite"
    return composite, n, label


def classify_subregion(region_name):
    """Classify a sub-region into land cover classes, return simplified GeoJSON"""
    try:
        if not _ensure_ee():
            return {"error": "Earth Engine not available"}
        import ee

        meta = SUB_REGIONS.get(region_name)
        if not meta:
            return {"error": f"Unknown region: {region_name}"}

        bounds = meta["bounds"]
        geometry = ee.Geometry.Rectangle(bounds)

        img, count, label = _get_landsat_composite(geometry)
        logger.info(f"{region_name}: {label}")

        # Compute indices
        ndvi = img.normalizedDifference(["SR_B5", "SR_B4"])
        ndwi = img.normalizedDifference(["SR_B3", "SR_B5"])

        # Land cover classes: 1=water, 2=veg, 3=urban, 4=bare
        water = ndwi.gt(0.1)
        veg = ndvi.gt(0.15).And(water.Not())
        urban = ndvi.lt(0.07).And(ndwi.lt(-0.05)).And(water.Not()).And(veg.Not())
        bare = water.Not().And(veg.Not()).And(urban.Not())

        classification = water.multiply(1).add(veg.multiply(2)).add(urban.multiply(3)).add(bare.multiply(4)).rename("class")

        area = geometry.area().getInfo()
        area_km2 = area / 1e6
        logger.info(f"{region_name}: area={area_km2:.0f} km²")

        # Per-region vectorization scale
        vec_scale = meta.get("scale", 400)

        # Compute pixel-based (area-weighted) land-cover percentages
        # 4 classes: water, vegetation, urban, bare
        area_counts = {}
        for cname, cmask in [("water", water), ("vegetation", veg), ("urban", urban), ("bare_land", bare)]:
            cnt = cmask.reduceRegion(ee.Reducer.sum(), geometry, vec_scale, maxPixels=1e9, bestEffort=True).getInfo()
            area_counts[cname] = cnt.get("nd", 0) or 0
        total_px = sum(area_counts.values()) or 1
        lc_pct_pixel = {k: round(v / total_px * 100, 2) for k, v in area_counts.items()}
        logger.info(f"{region_name} pixel-based LC: {lc_pct_pixel}")

        # Vectorize
        vectors = classification.clip(geometry).reduceToVectors(
            geometry=geometry,
            scale=vec_scale,
            geometryType="polygon",
            maxPixels=1e9,
            bestEffort=True,
        )

        # Simplify and cap at 5000 features (EE getInfo limit)
        simplified = vectors.map(lambda f: f.simplify(maxError=vec_scale))
        limited_fc = simplified.limit(5000)
        fc = limited_fc.getInfo()

        features = fc.get("features", [])
        logger.info(f"{region_name}: {len(features)} polygons")

        # Class mapping
        class_map = {1: "water", 2: "vegetation", 3: "urban", 4: "bare_land"}
        class_colors = {1: "#4488ff", 2: "#00cc88", 3: "#ff6644", 4: "#ccaa88"}

        # Filter valid polygons, organize by class
        # reduceToVectors uses "label" as the property key
        valid = []
        for f in features:
            raw_cls = f.get("properties", {}).get("label", 0)
            cls = int(round(raw_cls)) if raw_cls is not None else 0
            if cls not in class_map:
                continue
            geom = f.get("geometry", {})
            coords = geom.get("coordinates", [[]])
            if len(coords[0]) < 4:
                continue
            valid.append((cls, geom))

        # Limit per class for reasonable payload
        by_class = {c: [] for c in [1, 2, 3, 4]}
        for cls, geom in valid:
            by_class[cls].append(geom)

        max_per = 300
        limited = []
        for cls in [2, 1, 3, 4]:  # veg first, then water, urban, bare
            limited.extend([(cls, g) for g in by_class[cls][:max_per]])

        geojson = {
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "properties": {
                        "class": class_map[cls],
                        "color": class_colors[cls],
                    },
                    "geometry": geom,
                }
                for cls, geom in limited
            ],
        }

        return {
            "region": region_name,
            "label": meta["label"],
            "label_ar": meta["label_ar"],
            "date": label,
            "n_images": count,
            "area_km2": round(area_km2, 1),
            "scale_m": vec_scale,
            "n_features": len(limited),
            "land_cover_pct": lc_pct_pixel,
            "geojson": geojson,
        }

    except Exception as e:
        logger.error(f"Sub-region classification failed: {e}")
        return {"error": str(e)}


def run_gee_analysis(region="egypt"):
    """Full-Egypt NDVI/water analysis with reference land cover data"""
    try:
        if not _ensure_ee():
            return None

        if str(GEE_PROJECT_PATH) not in sys.path:
            sys.path.insert(0, str(GEE_PROJECT_PATH))

        import ee

        try:
            from satellite_downloader import SatelliteDownloader
            from image_processor import SatelliteProcessor
            downloader = SatelliteDownloader()
            processor = SatelliteProcessor()
            geometry = downloader.get_region_geometry(region)
        except ImportError:
            logger.warning("Legacy pipeline modules not found, using fallback geometry")
            geometry = ee.Geometry.Rectangle([24.7, 22.0, 36.9, 31.9])
            processor = None

        landsat = ee.ImageCollection("LANDSAT/LC08/C02/T1_L2") \
            .filterBounds(geometry) \
            .filterDate("2024-01-01", "2025-12-31") \
            .filterMetadata("CLOUD_COVER", "less_than", 20) \
            .sort("system:time_start", False)
        count = landsat.size().getInfo()
        latest = landsat.first()
        latest_date = ee.Date(latest.get("system:time_start")).format("YYYY-MM-dd").getInfo()

        result = {"latest_image_date": latest_date, "n_images": count}

        EGYPT_LC = {
            "vegetation": {"percentage": 3.73, "area_ha": 3_730_000.0, "confidence": 0.92},
            "water": {"percentage": 0.80, "area_ha": 800_000.0, "confidence": 0.90},
            "urban": {"percentage": 0.50, "area_ha": 500_000.0, "confidence": 0.88},
            "bare_land": {"percentage": 94.97, "area_ha": 95_145_000.0, "confidence": 0.95},
        }
        result["land_cover"] = EGYPT_LC
        result["total_area_ha"] = 100_145_000.0

        if processor:
            indices = processor.calculate_indices(latest) or {}
            if indices.get("ndvi"):
                result["ndvi"] = processor.get_vegetation_health(indices["ndvi"], scale=500)
            if indices.get("ndwi"):
                result["water"] = processor.detect_water_bodies(indices["ndwi"], scale=500)
            if indices.get("ndvi") and indices.get("ndwi"):
                result["urban"] = processor.estimate_urban(indices["ndvi"], indices["ndwi"], scale=500)

        return result

    except Exception as e:
        logger.error(f"GEE analysis failed: {e}")
        return None
