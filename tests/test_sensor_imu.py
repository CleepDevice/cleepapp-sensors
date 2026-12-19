import logging
import sys
import unittest

from cleep.libs.tests import session

sys.path.append("../")
from unittest.mock import Mock

from cleep.exception import CommandError, InvalidParameter
from cleep.libs.tests.common import get_log_level

from backend.mpu6050_reader import Mpu6050Error
from backend.sensors import Sensors

LOG_LEVEL = get_log_level()


class ImuMpu6050SensorTests(unittest.TestCase):

    def setUp(self):
        logging.basicConfig(level=LOG_LEVEL, format="%(asctime)s %(name)s:%(lineno)d %(levelname)s : %(message)s")
        self.session = session.TestSession(self)
        self.module = self.session.setup(Sensors)
        self.session.add_mock_command(self.session.make_mock_command("get_raspi_gpios", data={"GPIO18": 56}))
        self.session.add_mock_command(self.session.make_mock_command("get_assigned_gpios", data=[]))
        self.session.start_module(self.module)

    def tearDown(self):
        self.session.clean()

    def get_addon(self):
        addon = self.module.addons_by_name["SensorImuMpu6050"]
        addon.i2c_driver.is_installed = Mock(return_value=True)
        addon._reader.probe = Mock()
        addon._search_devices = Mock(return_value=[])
        return addon

    def test_sensor_init_ok(self):
        self.assertIn("SensorImuMpu6050", self.module.addons_by_name)
        addon = self.get_addon()
        self.assertEqual(addon.TYPES, ["imu"])
        self.assertEqual(addon.SUBTYPE, "mpu6050")

    def test_add(self):
        addon = self.get_addon()
        addon._search_device = Mock(return_value=None)
        result = addon.add({"name": "boite", "address": 0x68})
        sensor = result["sensors"][0]
        self.assertEqual(result["gpios"], [])
        self.assertEqual(sensor["type"], "imu")
        self.assertEqual(sensor["address"], 0x68)
        addon._reader.probe.assert_called_once_with(0x68)

    def test_add_requires_i2c(self):
        addon = self.get_addon()
        addon._search_device = Mock(return_value=None)
        addon.i2c_driver.is_installed = Mock(return_value=False)
        with self.assertRaises(CommandError) as cm:
            addon.add({"name": "boite", "address": 0x68})
        self.assertEqual(cm.exception.message, "I2C driver is not installed")

    def test_add_rejects_missing_sensor(self):
        addon = self.get_addon()
        addon._search_device = Mock(return_value=None)
        addon._reader.probe = Mock(side_effect=Mpu6050Error("No MPU6050 found at address 0x68"))
        with self.assertRaises(CommandError) as cm:
            addon.add({"name": "boite", "address": 0x68})
        self.assertEqual(cm.exception.message, "No MPU6050 found at address 0x68")

    def test_add_rejects_used_address(self):
        addon = self.get_addon()
        addon._search_device = Mock(return_value=None)
        addon._search_devices = Mock(return_value=[{"uuid": "other", "address": 0x68}])
        with self.assertRaises(InvalidParameter) as cm:
            addon.add({"name": "boite", "address": 0x68})
        self.assertEqual(cm.exception.message, 'MPU6050 address "0x68" is already used')

    def test_task_publishes_update_and_shock(self):
        addon = self.get_addon()
        sensor = {
            "uuid": "imu-1",
            "name": "boite",
            "address": 0x68,
            "pitch": None,
            "roll": None,
            "vibration": None,
        }
        addon._reader.read = Mock(return_value={"pitch": 1.5, "roll": -2.0, "vibration": 3.2, "shock": True, "magnitude": 2.6})
        addon.update_value = Mock(return_value=True)

        addon._task(sensor)

        self.assertEqual(sensor["pitch"], 1.5)
        self.assertEqual(sensor["roll"], -2.0)
        self.assertEqual(sensor["vibration"], 3.2)
        self.session.assert_event_called_with(
            "sensors.imu.update",
            {"sensor": "boite", "lastupdate": session.AnyArg(), "pitch": 1.5, "roll": -2.0, "vibration": 3.2},
        )
        self.session.assert_event_called_with(
            "sensors.imu.shock",
            {"sensor": "boite", "lastupdate": session.AnyArg(), "magnitude": 2.6, "chartable": False},
        )

    def test_task_skips_publish_on_read_error(self):
        addon = self.get_addon()
        sensor = {"uuid": "imu-1", "name": "boite", "address": 0x68, "pitch": 4.0}
        addon._reader.read = Mock(side_effect=Mpu6050Error("read failed"))
        addon.update_value = Mock()

        addon._task(sensor)

        self.assertEqual(sensor["pitch"], 4.0)
        self.assertEqual(self.session.event_call_count("sensors.imu.update"), 0)
        self.assertEqual(self.session.event_call_count("sensors.imu.shock"), 0)

    def test_update_keeps_same_sensor(self):
        addon = self.get_addon()
        addon._search_device = Mock(side_effect=lambda key, value: {"uuid": "imu-1"} if key == "uuid" else None)
        sensor = {
            "uuid": "imu-1",
            "name": "boite",
            "address": 0x68,
            "gpios": [],
            "type": "imu",
            "subtype": "mpu6050",
        }

        result = addon.update(sensor, {"name": "caisse", "address": 0x69})

        self.assertEqual(result["gpios"], [])
        self.assertEqual(result["sensors"][0]["name"], "caisse")
        self.assertEqual(result["sensors"][0]["address"], 0x69)
        addon._reader.probe.assert_called_once_with(0x69)

    def test_add_sensor_creates_imu_device(self):
        addon = self.get_addon()
        addon._reader.read = Mock(return_value={"pitch": 0.0, "roll": 0.0, "vibration": 0.0, "shock": False, "magnitude": 1.0})
        self.module._start_sensor_task = Mock()

        added = self.module.add_sensor("imu", "mpu6050", {"name": "boite", "address": 0x68})[0]

        self.assertEqual(added["type"], "imu")
        self.assertEqual(added["subtype"], "mpu6050")
        self.assertEqual(added["address"], 0x68)
        self.assertEqual(added["gpios"], [])
        self.assertEqual(self.session.command_call_count("add_gpio"), 0)
