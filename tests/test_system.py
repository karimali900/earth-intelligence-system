"""
Comprehensive test suite for Earth Intelligence System
"""
import unittest
import numpy as np
from datetime import datetime
from pathlib import Path
import sys

sys.path.append(str(Path(__file__).parent.parent))

from src.core.satellite import MultiSatelliteAnalyzer, DataValidator
from src.core.config import config

class TestSatelliteProcessing(unittest.TestCase):
    """Test satellite data processing"""

    def setUp(self):
        self.analyzer = MultiSatelliteAnalyzer(config)
        self.validator = DataValidator(config)

        # Create sample data
        self.sample_bands = {
            'B2': np.random.rand(10, 10) * 0.5,
            'B3': np.random.rand(10, 10) * 0.5,
            'B4': np.random.rand(10, 10) * 0.5,
            'B8': np.random.rand(10, 10) * 0.8 + 0.2,
            'B11': np.random.rand(10, 10) * 0.6
        }

    def test_ndvi_calculation(self):
        """Test NDVI calculation"""
        indices = self.analyzer.calculate_indices(self.sample_bands)
        self.assertIn('ndvi', indices)
        self.assertEqual(indices['ndvi'].shape, (10, 10))
        self.assertTrue(np.all(indices['ndvi'] <= 1.0))
        self.assertTrue(np.all(indices['ndvi'] >= -1.0))

    def test_land_cover_classification(self):
        """Test land cover classification"""
        indices = self.analyzer.calculate_indices(self.sample_bands)
        classification = self.analyzer.classify_pixel(indices)

        self.assertEqual(classification.shape, (10, 10))
        unique_classes = np.unique(classification)
        self.assertTrue(np.all(unique_classes >= 1))
        self.assertTrue(np.all(unique_classes <= 4))

    def test_area_calculation(self):
        """Test area calculation"""
        classification = np.ones((100, 100), dtype=np.int32)
        classification[:50, :50] = 2
        classification[50:, 50:] = 3

        areas = self.analyzer.calculate_area(classification, pixel_size=10)

        self.assertIn('percentages', areas)
        self.assertIn('areas_ha', areas)
        self.assertIn('total_ha', areas)
        self.assertAlmostEqual(areas['total_ha'], 100.0, delta=1.0)

class TestValidation(unittest.TestCase):
    """Test validation framework"""

    def setUp(self):
        self.validator = DataValidator(config)

        # Create sample data
        self.predicted = np.array([1, 1, 2, 2, 3, 3, 4, 4, 1, 2])
        self.actual = np.array([1, 1, 2, 3, 3, 3, 4, 4, 1, 2])

    def test_kappa_calculation(self):
        """Test Kappa coefficient calculation"""
        kappa = self.validator.calculate_kappa(self.predicted, self.actual)
        self.assertGreaterEqual(kappa, 0.5)
        self.assertLessEqual(kappa, 1.0)

    def test_accuracy_report(self):
        """Test accuracy report generation"""
        report = self.validator.generate_accuracy_report(
            self.predicted,
            self.actual,
            ['water', 'vegetation', 'urban', 'bare_land']
        )

        self.assertIn('overall_accuracy', report)
        self.assertIn('kappa_coefficient', report)
        self.assertIn('class_accuracy', report)
        self.assertIn('confidence_interval', report)
        self.assertGreater(report['overall_accuracy'], 0.5)
        self.assertGreater(report['kappa_coefficient'], 0.5)

if __name__ == '__main__':
    unittest.main()
