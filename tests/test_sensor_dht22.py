import logging
import sys
import unittest

from cleep.libs.tests import session

sys.path.append("../")
from unittest.mock import Mock

from cleep.exception import InvalidParameter, MissingParameter
from cleep.libs.internals.task import Task
from cleep.libs.tests.common import get_log_level

from backend.sensors import Sensors
from backend.sensorsutils import SensorsUtils

LOG_LEVEL = get_log_level()


class Dht22SensorTests(unittest.TestCase):

    def setUp(self):
        logging.basicConfig(level=LOG_LEVEL, format="%(asctime)s %(name)s:%(lineno)d %(levelname)s : %(message)s")
        self.session = session.TestSession(self)

        self.module = self.session.setup(Sensors)
        self.module.raspi_gpios = {"GPIO18": 56}
        self.session.add_mock_command(self.session.make_mock_command("get_raspi_gpios", data={"GPIO18": 56}))
        self.session.add_mock_command(self.session.make_mock_command("get_assigned_gpios", data=[]))
        self.session.start_module(self.module)

    def tearDown(self):
        self.session.clean()

    def get_addon(self):
        try:
            addon = self.module.addons_by_name["SensorDht22"]
            addon.raspi_gpios = {"GPIO18": 56}
            return addon
        except:
            return None

    def _sensor(self, **overrides):
        sensor = {
            "lastupdate": 12345678,
            "uuid": "123-456-789",
            "name": "name",
            "type": "dht22",
            "subtype": "dht22",
            "interval": 100,
            "offset": 0,
            "offsetunit": SensorsUtils.TEMP_CELSIUS,
            "gpios": [{"gpio": "GPIO18", "pin": 18, "uuid": "gpio-uuid"}],
            "celsius": 20,
            "fahrenheit": 68,
            "humidity": 58,
        }
        sensor.update(overrides)
        return sensor

    def test_sensor_init_ok(self):
        self.assertTrue("SensorDht22" in self.module.addons_by_name)
        addon = self.get_addon()
        self.assertEqual(addon.TYPES, ["dht22"])

    def test_read_dht22(self):
        addon = self.get_addon()
        sensor = self._sensor()
        addon._reader.read = Mock(return_value=(20.0, 48.0))

        c, f, h = addon._read_dht22(sensor)
        self.assertEqual(c, 20, "Celsius value is invalid")
        self.assertEqual(f, 68, "Fahrenheit value is invalid")
        self.assertEqual(h, 48, "Humidity value is invalid")
        addon._reader.read.assert_called_once_with(18)

    def test_read_dht22_command_error(self):
        from backend.dht22_reader import Dht22Error

        addon = self.get_addon()
        sensor = self._sensor()
        addon._reader.read = Mock(side_effect=Dht22Error("checksum mismatch"))

        c, f, h = addon._read_dht22(sensor)
        self.assertIsNone(c, "Celsius value should be None")
        self.assertIsNone(f, "Fahrenheit value should be None")
        self.assertIsNone(h, "Humidity value should be None")

    def test_read_dht22_exception_occured(self):
        addon = self.get_addon()
        sensor = self._sensor()
        addon._reader.read = Mock(side_effect=Exception("Test exception"))

        c, f, h = addon._read_dht22(sensor)
        self.assertIsNone(c, "Celsius value should be None")
        self.assertIsNone(f, "Fahrenheit value should be None")
        self.assertIsNone(h, "Humidity value should be None")

    def test_add(self):
        self.session.add_mock_command(
            self.session.make_mock_command(
                "get_assigned_gpios",
                data={
                    "error": False,
                    "msg": None,
                    "data": [],
                },
            )
        )
        addon = self.get_addon()

        res = addon.add(
            {"name": "name", "gpio": "GPIO18", "interval": 100, "offset": 0, "offset_unit": SensorsUtils.TEMP_CELSIUS}
        )

        self.assertTrue("gpios" in res, "Gpios should be part of result")
        self.assertEqual(len(res["gpios"]), 1, "Gpios should contains value")
        self.assertEqual(res["gpios"][0]["usage"], "dht22", "DHT22 gpio should be reserved")
        self.assertNotIn("mode", res["gpios"][0], "DHT22 gpio should not be declared as input")
        self.assertTrue("sensors" in res, "Sensors should be part of result")
        self.assertEqual(len(res["sensors"]), 1, "DHT22 should create one Cleep device")

        sensor = res["sensors"][0]
        self.assertEqual(sensor["name"], "name", "Name should be the same than param")
        self.assertTrue("lastupdate" in sensor, '"lastupdate" field must exist in dht22 sensor')
        self.assertEqual(sensor["type"], "dht22", "Type should be dht22")
        self.assertEqual(sensor["subtype"], "dht22", "Subtype should be dht22")
        self.assertIn("celsius", sensor)
        self.assertIn("fahrenheit", sensor)
        self.assertIn("humidity", sensor)
        self.assertEqual(sensor["offset"], 0, 'Invalid "offset" value')
        self.assertEqual(sensor["offsetunit"], SensorsUtils.TEMP_CELSIUS, 'Invalid "offsetunit" value')
        self.assertEqual(sensor["interval"], 100, "Interval should be 100")

    def test_add_invalid_params(self):
        addon = self.get_addon()
        default_search_device = addon._search_device
        default_get_assigned_gpios = addon._get_assigned_gpios

        with self.assertRaises(MissingParameter) as cm:
            addon.add({"name": None, "gpio": "GPIO18", "interval": 100, "offset": 0, "offset_unit": SensorsUtils.TEMP_CELSIUS})
        self.assertEqual(cm.exception.message, 'Parameter "name" is missing')
        with self.assertRaises(InvalidParameter) as cm:
            addon.add({"name": "", "gpio": "GPIO18", "interval": 100, "offset": 0, "offset_unit": SensorsUtils.TEMP_CELSIUS})
        self.assertEqual(cm.exception.message, 'Parameter "name" is invalid (specified="")')
        addon._search_device = Mock(return_value={"name": "name"})
        with self.assertRaises(InvalidParameter) as cm:
            addon.add({"name": "name", "gpio": "GPIO18", "interval": 100, "offset": 0, "offset_unit": SensorsUtils.TEMP_CELSIUS})
        self.assertEqual(cm.exception.message, 'Name "name" is already used')
        addon._search_device = default_search_device

        addon._get_assigned_gpios = Mock(return_value=["GPIO18"])
        with self.assertRaises(InvalidParameter) as cm:
            addon.add({"name": "name", "gpio": "GPIO18", "interval": 100, "offset": 0, "offset_unit": SensorsUtils.TEMP_CELSIUS})
        self.assertEqual(cm.exception.message, 'Gpio "GPIO18" is already used')
        addon._get_assigned_gpios = default_get_assigned_gpios
        with self.assertRaises(MissingParameter) as cm:
            addon.add({"name": "name", "gpio": None, "interval": 100, "offset": 0, "offset_unit": SensorsUtils.TEMP_CELSIUS})
        self.assertEqual(cm.exception.message, 'Parameter "gpio" is missing')
        with self.assertRaises(InvalidParameter) as cm:
            addon.add({"name": "name", "gpio": "", "interval": 100, "offset": 0, "offset_unit": SensorsUtils.TEMP_CELSIUS})
        self.assertEqual(cm.exception.message, 'Parameter "gpio" is invalid (specified="")')
        with self.assertRaises(InvalidParameter) as cm:
            addon.add({"name": "name", "gpio": "GPIO666", "interval": 100, "offset": 0, "offset_unit": SensorsUtils.TEMP_CELSIUS})
        self.assertEqual(cm.exception.message, 'Gpio "GPIO666" does not exist for this raspberry pi')

        with self.assertRaises(MissingParameter) as cm:
            addon.add({"name": "name", "gpio": "GPIO18", "interval": None, "offset": 0, "offset_unit": SensorsUtils.TEMP_CELSIUS})
        self.assertEqual(cm.exception.message, 'Parameter "interval" is missing')
        with self.assertRaises(InvalidParameter) as cm:
            addon.add({"name": "name", "gpio": "GPIO18", "interval": 59, "offset": 0, "offset_unit": SensorsUtils.TEMP_CELSIUS})
        self.assertEqual(cm.exception.message, "Interval must be greater or equal than 60")

        with self.assertRaises(MissingParameter) as cm:
            addon.add(
                {"name": "name", "gpio": "GPIO18", "interval": 100, "offset": None, "offset_unit": SensorsUtils.TEMP_CELSIUS}
            )
        self.assertEqual(cm.exception.message, 'Parameter "offset" is missing')

        with self.assertRaises(MissingParameter) as cm:
            addon.add({"name": "name", "gpio": "GPIO18", "interval": 100, "offset": 0, "offset_unit": None})
        self.assertEqual(cm.exception.message, 'Parameter "offset_unit" is missing')
        with self.assertRaises(InvalidParameter) as cm:
            addon.add({"name": "name", "gpio": "GPIO18", "interval": 100, "offset": 0, "offset_unit": ""})
        self.assertEqual(cm.exception.message, 'Parameter "offset_unit" is invalid (specified="")')
        with self.assertRaises(InvalidParameter) as cm:
            addon.add({"name": "name", "gpio": "GPIO18", "interval": 100, "offset": 0, "offset_unit": "invalid"})
        self.assertEqual(cm.exception.message, 'Offset_unit value must be either "celsius" or "fahrenheit"')

    def test_update(self):
        sensor = self._sensor()
        addon = self.get_addon()

        def search_device_found_by_uuid(key, value):
            if key == "uuid":
                return sensor
            return None

        addon._search_device = search_device_found_by_uuid

        res = addon.update(sensor, {"name": "newname", "interval": 120, "offset": 5, "offset_unit": SensorsUtils.TEMP_FAHRENHEIT})
        self.assertEqual(len(res["gpios"]), 1, "Gpio name should be updated with the sensor name")
        self.assertEqual(res["gpios"][0]["name"], "newname_dht22")
        self.assertEqual(len(res["sensors"]), 1, "DHT22 update should keep a single device")

        updated = res["sensors"][0]
        self.assertEqual(updated["name"], "newname", "Name should be the same than param")
        self.assertEqual(updated["type"], "dht22")
        self.assertEqual(updated["offset"], 5, 'Invalid "offset" value')
        self.assertEqual(updated["offsetunit"], SensorsUtils.TEMP_FAHRENHEIT, 'Invalid "offsetunit" value')
        self.assertEqual(updated["interval"], 120, "Interval should be 120")
        self.assertEqual(updated["humidity"], 58)

    def test_update_same_name_does_not_touch_gpio(self):
        sensor = self._sensor()
        addon = self.get_addon()
        addon._search_device = Mock(return_value=sensor)

        res = addon.update(sensor, {"name": "name", "interval": 180, "offset": 1, "offset_unit": SensorsUtils.TEMP_CELSIUS})
        self.assertEqual(res["gpios"], [])
        self.assertEqual(res["sensors"][0]["interval"], 180)

    def test_update_invalid_params(self):
        sensor = self._sensor()
        addon = self.get_addon()
        default_search_device = addon._search_device

        with self.assertRaises(MissingParameter) as cm:
            addon.update(None, {"name": "name", "interval": 100, "offset": 0, "offset_unit": SensorsUtils.TEMP_CELSIUS})
        self.assertEqual(cm.exception.message, 'Parameter "sensor" is missing')

        with self.assertRaises(MissingParameter) as cm:
            addon.update(sensor, {"name": None, "interval": 100, "offset": 0, "offset_unit": SensorsUtils.TEMP_CELSIUS})
        self.assertEqual(cm.exception.message, 'Parameter "name" is missing')
        with self.assertRaises(InvalidParameter) as cm:
            addon.update(sensor, {"name": "", "interval": 100, "offset": 0, "offset_unit": SensorsUtils.TEMP_CELSIUS})
        self.assertEqual(cm.exception.message, 'Parameter "name" is invalid (specified="")')
        addon._search_device = Mock(return_value={"name": "name"})
        with self.assertRaises(InvalidParameter) as cm:
            addon.update(sensor, {"name": "newname", "interval": 100, "offset": 0, "offset_unit": SensorsUtils.TEMP_CELSIUS})
        self.assertEqual(cm.exception.message, 'Name "newname" is already used')
        addon._search_device = default_search_device

        with self.assertRaises(MissingParameter) as cm:
            addon.update(sensor, {"name": "name", "interval": None, "offset": 0, "offset_unit": SensorsUtils.TEMP_CELSIUS})
        self.assertEqual(cm.exception.message, 'Parameter "interval" is missing')
        with self.assertRaises(InvalidParameter) as cm:
            addon.update(sensor, {"name": "name", "interval": 59, "offset": 0, "offset_unit": SensorsUtils.TEMP_CELSIUS})
        self.assertEqual(cm.exception.message, "Interval must be greater or equal than 60")

        with self.assertRaises(MissingParameter) as cm:
            addon.update(sensor, {"name": "name", "interval": 100, "offset": None, "offset_unit": SensorsUtils.TEMP_CELSIUS})
        self.assertEqual(cm.exception.message, 'Parameter "offset" is missing')

        with self.assertRaises(MissingParameter) as cm:
            addon.update(sensor, {"name": "name", "interval": 100, "offset": 0, "offset_unit": None})
        self.assertEqual(cm.exception.message, 'Parameter "offset_unit" is missing')
        with self.assertRaises(InvalidParameter) as cm:
            addon.update(sensor, {"name": "name", "interval": 100, "offset": 0, "offset_unit": ""})
        self.assertEqual(cm.exception.message, 'Parameter "offset_unit" is invalid (specified="")')
        with self.assertRaises(InvalidParameter) as cm:
            addon.update(sensor, {"name": "name", "interval": 100, "offset": 0, "offset_unit": "invalid"})
        self.assertEqual(cm.exception.message, 'Offset_unit value must be either "celsius" or "fahrenheit"')

    def test_delete(self):
        sensor = self._sensor()
        addon = self.get_addon()

        res = addon.delete(sensor)
        self.assertEqual(len(res["gpios"]), 1, "Gpios should contains value")
        self.assertEqual(len(res["sensors"]), 1, "DHT22 delete should remove a single device")
        self.assertEqual(res["sensors"][0]["uuid"], sensor["uuid"])

    def test_get_task(self):
        sensor = self._sensor()
        addon = self.get_addon()

        task = addon.get_task(sensor)
        self.assertTrue(isinstance(task, Task), "Get_task should returns a Task instance")
        self.assertFalse(task.is_running(), "Task should not be launched")
        self.assertIs(addon.get_task(sensor), task, "The same DHT22 should reuse its task")

        other = self._sensor(uuid="other-uuid", name="other", gpios=[{"gpio": "GPIO17", "pin": 11, "uuid": "gpio-other"}])
        other_task = addon.get_task(other)
        self.assertIsNot(task, other_task, "Each DHT22 sensor should own its task")

    def test_on_task_started_reads_immediately(self):
        sensor = self._sensor()
        addon = self.get_addon()
        immediate_task = Mock()
        addon.task_factory.create_task = Mock(return_value=immediate_task)

        addon._on_task_started([sensor])

        addon.task_factory.create_task.assert_called_once_with(None, addon._task, [sensor])
        immediate_task.start.assert_called_once_with()

    def test_task(self):
        sensor = self._sensor()
        addon = self.get_addon()
        addon._read_dht22 = Mock(return_value=(30, 86, 69))
        addon.update_value = Mock(return_value=True)

        addon._task(sensor)
        self.assertEqual(addon.update_value.call_count, 1, "Update_value should be called")
        self.assertEqual(sensor["celsius"], 30)
        self.assertEqual(sensor["fahrenheit"], 86)
        self.assertEqual(sensor["humidity"], 69)
        self.assertEqual(self.session.event_call_count("sensors.dht22.update"), 1, "DHT22 event should be called")
        self.assertEqual(self.session.event_call_count("sensors.temperature.update"), 1)
        self.assertEqual(self.session.event_call_count("sensors.humidity.update"), 1)
        self.session.assert_event_called_with(
            "sensors.dht22.update",
            {"celsius": 30, "fahrenheit": 86, "humidity": 69, "sensor": "name", "lastupdate": session.AnyArg()},
        )
        self.session.assert_event_called_with(
            "sensors.temperature.update",
            {
                "celsius": 30,
                "fahrenheit": 86,
                "sensor": "name",
                "lastupdate": session.AnyArg(),
                "chartable": False,
            },
        )
        self.session.assert_event_called_with(
            "sensors.humidity.update",
            {"humidity": 69, "sensor": "name", "lastupdate": session.AnyArg(), "chartable": False},
        )

    def test_task_no_data_read(self):
        sensor = self._sensor()
        addon = self.get_addon()
        addon._read_dht22 = Mock(return_value=(None, None, None))
        addon.update_value = Mock()

        addon._task(sensor)

        self.assertFalse(addon.update_value.called)
        self.assertEqual(self.session.event_call_count("sensors.dht22.update"), 0)
        self.assertEqual(self.session.event_call_count("sensors.temperature.update"), 0)
        self.assertEqual(self.session.event_call_count("sensors.humidity.update"), 0)
        self.assertEqual(sensor["celsius"], 20)
        self.assertEqual(sensor["humidity"], 58)

    def test_task_does_not_publish_partial_reading(self):
        sensor = self._sensor()
        addon = self.get_addon()
        addon._read_dht22 = Mock(return_value=(30, 86, None))
        addon.update_value = Mock()

        addon._task(sensor)

        self.assertFalse(addon.update_value.called)
        self.assertEqual(self.session.event_call_count("sensors.dht22.update"), 0)
        self.assertEqual(self.session.event_call_count("sensors.temperature.update"), 0)
        self.assertEqual(self.session.event_call_count("sensors.humidity.update"), 0)
        self.assertEqual(sensor["celsius"], 20)
        self.assertEqual(sensor["humidity"], 58)

    def test_add_sensor_reserves_gpio(self):
        self.session.add_mock_command(
            self.session.make_mock_command(
                "reserve_gpio",
                data={"uuid": "gpio-uuid", "pin": 18, "gpio": "GPIO18"},
            )
        )
        self.session.add_mock_command(self.session.make_mock_command("add_gpio", data=None))
        self.module._start_sensor_task = Mock()
        self.get_addon()

        sensors = self.module.add_sensor(
            "dht22",
            "dht22",
            {"name": "salon", "gpio": "GPIO18", "interval": 100, "offset": 0, "offset_unit": SensorsUtils.TEMP_CELSIUS},
        )

        self.assertEqual(self.session.command_call_count("reserve_gpio"), 1, "reserve_gpio should be called")
        self.assertEqual(self.session.command_call_count("add_gpio"), 0, "add_gpio should not be called")
        self.session.assert_command_called_with(
            "reserve_gpio",
            {"name": "salon_dht22", "gpio": "GPIO18", "usage": "dht22"},
            to="gpios",
        )
        self.assertEqual(sensors[0]["gpios"][0]["uuid"], "gpio-uuid")

    def test_delete_sensor_releases_reserved_gpio(self):
        sensor = self._sensor()
        self.module._add_device(sensor)
        self.session.add_mock_command(self.session.make_mock_command("is_reserved_gpio", data=True))
        self.session.add_mock_command(self.session.make_mock_command("delete_gpio", data=True))
        self.module._stop_sensor_task = Mock()

        self.assertTrue(self.module.delete_sensor(sensor["uuid"]))
        self.assertEqual(self.session.command_call_count("delete_gpio"), 1, "Reserved DHT22 gpio should be released")
        self.session.assert_command_called_with("delete_gpio", {"device_uuid": "gpio-uuid"}, to="gpios")

    def test_on_start_converts_legacy_input_gpio(self):
        sensor = self._sensor()
        self.module._add_device(sensor)
        addon = self.get_addon()
        self.session.add_mock_command(self.session.make_mock_command("is_reserved_gpio", data=False))
        self.session.add_mock_command(self.session.make_mock_command("delete_gpio", data=True))
        self.session.add_mock_command(
            self.session.make_mock_command(
                "reserve_gpio",
                data={"uuid": "reserved-uuid", "pin": 18, "gpio": "GPIO18"},
            )
        )

        addon._on_start()

        stored = self.module._get_device(sensor["uuid"])
        self.assertEqual(stored["gpios"][0]["uuid"], "reserved-uuid")
        self.session.assert_command_called_with("delete_gpio", {"device_uuid": "gpio-uuid"}, to="gpios")
        self.session.assert_command_called_with(
            "reserve_gpio",
            {"name": "name_dht22", "gpio": "GPIO18", "usage": "dht22"},
            to="gpios",
        )

    def test_update_sensor_moves_gpio(self):
        self.module.raspi_gpios = {"GPIO18": 12, "GPIO19": 35}
        self.get_addon().raspi_gpios = self.module.raspi_gpios
        self.session.add_mock_command(
            self.session.make_mock_command(
                "reserve_gpio",
                side_effect=[
                    {"uuid": "gpio-18", "pin": 12, "gpio": "GPIO18"},
                    {"uuid": "gpio-19", "pin": 35, "gpio": "GPIO19"},
                ],
            )
        )
        self.session.add_mock_command(self.session.make_mock_command("delete_gpio", data=True))
        self.session.add_mock_command(
            self.session.make_mock_command(
                "update_gpio",
                data={"uuid": "gpio-19", "pin": 35, "gpio": "GPIO19"},
            )
        )
        self.module._start_sensor_task = Mock()
        self.module._stop_sensor_task = Mock()

        added = self.module.add_sensor(
            "dht22",
            "dht22",
            {"name": "salon", "gpio": "GPIO18", "interval": 100, "offset": 0, "offset_unit": SensorsUtils.TEMP_CELSIUS},
        )[0]

        self.session.set_mock_command_response("get_assigned_gpios", data=["GPIO18"])

        updated = self.module.update_sensor(
            added["uuid"],
            {"name": "salon", "gpio": "GPIO19", "interval": 100, "offset": 0, "offset_unit": SensorsUtils.TEMP_CELSIUS},
        )[0]

        self.assertEqual(updated["uuid"], added["uuid"], "Sensor uuid should stay the same")
        self.assertEqual(updated["gpios"][0]["gpio"], "GPIO19", "DHT22 should move to the new gpio")
        self.assertEqual(updated["gpios"][0]["pin"], 35, "DHT22 should store the new pin")
        self.session.assert_command_called_with("delete_gpio", {"device_uuid": "gpio-18"}, to="gpios")
        self.assertTrue(
            self.session.command_called_with(
                "reserve_gpio",
                {"name": "salon_dht22." + added["uuid"], "gpio": "GPIO19", "usage": "dht22"},
                to="gpios",
            ),
            "New gpio should be reserved with a temporary name",
        )
        self.assertTrue(
            self.session.command_called_with(
                "update_gpio",
                {"device_uuid": "gpio-19", "name": "salon_dht22", "keep": False, "inverted": False},
                to="gpios",
            ),
            "New gpio should be renamed after the previous gpio is released",
        )

    def test_update_sensor_rejects_used_gpio(self):
        self.module.raspi_gpios = {"GPIO18": 12, "GPIO19": 35}
        self.get_addon().raspi_gpios = self.module.raspi_gpios
        self.session.add_mock_command(
            self.session.make_mock_command(
                "reserve_gpio",
                data={"uuid": "gpio-18", "pin": 12, "gpio": "GPIO18"},
            )
        )
        self.module._start_sensor_task = Mock()
        self.module._stop_sensor_task = Mock()

        added = self.module.add_sensor(
            "dht22",
            "dht22",
            {"name": "salon", "gpio": "GPIO18", "interval": 100, "offset": 0, "offset_unit": SensorsUtils.TEMP_CELSIUS},
        )[0]

        self.session.set_mock_command_response("get_assigned_gpios", data=["GPIO18", "GPIO19"])

        with self.assertRaises(InvalidParameter) as cm:
            self.module.update_sensor(
                added["uuid"],
                {"name": "salon", "gpio": "GPIO19", "interval": 100, "offset": 0, "offset_unit": SensorsUtils.TEMP_CELSIUS},
            )
        self.assertEqual(cm.exception.message, 'Gpio "GPIO19" is already used')
        stored = self.module._get_device(added["uuid"])
        self.assertEqual(stored["gpios"][0]["gpio"], "GPIO18", "Failed gpio change should keep the previous pin")
