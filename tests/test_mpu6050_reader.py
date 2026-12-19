import math
import unittest
from unittest.mock import Mock

from backend.mpu6050_reader import Mpu6050Error, Mpu6050Reader, is_shock, tilt_from_accel, vibration_from_magnitudes


class Mpu6050ReaderTests(unittest.TestCase):

    def test_tilt_flat(self):
        pitch, roll = tilt_from_accel(0.0, 0.0, 1.0)
        self.assertEqual(pitch, 0.0)
        self.assertEqual(roll, 0.0)

    def test_tilt_roll(self):
        pitch, roll = tilt_from_accel(0.0, 1.0, 0.0)
        self.assertEqual(pitch, 0.0)
        self.assertEqual(roll, 90.0)

    def test_vibration_quiet(self):
        self.assertEqual(vibration_from_magnitudes([1.0, 1.0, 1.0]), 0.0)

    def test_vibration_moving(self):
        self.assertGreater(vibration_from_magnitudes([0.8, 1.2, 0.7, 1.3]), 0.0)

    def test_shock_threshold(self):
        self.assertFalse(is_shock(1.0))
        self.assertTrue(is_shock(2.4))
        self.assertTrue(math.isclose(abs(2.4 - 1.0), 1.4))

    def test_read_from_bus(self):
        bus = Mock()
        bus.read_byte_data.return_value = 0x68
        bus.read_i2c_block_data.return_value = [0x00, 0x00, 0x00, 0x00, 0x40, 0x00]
        reader = Mpu6050Reader(bus=bus, sleeper=lambda _delay: None)

        sample = reader.read(0x68)

        self.assertEqual(sample["pitch"], 0.0)
        self.assertEqual(sample["roll"], 0.0)
        self.assertEqual(sample["vibration"], 0.0)
        self.assertFalse(sample["shock"])
        bus.write_byte_data.assert_called_once()

    def test_probe_rejects_unknown_chip(self):
        bus = Mock()
        bus.read_byte_data.return_value = 0x00
        reader = Mpu6050Reader(bus=bus, sleeper=lambda _delay: None)

        with self.assertRaises(Mpu6050Error) as cm:
            reader.probe(0x68)
        self.assertEqual(str(cm.exception), "No MPU6050 found at address 0x68")
