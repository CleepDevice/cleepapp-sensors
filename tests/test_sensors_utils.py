import unittest

from backend.sensorsutils import SensorsUtils


class SensorsUtilsTests(unittest.TestCase):

    def test_sensorsutils_convert_temperatures_from_celsius(self):
        (c,f) = SensorsUtils.convert_temperatures_from_celsius(20, 0, SensorsUtils.TEMP_CELSIUS)
        self.assertEqual(c, 20, 'Celsius is invalid')
        self.assertEqual(f, 68, 'Fahrenheit is invalid')

        (c,f) = SensorsUtils.convert_temperatures_from_celsius(22, 8, SensorsUtils.TEMP_CELSIUS)
        self.assertEqual(c, 30, 'Celsius is invalid')
        self.assertEqual(f, 86, 'Fahrenheit is invalid')

        (c,f) = SensorsUtils.convert_temperatures_from_celsius(20, 10, SensorsUtils.TEMP_FAHRENHEIT)
        self.assertEqual(c, 25.56, 'Celsius is invalid')
        self.assertEqual(f, 78, 'Fahrenheit is invalid')

    def test_sensorsutils_convert_temperatures_from_fahrenheit(self):
        (c,f) = SensorsUtils.convert_temperatures_from_fahrenheit(68, 0, SensorsUtils.TEMP_CELSIUS)
        self.assertEqual(c, 20, 'Celsius is invalid')
        self.assertEqual(f, 68, 'Fahrenheit is invalid')

        (c,f) = SensorsUtils.convert_temperatures_from_fahrenheit(78, 5, SensorsUtils.TEMP_CELSIUS)
        self.assertEqual(c, 30.56, 'Celsius is invalid')
        self.assertEqual(f, 87.0, 'Fahrenheit is invalid')

        (c,f) = SensorsUtils.convert_temperatures_from_fahrenheit(64, 10, SensorsUtils.TEMP_FAHRENHEIT)
        self.assertEqual(c, 23.33, 'Celsius is invalid')
        self.assertEqual(f, 74, 'Fahrenheit is invalid')
