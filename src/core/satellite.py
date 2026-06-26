"""
Satellite data processing module with multi-sensor fusion
"""
import numpy as np
from shapely.geometry import box
from datetime import datetime
from typing import Dict, List, Optional
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class MultiSatelliteAnalyzer:
    """
    Handles multi-satellite data acquisition and processing
    """

    def __init__(self, config):
        self.config = config
        self.region_bounds = config.egypt_bounds

    def create_aoi(self):
        """Create Area of Interest polygon for Egypt"""
        return box(
            self.region_bounds['west'],
            self.region_bounds['south'],
            self.region_bounds['east'],
            self.region_bounds['north']
        )

    def calculate_indices(self, bands: Dict[str, np.ndarray]) -> Dict[str, np.ndarray]:
        """
        Calculate spectral indices with proper validation
        """
        indices = {}

        # NDVI (Normalized Difference Vegetation Index)
        nir = bands.get('B8' if 'B8' in bands else 'B5')
        red = bands.get('B4' if 'B4' in bands else 'B3')

        if nir is not None and red is not None:
            # Avoid division by zero
            ndvi = np.divide(
                (nir - red),
                (nir + red),
                where=(nir + red) != 0,
                out=np.zeros_like(nir)
            )
            # Clip to valid range
            indices['ndvi'] = np.clip(ndvi, -1.0, 1.0)

        # NDWI (Normalized Difference Water Index)
        green = bands.get('B3' if 'B3' in bands else 'B2')
        if nir is not None and green is not None:
            ndwi = np.divide(
                (green - nir),
                (green + nir),
                where=(green + nir) != 0,
                out=np.zeros_like(green)
            )
            indices['ndwi'] = np.clip(ndwi, -1.0, 1.0)

        # NDBI (Normalized Difference Built-up Index)
        swir = bands.get('B11' if 'B11' in bands else 'B6')
        if swir is not None and nir is not None:
            ndbi = np.divide(
                (swir - nir),
                (swir + nir),
                where=(swir + nir) != 0,
                out=np.zeros_like(swir)
            )
            indices['ndbi'] = np.clip(ndbi, -1.0, 1.0)

        return indices

    def classify_pixel(self, indices: Dict[str, np.ndarray]) -> np.ndarray:
        """
        Multi-index classification to avoid overlap
        """
        ndvi = indices.get('ndvi', np.zeros_like(indices.get('ndwi', np.array([]))))
        ndwi = indices.get('ndwi', np.zeros_like(ndvi))
        ndbi = indices.get('ndbi', np.zeros_like(ndvi))

        # Initialize classification array
        classification = np.zeros_like(ndvi, dtype=np.int32)

        # Water: NDWI > threshold
        water_mask = ndwi > self.config.processing.ndwi_threshold
        classification[water_mask] = 1  # Water

        # Vegetation: NDVI > threshold (and not water)
        veg_mask = (ndvi > self.config.processing.ndvi_threshold) & ~water_mask
        classification[veg_mask] = 2  # Vegetation

        # Urban/Built: NDBI > threshold (and not water/vegetation)
        urban_mask = (ndbi > self.config.processing.ndbi_threshold) & ~water_mask & ~veg_mask
        classification[urban_mask] = 3  # Urban

        # Bare Land: all other pixels
        classification[~(water_mask | veg_mask | urban_mask)] = 4  # Bare Land

        return classification

    def calculate_area(self, classification: np.ndarray, pixel_size: float) -> Dict[str, float]:
        """
        Calculate area in hectares for each land cover class
        """
        unique, counts = np.unique(classification, return_counts=True)

        # Pixel area in hectares (assuming pixel_size in meters)
        pixel_area_ha = (pixel_size ** 2) / 10000  # Convert m² to hectares

        areas = {}
        class_names = {
            1: 'water',
            2: 'vegetation',
            3: 'urban',
            4: 'bare_land'
        }

        for cls, count in zip(unique, counts):
            if cls in class_names:
                areas[class_names[cls]] = count * pixel_area_ha

        total = sum(areas.values())

        # Calculate percentages
        percentages = {
            name: (area / total * 100) if total > 0 else 0
            for name, area in areas.items()
        }

        return {
            'areas_ha': areas,
            'percentages': percentages,
            'total_ha': total
        }

class DataValidator:
    """
    Validation framework for ensuring data quality
    """

    def __init__(self, config):
        self.config = config

    def calculate_kappa(self, predicted: np.ndarray, actual: np.ndarray) -> float:
        """
        Calculate Cohen's Kappa coefficient for accuracy assessment
        """
        from sklearn.metrics import cohen_kappa_score

        # Flatten arrays if they are 2D
        if predicted.ndim > 1:
            predicted = predicted.flatten()
        if actual.ndim > 1:
            actual = actual.flatten()

        # Remove invalid pixels (where actual is 0)
        valid_mask = actual > 0
        predicted = predicted[valid_mask]
        actual = actual[valid_mask]

        return cohen_kappa_score(predicted, actual)

    def generate_accuracy_report(self, predictions: np.ndarray,
                                 ground_truth: np.ndarray,
                                 class_names: List[str]) -> Dict:
        """
        Generate a comprehensive accuracy assessment
        """
        from sklearn.metrics import confusion_matrix, accuracy_score

        # Flatten arrays
        pred_flat = predictions.flatten()
        truth_flat = ground_truth.flatten()

        # Remove invalid pixels
        valid_mask = (pred_flat > 0) & (truth_flat > 0)
        pred_valid = pred_flat[valid_mask]
        truth_valid = truth_flat[valid_mask]

        # Calculate metrics
        overall_accuracy = accuracy_score(truth_valid, pred_valid)
        kappa = self.calculate_kappa(pred_valid, truth_valid)

        # Per-class accuracy
        confusion = confusion_matrix(truth_valid, pred_valid)
        class_accuracy = {}

        for i, name in enumerate(class_names):
            if i < len(confusion):
                # Producer accuracy (correctly classified / total in class)
                total = confusion[:, i].sum() if confusion.shape[1] > i else 0
                correct = confusion[i, i] if confusion.shape[0] > i else 0
                class_accuracy[name] = correct / total if total > 0 else 0

        # Confidence interval (95%)
        n = len(pred_valid)
        se = np.sqrt((overall_accuracy * (1 - overall_accuracy)) / n) if n > 0 else 0
        ci_95 = 1.96 * se  # z-score for 95% confidence

        return {
            'overall_accuracy': round(overall_accuracy, 4),
            'kappa_coefficient': round(kappa, 4),
            'class_accuracy': {k: round(v, 4) for k, v in class_accuracy.items()},
            'confidence_interval': {
                'lower': round(max(0, overall_accuracy - ci_95), 4),
                'upper': round(min(1, overall_accuracy + ci_95), 4)
            },
            'sample_size': n,
            'confusion_matrix': confusion.tolist() if confusion.size > 0 else []
        }
