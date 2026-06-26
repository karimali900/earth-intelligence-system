"""
Configuration module for the Earth Intelligence System
"""
import os
from pathlib import Path
from typing import Dict, List, Optional
from dataclasses import dataclass
from dotenv import load_dotenv

load_dotenv()

@dataclass
class SatelliteConfig:
    """Configuration for satellite data sources"""
    name: str
    resolution: int
    bands: List[str]
    revisit: int  # days
    api_url: Optional[str] = None
    api_key: Optional[str] = None

@dataclass
class ProcessingConfig:
    """Configuration for processing parameters"""
    ndvi_threshold: float = 0.1
    ndwi_threshold: float = 0.2
    ndbi_threshold: float = 0.1
    min_cloud_cover: float = 0.0
    max_cloud_cover: float = 20.0
    confidence_threshold: float = 0.85

@dataclass
class ValidationConfig:
    """Configuration for validation"""
    kappa_threshold: float = 0.80
    overall_accuracy_threshold: float = 0.85
    min_validation_points: int = 100
    confidence_interval: float = 0.95

class Config:
    """Main configuration class"""

    def __init__(self):
        self.base_dir = Path(__file__).parent.parent.parent
        self.data_dir = self.base_dir / "data"
        self.data_dir.mkdir(exist_ok=True)

        self.satellites: Dict[str, SatelliteConfig] = {
            'sentinel2': SatelliteConfig(
                name='Sentinel-2',
                resolution=10,
                bands=['B2', 'B3', 'B4', 'B8'],
                revisit=5,
                api_url=os.getenv('SENTINEL_API_URL', 'https://scihub.copernicus.eu/api/v1'),
                api_key=os.getenv('SENTINEL_API_KEY')
            ),
            'landsat8': SatelliteConfig(
                name='Landsat-8',
                resolution=30,
                bands=['B2', 'B3', 'B4', 'B5'],
                revisit=16,
                api_url=os.getenv('LANDSAT_API_URL', 'https://landsat.usgs.gov/api'),
                api_key=os.getenv('LANDSAT_API_KEY')
            ),
            'modis': SatelliteConfig(
                name='MODIS',
                resolution=250,
                bands=['B1', 'B2'],
                revisit=1,
                api_url=os.getenv('MODIS_API_URL', 'https://modis.gsfc.nasa.gov/api'),
                api_key=os.getenv('MODIS_API_KEY')
            ),
            'sentinel1': SatelliteConfig(
                name='Sentinel-1',
                resolution=20,
                bands=['VV', 'VH'],
                revisit=6
            )
        }

        self.processing = ProcessingConfig(
            max_cloud_cover=float(os.getenv('MAX_CLOUD_COVER', 20.0)),
        )
        self.validation = ValidationConfig()

        # Region configuration for Egypt
        self.egypt_bounds = {
            'west': 22.0,
            'east': 37.0,
            'south': 24.0,
            'north': 32.0
        }

        # Alert thresholds
        self.alerts = {
            'ndvi_change': -0.15,  # 15% decrease
            'water_change': -20.0,  # 20% water loss
            'urban_expansion': 5.0,  # 5% expansion
            'crop_yield_decrease': 10.0  # 10% yield decrease
        }

# Global config instance
config = Config()
