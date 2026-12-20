import logging
import os
import shutil
import sys
import unittest

from cleep.libs.tests import session

sys.path.append("../")
from unittest.mock import Mock

from cleep.exception import CommandError, InvalidParameter, MissingParameter
from cleep.libs.internals.task import Task
from cleep.libs.tests.common import get_log_level

from backend.onewiredriver import OnewireDriver
from backend.sensors import Sensors
from backend.sensorsutils import SensorsUtils

LOG_LEVEL = get_log_level()


class OnewireSensorTests(unittest.TestCase):

    ONEWIRE_PATH = "/tmp/onewire"

    def setUp(self):
        logging.basicConfig(level=LOG_LEVEL, format="%(asctime)s %(name)s:%(lineno)d %(levelname)s : %(message)s")
        self.session = session.TestSession(self)
        self.module = self.session.setup(Sensors)

        if not os.path.exists(self.ONEWIRE_PATH):
            os.makedirs(self.ONEWIRE_PATH)

        self.session.add_mock_command(
            self.session.make_mock_command("get_raspi_gpios", data={"error": False, "data": {"GPIO18": 56}})
        )
        self.session.start_module(self.module)

    def tearDown(self):
        if os.path.exists(self.ONEWIRE_PATH):
            shutil.rmtree(self.ONEWIRE_PATH)
        self.session.clean()

    def get_addon(self):
        try:
            addon = self.module.addons_by_name["SensorOnewire"]
            addon.ONEWIRE_PATH = self.ONEWIRE_PATH
            return addon
        except:
            return None

    def test_sensor_init_ok(self):
        # test addons init
        self.assertTrue("SensorOnewire" in self.module.addons_by_name)

        # test addon method injection
        self.assertTrue(hasattr(self.module, "get_onewire_devices"))
        self.assertTrue(callable(getattr(self.module, "get_onewire_devices")))

    def test_driver_registered(self):
        addon = self.get_addon()
        self.assertEqual(len(addon.drivers), 1, "Onewire driver should be registered")
        self.assertTrue(isinstance(list(addon.drivers.values())[0], OnewireDriver), "Driver should be OnewireDriver instance")

    def test_read_onewire_temperature(self):
        addon = self.get_addon()
        path = os.path.join(addon.ONEWIRE_PATH, "28-0000054c2ec2", "w1_slave")
        os.makedirs(os.path.dirname(path))
        with open(path, "w") as f:
            f.write("7c 01 4b 46 7f ff 04 10 09 : crc=09 YES\n7c 01 4b 46 7f ff 04 10 09 t=23750")
            f.close()

        sensor = {
            "uuid": "123-456-789",
            "type": "temperature",
            "subtype": "onewire",
            "device": "xxxxxxx",
            "path": path,
            "offset": 0,
            "offsetunit": SensorsUtils.TEMP_CELSIUS,
        }
        c, f = addon._read_onewire_temperature(sensor)
        self.assertIsNotNone(c, "Celsius temperature should not be invalid")
        self.assertIsNotNone(f, "Fahrenheit temperature should not be invalid")
        self.assertEqual(c, 23.75, "Celsius value is invalid")
        self.assertEqual(f, 74.75, "Fahrenheit value is invalid")

    def test_read_onewire_temperature_with_celsius_offset(self):
        addon = self.get_addon()
        path = os.path.join(addon.ONEWIRE_PATH, "28-0000054c2ec2", "w1_slave")
        os.makedirs(os.path.dirname(path))
        with open(path, "w") as f:
            f.write("7c 01 4b 46 7f ff 04 10 09 : crc=09 YES\n7c 01 4b 46 7f ff 04 10 09 t=23750")
            f.close()

        sensor = {
            "uuid": "123-456-789",
            "type": "temperature",
            "subtype": "onewire",
            "device": "xxxxxxx",
            "path": path,
            "offset": 5,
            "offsetunit": SensorsUtils.TEMP_CELSIUS,
        }
        c, f = addon._read_onewire_temperature(sensor)
        self.assertEqual(c, 28.75, "Celsius value is invalid")
        self.assertEqual(f, 83.75, "Fahrenheit value is invalid")

    def test_read_onewire_temperature_with_fahrenheit_offset(self):
        addon = self.get_addon()
        path = os.path.join(addon.ONEWIRE_PATH, "28-0000054c2ec2", "w1_slave")
        os.makedirs(os.path.dirname(path))
        with open(path, "w") as f:
            f.write("7c 01 4b 46 7f ff 04 10 09 : crc=09 YES\n7c 01 4b 46 7f ff 04 10 09 t=23750")
            f.close()

        sensor = {
            "uuid": "123-456-789",
            "type": "temperature",
            "subtype": "onewire",
            "device": "xxxxxxx",
            "path": path,
            "offset": 10,
            "offsetunit": SensorsUtils.TEMP_FAHRENHEIT,
        }
        c, f = addon._read_onewire_temperature(sensor)
        self.assertEqual(c, 29.31, "Celsius value is invalid")
        self.assertEqual(f, 84.75, "Fahrenheit value is invalid")

    def test_read_onewire_temperature_with_invalid_path(self):
        addon = self.get_addon()
        path = os.path.join(addon.ONEWIRE_PATH, "28-0000054c2ec2", "w1_slave_invalid")
        sensor = {
            "uuid": "123-456-789",
            "type": "temperature",
            "subtype": "onewire",
            "device": "xxxxxxx",
            "path": path,
            "offset": 0,
            "offsetunit": SensorsUtils.TEMP_CELSIUS,
        }

        c, f = addon._read_onewire_temperature(sensor)
        self.assertIsNone(c, "Celsius must be None")
        self.assertIsNone(f, "Fahrenheit must be None")

    def test_read_onewire_temperature_with_invalid_onewire_value_returned(self):
        addon = self.get_addon()
        path = os.path.join(addon.ONEWIRE_PATH, "28-0000054c2ec2", "w1_slave")
        os.makedirs(os.path.dirname(path))
        with open(path, "w") as f:
            f.write("7c 01 4b 46 7f ff 04 10 09 : crc=09 YES\n7c 01 4b 46 7f ff 04 10 09 t=85000")
            f.close()
        sensor = {
            "uuid": "123-456-789",
            "type": "temperature",
            "subtype": "onewire",
            "device": "xxxxxxx",
            "path": path,
            "offset": 0,
            "offsetunit": SensorsUtils.TEMP_CELSIUS,
        }

        c, f = addon._read_onewire_temperature(sensor)

        self.assertIsNone(c, "Celsius must be None")
        self.assertIsNone(f, "Fahrenheit must be None")

    def test_read_onewire_temperature_with_invalid_onewire_data_returned(self):
        addon = self.get_addon()
        path = os.path.join(addon.ONEWIRE_PATH, "28-0000054c2ec2", "w1_slave")
        os.makedirs(os.path.dirname(path))
        with open(path, "w") as f:
            f.write("7c 01 4b 46 7f ff 04 10 09 : crc=09 YES\n7c 01 4b 46 7f ff 04 10 09 xxxccvvv")
            f.close()
        sensor = {
            "uuid": "123-456-789",
            "type": "temperature",
            "subtype": "onewire",
            "device": "xxxxxxx",
            "path": path,
            "offset": 0,
            "offsetunit": SensorsUtils.TEMP_CELSIUS,
        }

        c, f = addon._read_onewire_temperature(sensor)

        self.assertIsNone(c, "Celsius must be None")
        self.assertIsNone(f, "Fahrenheit must be None")

    def test_add(self):
        self.session.add_mock_command(
            self.session.make_mock_command("get_reserved_gpios", data=[{"gpio": "GPIO4", "pin": 7, "uuid": "123-456-789"}])
        )
        addon = self.get_addon()
        addon._read_onewire_temperature = Mock(return_value=(20, 68))

        res = addon.add(
            {
                "name": "name",
                "device": "device",
                "path": "path",
                "interval": 120,
                "offset": 0,
                "offset_unit": SensorsUtils.TEMP_CELSIUS,
            }
        )

        self.assertTrue("gpios" in res, "Gpios should be part of result")
        self.assertEqual(len(res["gpios"]), 0, "Gpios should not contains one value")
        self.assertTrue("sensors" in res, "Sensors should be part of result")
        self.assertEqual(len(res["sensors"]), 1, "Sensors should contains one value")
        self.assertEqual(addon._read_onewire_temperature.call_count, 1, "read_onewire_temperature should be called")

        sensor = res["sensors"][0]
        self.assertTrue("name" in sensor, '"name" field must exist in onewire sensor')
        self.assertEqual(sensor["name"], "name", "Name should be the same than param")
        self.assertTrue("lastupdate" in sensor, '"lastupdate" field must exist in onewire sensor')
        self.assertTrue("celsius" in sensor, '"celsius" field must exist in onewire sensor')
        self.assertTrue("fahrenheit" in sensor, '"fahrenheit" field must exist in onewire sensor')
        self.assertTrue("type" in sensor, '"type" field must exist in onewire sensor')
        self.assertEqual(sensor["type"], "temperature", "Type should be temperature")
        self.assertTrue("subtype" in sensor, '"subtype" field must exist in onewire sensor')
        self.assertEqual(sensor["subtype"], "onewire", "Subtype should be onewire")
        self.assertTrue("offset" in sensor, '"offset" field must exist in onewire sensor')
        self.assertEqual(sensor["offset"], 0, "Offset should be same than param")
        self.assertTrue("device" in sensor, '"device" field must exist in onewire sensor')
        self.assertEqual(sensor["device"], "device", "Device should be same than param")
        self.assertTrue("path" in sensor, '"path" field must exist in onewire sensor')
        self.assertEqual(sensor["path"], "path", "Path should be same than param")
        self.assertTrue("offsetunit" in sensor, '"offsetunit" field must exist in onewire sensor')
        self.assertEqual(sensor["offsetunit"], SensorsUtils.TEMP_CELSIUS, "Offset_unit should be same than param")
        self.assertTrue("interval" in sensor, '"interval" field must exist in onewire sensor')
        self.assertEqual(sensor["interval"], 120, "Interval should be same than param")
        self.assertEqual(sensor["gpios"][0]["gpio"], "GPIO4", "Reserved onewire gpio should be attached")

    def test_add_without_reserved_gpio(self):
        self.session.add_mock_command(self.session.make_mock_command("get_reserved_gpios", data=[]))
        addon = self.get_addon()

        with self.assertRaises(CommandError) as cm:
            addon.add(
                {
                    "name": "name",
                    "device": "device",
                    "path": "path",
                    "interval": 120,
                    "offset": 0,
                    "offset_unit": SensorsUtils.TEMP_CELSIUS,
                }
            )
        self.assertEqual(cm.exception.message, "Onewire GPIO is not reserved")

    def test_add_invalid_params(self):
        addon = self.get_addon()
        default_search_device = addon._search_device

        with self.assertRaises(MissingParameter) as cm:
            addon.add(
                {
                    "name": None,
                    "device": "device",
                    "path": "path",
                    "interval": 120,
                    "offset": 0,
                    "offset_unit": SensorsUtils.TEMP_CELSIUS,
                }
            )
        self.assertEqual(cm.exception.message, 'Parameter "name" is missing')
        with self.assertRaises(InvalidParameter) as cm:
            addon.add(
                {
                    "name": "",
                    "device": "device",
                    "path": "path",
                    "interval": 120,
                    "offset": 0,
                    "offset_unit": SensorsUtils.TEMP_CELSIUS,
                }
            )
        self.assertEqual(cm.exception.message, 'Parameter "name" is invalid (specified="")')
        addon._search_device = lambda k, v: {"name": "name"}
        with self.assertRaises(InvalidParameter) as cm:
            addon.add(
                {
                    "name": "name",
                    "device": "device",
                    "path": "path",
                    "interval": 120,
                    "offset": 0,
                    "offset_unit": SensorsUtils.TEMP_CELSIUS,
                }
            )
        self.assertEqual(cm.exception.message, 'Name "name" is already used')
        addon._search_device = default_search_device

        with self.assertRaises(MissingParameter) as cm:
            addon.add(
                {
                    "name": "name",
                    "device": None,
                    "path": "path",
                    "interval": 120,
                    "offset": 0,
                    "offset_unit": SensorsUtils.TEMP_CELSIUS,
                }
            )
        self.assertEqual(cm.exception.message, 'Parameter "device" is missing')
        with self.assertRaises(InvalidParameter) as cm:
            addon.add(
                {
                    "name": "name",
                    "device": "",
                    "path": "path",
                    "interval": 120,
                    "offset": 0,
                    "offset_unit": SensorsUtils.TEMP_CELSIUS,
                }
            )
        self.assertEqual(cm.exception.message, 'Parameter "device" is invalid (specified="")')

        with self.assertRaises(MissingParameter) as cm:
            addon.add(
                {
                    "name": "name",
                    "device": "device",
                    "path": None,
                    "interval": 120,
                    "offset": 0,
                    "offset_unit": SensorsUtils.TEMP_CELSIUS,
                }
            )
        self.assertEqual(cm.exception.message, 'Parameter "path" is missing')
        with self.assertRaises(InvalidParameter) as cm:
            addon.add(
                {
                    "name": "name",
                    "device": "device",
                    "path": "",
                    "interval": 120,
                    "offset": 0,
                    "offset_unit": SensorsUtils.TEMP_CELSIUS,
                }
            )
        self.assertEqual(cm.exception.message, 'Parameter "path" is invalid (specified="")')

        with self.assertRaises(MissingParameter) as cm:
            addon.add(
                {
                    "name": "name",
                    "device": "device",
                    "path": "path",
                    "interval": None,
                    "offset": 0,
                    "offset_unit": SensorsUtils.TEMP_CELSIUS,
                }
            )
        self.assertEqual(cm.exception.message, 'Parameter "interval" is missing')
        with self.assertRaises(InvalidParameter) as cm:
            addon.add(
                {
                    "name": "name",
                    "device": "device",
                    "path": "path",
                    "interval": 59,
                    "offset": 0,
                    "offset_unit": SensorsUtils.TEMP_CELSIUS,
                }
            )
        self.assertEqual(cm.exception.message, "Interval must be greater or equal than 60")

        with self.assertRaises(MissingParameter) as cm:
            addon.add(
                {
                    "name": "name",
                    "device": "device",
                    "path": "path",
                    "interval": 120,
                    "offset": None,
                    "offset_unit": SensorsUtils.TEMP_CELSIUS,
                }
            )
        self.assertEqual(cm.exception.message, 'Parameter "offset" is missing')

        with self.assertRaises(MissingParameter) as cm:
            addon.add({"name": "name", "device": "device", "path": "path", "interval": 120, "offset": 0, "offset_unit": None})
        self.assertEqual(cm.exception.message, 'Parameter "offset_unit" is missing')
        with self.assertRaises(InvalidParameter) as cm:
            addon.add({"name": "name", "device": "device", "path": "path", "interval": 120, "offset": 0, "offset_unit": ""})
        self.assertEqual(cm.exception.message, 'Parameter "offset_unit" is invalid (specified="")')
        with self.assertRaises(InvalidParameter) as cm:
            addon.add({"name": "name", "device": "device", "path": "path", "interval": 120, "offset": 0, "offset_unit": "test"})
        self.assertEqual(cm.exception.message, 'Offset_unit value must be either "celsius" or "fahrenheit"')

    def test_update(self):
        sensor = {
            "lastupdate": 12345678,
            "uuid": "123-456-789",
            "name": "name",
            "interval": 120,
            "type": "temperature",
            "subtype": "onewire",
            "offset": 0,
            "offsetunit": SensorsUtils.TEMP_CELSIUS,
            "device": "xxxxxx",
            "path": "path",
            "celsius": 20,
            "fahrenheit": 68,
        }
        addon = self.get_addon()

        def search_device_found_by_uuid(key, value):
            if key == "uuid":
                return {"name": "name"}
            return None

        addon._search_device = search_device_found_by_uuid

        res = addon.update(sensor, {"name": "newname", "interval": 180, "offset": 5, "offset_unit": SensorsUtils.TEMP_FAHRENHEIT})
        self.assertTrue("gpios" in res, "Gpios should be part of result")
        self.assertEqual(len(res["gpios"]), 0, "Gpios should not contains one value")
        self.assertTrue("sensors" in res, "Sensors should be part of result")
        self.assertEqual(len(res["sensors"]), 1, "Sensors should contains one value")

        updated_sensor = res["sensors"][0]
        self.assertTrue("name" in updated_sensor, '"name" field must exist in onewire sensor')
        self.assertEqual(updated_sensor["name"], "newname", '"name" should not be updated')
        self.assertTrue("lastupdate" in updated_sensor, '"lastupdate" field must exist in onewire sensor')
        self.assertEqual(sensor["lastupdate"], updated_sensor["lastupdate"], '"lastupdate" should not be updated')
        self.assertTrue("celsius" in updated_sensor, '"celsius" field must exist in onewire sensor')
        self.assertEqual(sensor["celsius"], updated_sensor["celsius"], '"celsius" should not be updated')
        self.assertTrue("fahrenheit" in updated_sensor, '"fahrenheit" field must exist in onewire sensor')
        self.assertEqual(sensor["fahrenheit"], updated_sensor["fahrenheit"], '"fahrenheit" should not be updated')
        self.assertTrue("type" in updated_sensor, '"type" field must exist in onewire sensor')
        self.assertEqual(sensor["type"], updated_sensor["type"], '"type" should not be updated')
        self.assertTrue("subtype" in updated_sensor, '"subtype" field must exist in onewire sensor')
        self.assertEqual(sensor["subtype"], updated_sensor["subtype"], '"subtype" should not be updated')
        self.assertTrue("offset" in updated_sensor, '"offset" field must exist in onewire sensor')
        self.assertEqual(updated_sensor["offset"], 5, '"offset" should be updated')
        self.assertTrue("device" in updated_sensor, '"device" field must exist in onewire sensor')
        self.assertEqual(sensor["device"], updated_sensor["device"], '"offset" should not be updated')
        self.assertTrue("path" in updated_sensor, '"path" field must exist in onewire sensor')
        self.assertEqual(sensor["path"], updated_sensor["path"], '"path" should not be updated')
        self.assertTrue("offsetunit" in updated_sensor, '"offsetunit" field must exist in onewire sensor')
        self.assertEqual(updated_sensor["offsetunit"], SensorsUtils.TEMP_FAHRENHEIT, '"offsetunit" should be updated')
        self.assertTrue("interval" in updated_sensor, '"interval" field must exist in onewire sensor')
        self.assertEqual(updated_sensor["interval"], 180, '"interval" should be updated')

    def test_update_changes_device(self):
        sensor = {
            "lastupdate": 12345678,
            "uuid": "123-456-789",
            "name": "name",
            "interval": 120,
            "type": "temperature",
            "subtype": "onewire",
            "offset": 0,
            "offsetunit": SensorsUtils.TEMP_CELSIUS,
            "device": "28-old",
            "path": "old-path",
            "celsius": 20,
            "fahrenheit": 68,
        }
        addon = self.get_addon()

        def search_device(key, value):
            if key == "uuid":
                return sensor
            return None

        addon._search_device = search_device
        res = addon.update(
            sensor,
            {
                "name": "name",
                "interval": 120,
                "offset": 0,
                "offset_unit": SensorsUtils.TEMP_CELSIUS,
                "device": "28-new",
                "path": "new-path",
            },
        )

        updated = res["sensors"][0]
        self.assertEqual(updated["uuid"], "123-456-789", "Sensor uuid should stay the same")
        self.assertEqual(updated["device"], "28-new", "Onewire device should be updated")
        self.assertEqual(updated["path"], "new-path", "Onewire path should be updated")

    def test_update_rejects_used_device(self):
        sensor = {
            "lastupdate": 12345678,
            "uuid": "123-456-789",
            "name": "name",
            "interval": 120,
            "type": "temperature",
            "subtype": "onewire",
            "offset": 0,
            "offsetunit": SensorsUtils.TEMP_CELSIUS,
            "device": "28-old",
            "path": "old-path",
            "celsius": 20,
            "fahrenheit": 68,
        }
        addon = self.get_addon()

        def search_device(key, value):
            if key == "uuid":
                return sensor
            if key == "device" and value == "28-used":
                return {"uuid": "other-uuid", "device": "28-used"}
            return None

        addon._search_device = search_device
        with self.assertRaises(InvalidParameter) as cm:
            addon.update(
                sensor,
                {
                    "name": "name",
                    "interval": 120,
                    "offset": 0,
                    "offset_unit": SensorsUtils.TEMP_CELSIUS,
                    "device": "28-used",
                    "path": "used-path",
                },
            )
        self.assertEqual(cm.exception.message, 'Onewire device "28-used" is already used')

    def test_update_invalid_params(self):
        sensor = {
            "lastupdate": 12345678,
            "uuid": "123-456-789",
            "name": "name",
            "interval": 120,
            "type": "temperature",
            "subtype": "onewire",
            "offset": 0,
            "offsetunit": SensorsUtils.TEMP_CELSIUS,
            "device": "xxxxxx",
            "path": "path",
            "celsius": 20,
            "fahrenheit": 68,
        }
        addon = self.get_addon()

        def search_device_found_by_uuid(key, value):
            if key == "uuid":
                return {"name": "name"}
            return None

        with self.assertRaises(MissingParameter) as cm:
            addon.update(None, {"name": "name", "interval": 120, "offset": 0, "offset_unit": SensorsUtils.TEMP_CELSIUS})
        self.assertEqual(cm.exception.message, 'Parameter "sensor" is missing')
        addon._search_device = lambda k, v: None
        with self.assertRaises(InvalidParameter) as cm:
            addon.update(sensor, {"name": "name", "interval": 120, "offset": 0, "offset_unit": SensorsUtils.TEMP_CELSIUS})
        self.assertEqual(cm.exception.message, "Sensor does not exist")

        addon._search_device = search_device_found_by_uuid
        with self.assertRaises(MissingParameter) as cm:
            addon.update(sensor, {"name": None, "interval": 120, "offset": 0, "offset_unit": SensorsUtils.TEMP_CELSIUS})
        self.assertEqual(cm.exception.message, 'Parameter "name" is missing')
        with self.assertRaises(InvalidParameter) as cm:
            addon.update(sensor, {"name": "", "interval": 120, "offset": 0, "offset_unit": SensorsUtils.TEMP_CELSIUS})
        self.assertEqual(cm.exception.message, 'Parameter "name" is invalid (specified="")')
        addon._search_device = lambda k, v: {"name": "name"}
        with self.assertRaises(InvalidParameter) as cm:
            addon.update(sensor, {"name": "newname", "interval": 120, "offset": 0, "offset_unit": SensorsUtils.TEMP_CELSIUS})
        self.assertEqual(cm.exception.message, 'Name "newname" is already used')

        with self.assertRaises(MissingParameter) as cm:
            addon.update(sensor, {"name": "name", "interval": None, "offset": 0, "offset_unit": SensorsUtils.TEMP_CELSIUS})
        self.assertEqual(cm.exception.message, 'Parameter "interval" is missing')
        with self.assertRaises(InvalidParameter) as cm:
            addon.update(sensor, {"name": "name", "interval": 30, "offset": 0, "offset_unit": SensorsUtils.TEMP_CELSIUS})
        self.assertEqual(cm.exception.message, "Interval must be greater or equal than 60")

        with self.assertRaises(MissingParameter) as cm:
            addon.update(sensor, {"name": "name", "interval": 120, "offset": None, "offset_unit": SensorsUtils.TEMP_CELSIUS})
        self.assertEqual(cm.exception.message, 'Parameter "offset" is missing')

        with self.assertRaises(MissingParameter) as cm:
            addon.update(sensor, {"name": "name", "interval": 120, "offset": 0, "offset_unit": None})
        self.assertEqual(cm.exception.message, 'Parameter "offset_unit" is missing')
        with self.assertRaises(InvalidParameter) as cm:
            addon.update(sensor, {"name": "name", "interval": 120, "offset": 0, "offset_unit": ""})
        self.assertEqual(cm.exception.message, 'Parameter "offset_unit" is invalid (specified="")')
        with self.assertRaises(InvalidParameter) as cm:
            addon.update(sensor, {"name": "name", "interval": 120, "offset": 0, "offset_unit": "invalid"})
        self.assertEqual(cm.exception.message, 'Offset_unit value must be either "celsius" or "fahrenheit"')

    def test_task(self):
        sensor = {
            "lastupdate": 12345678,
            "uuid": "123-456-789",
            "name": "name",
            "interval": 120,
            "type": "temperature",
            "subtype": "onewire",
            "offset": 0,
            "offsetunit": SensorsUtils.TEMP_CELSIUS,
            "device": "xxxxxx",
            "path": "path",
            "celsius": 22,
            "fahrenheit": 71,
        }
        addon = self.get_addon()
        mock_read_temp = Mock(return_value=(20, 68))
        addon._read_onewire_temperature = mock_read_temp
        mock_update_value = Mock(return_value=True)
        addon.update_value = mock_update_value

        addon._task(sensor)
        self.assertEqual(mock_read_temp.call_count, 1, "read_onewire_temperature should be called")
        self.assertEqual(mock_update_value.call_count, 1, "update_value should be called")
        self.assertEqual(
            self.session.event_call_count("sensors.temperature.update"), 1, "Event temperature update should be called"
        )
        self.session.assert_event_called_with(
            "sensors.temperature.update", {"celsius": 20, "fahrenheit": 68, "sensor": "name", "lastupdate": session.AnyArg()}
        )

    def test_task_update_failed(self):
        sensor = {
            "lastupdate": 12345678,
            "uuid": "123-456-789",
            "name": "name",
            "interval": 120,
            "type": "temperature",
            "subtype": "onewire",
            "offset": 0,
            "offsetunit": SensorsUtils.TEMP_CELSIUS,
            "device": "xxxxxx",
            "path": "path",
            "celsius": 22,
            "fahrenheit": 71,
        }
        addon = self.get_addon()
        mock_read_temp = Mock(return_value=(20, 68))
        addon._read_onewire_temperature = mock_read_temp
        addon.update_value = Mock(return_value=False)

        try:
            addon._task(sensor)
        except:
            self.fail("Task should not fail")

        self.assertEqual(
            self.session.event_call_count("sensors.temperature.update"), 0, "Event temperature update should not be called"
        )

    def test_task_read_failed(self):
        sensor = {
            "lastupdate": 12345678,
            "uuid": "123-456-789",
            "name": "name",
            "interval": 120,
            "type": "temperature",
            "subtype": "onewire",
            "offset": 0,
            "offsetunit": SensorsUtils.TEMP_CELSIUS,
            "device": "xxxxxx",
            "path": "path",
            "celsius": 22,
            "fahrenheit": 71,
        }
        addon = self.get_addon()
        addon._read_onewire_temperature = Mock(return_value=(None, None))
        addon.update_value = Mock()

        addon._task(sensor)

        self.assertEqual(sensor["celsius"], 22, "Failed read must keep last temperature")
        self.assertFalse(addon.update_value.called, "Failed read must not publish sensor data")
        self.assertEqual(
            self.session.event_call_count("sensors.temperature.update"), 0, "Event temperature update should not be called"
        )

    def test_get_task(self):
        sensor = {
            "lastupdate": 12345678,
            "uuid": "123-456-789",
            "name": "name",
            "interval": 120,
            "type": "temperature",
            "subtype": "onewire",
            "offset": 0,
            "offsetunit": SensorsUtils.TEMP_CELSIUS,
            "device": "xxxxxx",
            "path": "path",
            "celsius": 22,
            "fahrenheit": 71,
        }
        addon = self.get_addon()

        task = addon.get_task(sensor)
        logging.info("==> %s", task)
        # self.assertEqual(task, sensor.mock_task)
        self.assertTrue(isinstance(task, Task), "Get_task should returns a Task instance")
        self.assertFalse(task.is_running(), "Task should not be launched")

        other = dict(sensor)
        other["uuid"] = "987-654-321"
        other["name"] = "other"
        other_task = addon.get_task(other)
        self.assertTrue(isinstance(other_task, Task), "Second onewire sensor should get a Task")
        self.assertIsNot(task, other_task, "Each onewire sensor should own its task")
        self.assertIs(addon.get_task(sensor), task, "Same onewire sensor should reuse its task")

    def test_process_event_install_driver(self):
        event = {
            "startup": False,
            "event": "system.driver.install",
            "params": {
                "drivername": "onewire",
                "installing": False,
                "success": True,
            },
        }
        addon = self.get_addon()
        self.session.add_mock_command(self.session.make_mock_command("reserve_gpio", data={"gpio": "GPIO4"}))
        self.session.add_mock_command(self.session.make_mock_command("delete_gpio", data=None))

        addon.process_event(event, None)
        self.assertEqual(self.session.command_call_count("reserve_gpio"), 1, "Reserve_gpio should be called")
        self.assertEqual(self.session.command_call_count("delete_gpio"), 0, "Delete_gpio should not be called")

    def test_process_event_install_driver_failed(self):
        event = {
            "startup": False,
            "event": "system.driver.install",
            "params": {
                "drivername": "onewire",
                "installing": False,
                "success": False,
            },
        }
        addon = self.get_addon()
        self.session.add_mock_command(self.session.make_mock_command("reserve_gpio", data={"gpio": "GPIO4"}))

        addon.process_event(event, None)
        self.assertEqual(self.session.command_call_count("reserve_gpio"), 0, "Reserve_gpio should not be called")

    def test_process_event_install_driver_reserve_failed(self):
        event = {
            "startup": False,
            "event": "system.driver.install",
            "params": {
                "drivername": "onewire",
                "installing": False,
                "success": True,
            },
        }
        addon = self.get_addon()
        self.session.add_mock_command(self.session.make_mock_command("reserve_gpio", fail=True))

        self.assertFalse(addon._reserve_onewire_gpio(), "Failed reservation should be reported")
        addon.process_event(event, None)
        self.assertEqual(self.session.command_call_count("reserve_gpio"), 2, "Reserve_gpio should be attempted")

    def test_process_event_install_unhandled_driver(self):
        event = {"startup": False, "event": "system.driver.install", "params": {"drivername": "unhandled"}}
        addon = self.get_addon()
        self.session.add_mock_command(self.session.make_mock_command("reserve_gpio", data=None))
        self.session.add_mock_command(self.session.make_mock_command("delete_gpio", data=None))

        addon.process_event(event, None)
        self.assertEqual(self.session.command_call_count("reserve_gpio"), 0, "Reserve_gpio should not be called")
        self.assertEqual(self.session.command_call_count("delete_gpio"), 0, "Delete_gpio should not be called")

    def test_process_event_uninstall_driver(self):
        event = {
            "startup": False,
            "event": "system.driver.uninstall",
            "params": {
                "drivername": "onewire",
                "uninstalling": False,
                "success": True,
            },
        }
        addon = self.get_addon()
        self.session.add_mock_command(self.session.make_mock_command("reserve_gpio", data=None))
        self.session.add_mock_command(self.session.make_mock_command("delete_gpio", data=None))
        self.session.add_mock_command(
            self.session.make_mock_command("get_reserved_gpios", data=[{"gpio": "GPIO4", "uuid": "123-456-789"}])
        )

        addon.process_event(event, None)
        self.assertEqual(self.session.command_call_count("reserve_gpio"), 0, "Reserve_gpio should not be called")
        self.assertEqual(self.session.command_call_count("get_reserved_gpios"), 1, "Get_reserved_gpio should be called")
        self.assertEqual(self.session.command_call_count("delete_gpio"), 1, "Delete_gpio should be called")
        self.session.assert_command_called_with("delete_gpio", {"device_uuid": "123-456-789"}, to="gpios")

    def test_process_event_uninstall_unhandled_driver(self):
        event = {"startup": False, "event": "system.driver.uninstall", "params": {"drivername": "unhandled"}}
        addon = self.get_addon()
        self.session.add_mock_command(self.session.make_mock_command("reserve_gpio", data=None))
        self.session.add_mock_command(self.session.make_mock_command("delete_gpio", data=None))

        addon.process_event(event, None)
        self.assertEqual(self.session.command_call_count("reserve_gpio"), 0, "Reserve_gpio should not be called")
        self.assertEqual(self.session.command_call_count("delete_gpio"), 0, "Delete_gpio should not be called")

    def test_get_onewire_devices(self):
        addon = self.get_addon()
        driver = addon.drivers["onewire"]
        driver.is_installed = lambda: True
        path = os.path.join(addon.ONEWIRE_PATH, "28-0000054c2ec2", "w1_slave")
        os.makedirs(os.path.dirname(path))
        path = os.path.join(addon.ONEWIRE_PATH, "28-0000054c2ec4", "w1_slave")
        os.makedirs(os.path.dirname(path))

        devices = self.module.get_onewire_devices()
        self.assertTrue(isinstance(devices, list), "Get_onewire_devices should returns list")
        self.assertEqual(len(devices), 2, "Number of returned onewire devices is invalid")
        device = devices[0]
        self.assertTrue("path" in device, 'Field "path" should exists in onewire device')
        self.assertTrue("device" in device, 'Field "device" should exists in onewire device')

    def test_get_onewire_devices_with_driver_not_installed(self):
        addon = self.get_addon()
        driver = addon.drivers["onewire"]
        driver.is_installed = lambda: False

        with self.assertRaises(CommandError) as cm:
            self.module.get_onewire_devices()
        self.assertEqual(cm.exception.message, "Onewire driver is not installed")

    def test_get_onewire_devices_without_addon(self):
        self.module.addons_by_name.pop("SensorOnewire")
        with self.assertRaises(CommandError) as cm:
            self.module.get_onewire_devices()
        self.assertEqual(cm.exception.message, "Onewire sensor support is not available")

    def test_on_start_reserves_gpio_when_driver_installed(self):
        addon = self.get_addon()
        addon.onewire_driver.is_installed = Mock(return_value=True)
        self.session.add_mock_command(self.session.make_mock_command("reserve_gpio", data={"gpio": "GPIO4"}))

        addon._on_start()

        self.assertEqual(
            self.session.command_call_count("reserve_gpio"), 1, "Reserve_gpio should be called when driver is installed"
        )

    def test_on_start_skips_reservation_when_driver_missing(self):
        addon = self.get_addon()
        addon.onewire_driver.is_installed = Mock(return_value=False)
        self.session.add_mock_command(self.session.make_mock_command("reserve_gpio", data={"gpio": "GPIO4"}))

        addon._on_start()

        self.assertEqual(
            self.session.command_call_count("reserve_gpio"), 0, "Reserve_gpio should not be called when driver is missing"
        )
