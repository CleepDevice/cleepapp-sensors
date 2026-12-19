import copy
import logging
import sys
import unittest

from cleep.libs.tests import session

sys.path.append("../")
from unittest.mock import Mock

from cleep.exception import CommandError, InvalidParameter, MissingParameter
from cleep.libs.tests.common import get_log_level

from backend.sensor import Sensor
from backend.sensors import Sensors
from backend.sensorscontactcloseevent import SensorsContactCloseEvent
from backend.sensorscontactopenevent import SensorsContactOpenEvent
from backend.sensorscontactupdateevent import SensorsContactUpdateEvent
from backend.sensorsdht22updateevent import SensorsDht22UpdateEvent
from backend.sensorshumidityupdateevent import SensorsHumidityUpdateEvent
from backend.sensorsimushockevent import SensorsImuShockEvent
from backend.sensorsimuupdateevent import SensorsImuUpdateEvent
from backend.sensorsmotionoffevent import SensorsMotionOffEvent
from backend.sensorsmotiononevent import SensorsMotionOnEvent
from backend.sensorsmotionupdateevent import SensorsMotionUpdateEvent
from backend.sensorsnfcawayevent import SensorsNfcAwayEvent
from backend.sensorsnfcdetectedevent import SensorsNfcDetectedEvent
from backend.sensorsnfcupdateevent import SensorsNfcUpdateEvent
from backend.sensorstemperatureupdateevent import SensorsTemperatureUpdateEvent

LOG_LEVEL = get_log_level()


class FakeSensor(Sensor):
    TYPES = ["test"]
    SUBTYPE = "fake"

    def __init__(self, sensors):
        Sensor.__init__(self, sensors)
        self.update_call = 0
        self.add_call = 0
        self.delete_call = 0
        self.raspi_gpios = None

    def injected_method(self):
        pass

    def update(self, sensor, params):
        self.update_call += 1
        gpio = {
            "name": params.get("name") + "_fake",
        }
        sensor["name"] = params.get("name")
        return {
            "gpios": [
                gpio,
            ],
            "sensors": [
                sensor,
            ],
        }

    def add(self, params):
        self.add_call += 1
        gpio = {
            "name": params.get("name") + "_fake",
            "gpio": params.get("gpio"),
        }
        sensor = {
            "name": params.get("name"),
            "type": "test",
            "subtype": "fake",
        }
        return {
            "gpios": [
                gpio,
            ],
            "sensors": [sensor],
        }

    def task(self):
        pass

    def get_task(self, sensors):
        self.task = Mock()
        return self.task


class FakeDriver:
    def __init__(self):
        self.name = "fakedriver"

    def is_installed(self):
        return True


class SensorsTests(unittest.TestCase):

    ADD_GPIO_DATA = {
        "uuid": "123-456-789-123",
        "pin": 666,
        "gpio": "GPIO18",
    }
    UPDATE_GPIO_DATA = {
        "uuid": "123-456-789-123",
        "pin": 666,
        "gpio": "GPIO18",
    }

    def setUp(self):
        logging.basicConfig(level=LOG_LEVEL, format="%(asctime)s %(name)s:%(lineno)d %(levelname)s : %(message)s")
        self.session = session.TestSession(self)

    def init_session(self, start_module=True, mock_on_start=True, mock_on_stop=True):
        self.module = self.session.setup(Sensors, mock_on_start=mock_on_start, mock_on_stop=mock_on_stop)

        self.session.add_mock_command(self.session.make_mock_command("get_raspi_gpios", data={"GPIO18": 56}))

        # overwrite sensors by fake one
        self.module.addons_by_name = {}
        self.module.addons_by_type = {}
        self.module._tasks_by_device_uuid = {}
        self.addon = FakeSensor(self.module)
        self.module._register_addon(self.addon)

        if start_module:
            self.session.start_module(self.module)

    def tearDown(self):
        self.session.clean()

    def test_on_start(self):
        self.init_session(False, mock_on_start=False)
        sensor = {
            "uuid": "123-456-789",
            "type": "test",
            "subtype": "fake",
            "gpios": [{"gpio": "GPIO18", "uuid": "666-666-666", "pin": 18}],
            "name": "sensor1",
        }
        self.module._start_sensor_task = Mock()
        self.module.get_module_devices = Mock(return_value={sensor["uuid"]: sensor})

        self.session.start_module(self.module)

        self.assertTrue(self.session.command_called("get_raspi_gpios"))
        self.assertIsNotNone(self.addon.raspi_gpios)
        self.module._start_sensor_task.assert_called_with(session.AnyArg(), [sensor])

    def test_on_start_with_unsupported_sensor_type(self):
        self.init_session(False, mock_on_start=False)
        sensor = {
            "uuid": "123-456-789",
            "type": "dummy",
            "subtype": "fake",
            "gpios": [{"gpio": "GPIO18", "uuid": "666-666-666", "pin": 18}],
            "name": "sensor1",
        }
        self.module._start_sensor_task = Mock()
        self.module.get_module_devices = Mock(return_value={sensor["uuid"]: sensor})

        self.session.start_module(self.module)

        self.assertFalse(self.module._start_sensor_task.call_count)

    def test_register_addon_duplicate(self):
        self.init_session(True)
        with self.assertRaises(Exception) as cm:
            self.module._register_addon(self.addon)
        self.assertEqual(str(cm.exception), 'Subtype "fake" already registered in type "test"')

    def test_sensor_init_ok(self):
        self.init_session(True)
        # test addons init
        logging.debug("addons_by_name: %s" % self.module.addons_by_name)
        self.assertEqual(len(self.module.addons_by_name), 1)

        # test addon method injection
        self.assertTrue(hasattr(self.module, "injected_method"))
        self.assertTrue(callable(getattr(self.module, "injected_method")))

    def test_get_module_config(self):
        self.init_session(True)
        config = self.module.get_module_config()
        self.assertIsNotNone(config, "Invalid config")
        self.assertTrue("drivers" in config, '"drivers" key doesn\'t exist in config')

    def test_get_module_config_with_driver(self):
        self.init_session(True)
        driver = FakeDriver()
        self.addon.drivers[driver.name] = driver

        config = self.module.get_module_config()
        self.assertTrue(driver.name in config["drivers"], "Driver info should be returned")
        self.assertEqual(config["drivers"][driver.name], True, "Driver should be returned as installed")

        driver.is_installed = lambda: False
        config = self.module.get_module_config()
        self.assertEqual(config["drivers"][driver.name], False, "Driver should be returned as not installed")

    def test_get_module_devices(self):
        self.init_session(True)
        self.session.add_mock_command(self.session.make_mock_command("add_gpio", data=self.ADD_GPIO_DATA))

        data = {
            "name": "aname",
            "gpio": "GPIO18",
        }
        self.module.add_sensor("test", "fake", data)
        devices = self.module.get_module_devices()
        self.assertIsNotNone(devices, "get_module_devices returns None")
        self.assertEqual(len(devices), 1, "get_module_devices should return single sensor")

    def test_get_raspi_gpios_with_error(self):
        self.init_session(True)
        self.session.set_mock_command_fail("get_raspi_gpios")

        res = self.module._get_raspi_gpios()
        self.assertTrue(type(res) is dict, "Invalid type of _get_raspi_gpios. Must be dict")
        self.assertEqual(len(res), 0, "_get_raspi_gpios must return empty dict when error")

    def test_get_assigned_gpios(self):
        self.init_session(True)
        self.session.add_mock_command(self.session.make_mock_command("get_assigned_gpios", data=["GPIO18"]))

        res = self.module._get_assigned_gpios()
        logging.debug("Assigned gpios: %s" % res)

        self.assertTrue(type(res) is list, "Invalid type of _get_assigned_gpios. Must be list")
        self.assertNotEqual(len(res), 0, "_get_assigned_gpios must return non empty list")

    def test_get_assigned_gpios_with_error(self):
        self.init_session(True)
        self.session.add_mock_command(self.session.make_mock_command("get_assigned_gpios", fail=True))

        res = self.module._get_assigned_gpios()
        self.assertTrue(type(res) is list, "Invalid type of _get_assigned_gpios. Must be list")
        self.assertEqual(len(res), 0, "_get_assigned_gpios must return empty list when error")

    def test_fix_gpio_device(self):
        self.init_session(True)
        gpio = {
            "gpio": "GPIO13",
            "inverted": False,
            "keep": False,
            "mode": "input",
            "name": "motion_motion",
            "on": False,
            "owner": "sensors",
            "pin": 33,
            "subtype": "input",
            "type": "gpio",
            "uuid": "6904d46d-f85f-4991-9255-e94dc68bda4a",
        }

        fixed = self.module._fix_gpio_device(gpio)
        logging.debug("Fixed 1: %s" % fixed)
        self.assertFalse("uuid" in fixed)
        self.assertTrue("device_uuid" in fixed)

        del gpio["uuid"]
        fixed = self.module._fix_gpio_device(gpio)
        logging.debug("Fixed 2: %s" % fixed)
        self.assertFalse("uuid" in fixed)
        self.assertFalse("device_uuid" in fixed)
        self.assertEqual(len(fixed.keys()), len(gpio.keys()))

    def test_add_sensor(self):
        self.init_session(True)
        self.session.add_mock_command(self.session.make_mock_command("add_gpio", data=self.ADD_GPIO_DATA))
        mock_start = Mock()
        self.module._start_sensor_task = mock_start
        mock_stop = Mock()
        self.module._stop_sensor_task = mock_start

        data = {
            "name": "aname",
            "gpio": "GPIO18",
        }
        sensors = self.module.add_sensor("test", "fake", data)
        self.assertTrue(isinstance(sensors, list), "add_sensor should returns list")
        self.assertEqual(len(sensors), 1, "add_sensor should returns one sensor")

        devices = self.module.get_module_devices()
        self.assertEqual(len(devices), 1, "get_devices should return only one device")
        device = list(devices.values())[0]

        # check _fill_sensor
        self.assertEqual(len(device["gpios"]), 1, "Device gpios are missing")
        self.assertTrue("gpio" in device["gpios"][0], 'Device gpio should contains "gpio" field')
        self.assertTrue("pin" in device["gpios"][0], 'Device gpio should contains "pin" field')
        self.assertTrue("uuid" in device["gpios"][0], 'Device gpio should contains "uuid" field')

        # check command handlers
        self.assertEqual(self.session.command_call_count("add_gpio"), 1, "add_gpio should be called once")

        # check task
        self.assertEqual(mock_start.call_count, 1, "_start_sensor_task should be called")
        self.assertEqual(mock_stop.call_count, 0, "_stop_sensor_task should not be called")

    def test_add_sensor_with_invalid_sensor_type(self):
        self.init_session(True)
        data = {
            "name": "aname",
            "gpio": "GPIO18",
        }
        with self.assertRaises(CommandError) as cm:
            self.module.add_sensor("test", "temp", data)
        self.assertEqual(cm.exception.message, 'Sensor subtype "temp" doesn\'t exist')

    def test_add_sensor_keeps_invalid_parameter(self):
        self.init_session(True)
        self.addon.add = Mock(side_effect=InvalidParameter('Name "aname" is already used'))

        with self.assertRaises(InvalidParameter) as cm:
            self.module.add_sensor("test", "fake", {"name": "aname", "gpio": "GPIO18"})
        self.assertEqual(cm.exception.message, 'Name "aname" is already used')

    def test_add_sensor_with_add_gpio_failed(self):
        self.init_session(True)
        self.session.add_mock_command(self.session.make_mock_command("add_gpio", fail=True))
        self.session.add_mock_command(self.session.make_mock_command("delete_gpio", data=True))
        mock_start = Mock()
        self.module._start_sensor_task = mock_start
        mock_stop = Mock()
        self.module._stop_sensor_task = mock_start

        data = {
            "name": "aname",
            "gpio": "GPIO18",
        }
        with self.assertRaises(CommandError) as cm:
            self.module.add_sensor("test", "fake", data)
        self.assertEqual(cm.exception.message, 'TEST: command "add_gpio" fails for tests')

        self.assertEqual(self.session.command_call_count("add_gpio"), 1, "add_gpio should be called")
        self.assertEqual(self.session.command_call_count("delete_gpio"), 0, "delete_gpio should not be called")

        devices = self.module.get_module_devices()
        self.assertEqual(len(devices), 0, "No sensor should be saved")

        # check task
        self.assertEqual(mock_start.call_count, 0, "_start_sensor_task should not be called")
        self.assertEqual(mock_stop.call_count, 0, "_stop_sensor_task should not be called")

    def test_add_sensor_with_add_device_failed(self):
        self.init_session(True)
        self.session.add_mock_command(self.session.make_mock_command("add_gpio", data=self.ADD_GPIO_DATA))
        self.session.add_mock_command(self.session.make_mock_command("delete_gpio", data=True))
        self.module._add_device = Mock(return_value=None)
        mock_start = Mock()
        self.module._start_sensor_task = mock_start
        mock_stop = Mock()
        self.module._stop_sensor_task = mock_start

        data = {"name": "aname", "gpio": "GPIO18"}
        with self.assertRaises(CommandError) as cm:
            self.module.add_sensor("test", "fake", data)
        self.assertEqual(cm.exception.message, "Unable to save new sensor")

        self.assertEqual(self.session.command_call_count("add_gpio"), 1, "add_gpio should be called")
        self.assertEqual(self.session.command_call_count("delete_gpio"), 1, "delete_gpio should be called")

        devices = self.module.get_module_devices()
        self.assertEqual(len(devices), 0, "No sensor should be saved")

        # check task
        self.assertEqual(mock_start.call_count, 0, "_start_sensor_task not should be called")
        self.assertEqual(mock_stop.call_count, 0, "_stop_sensor_task not should be called")

    def test_add_sensor_with_second_add_device_failed(self):
        sensor1 = {"name": "aname_hum", "type": "hum", "subtype": "fake", "gpios": []}
        sensor2 = {"name": "aname_temp", "type": "temp", "subtype": "fake", "gpios": []}
        gpio1 = {
            "name": "aname",
            "type": "test",
            "subtype": "fake",
            "gpios": [{"uuid": "123-456-789-123", "pin": 666, "gpio": "GPIO18"}],
        }
        self.init_session(True)
        self.session.add_mock_command(self.session.make_mock_command("add_gpio", data=self.ADD_GPIO_DATA))
        self.session.add_mock_command(self.session.make_mock_command("delete_gpio", data=True))
        mock_start = Mock()
        self.module._start_sensor_task = mock_start
        mock_stop = Mock()
        self.module._stop_sensor_task = mock_start
        sensor1_uuid = copy.deepcopy(sensor1)
        sensor1_uuid.update({"uuid": "1234567890"})
        sensor2_uuid = copy.deepcopy(sensor2)
        sensor2_uuid.update({"uuid": "0987654321"})
        self.module._add_device = Mock(side_effect=[sensor1_uuid, None])
        self.addon.add = Mock(return_value={"gpios": [gpio1], "sensors": [sensor1, sensor2]})
        self.module._delete_device = Mock()

        data = {"name": "aname", "gpio": "GPIO18"}
        with self.assertRaises(CommandError) as cm:
            self.module.add_sensor("test", "fake", data)
        self.assertEqual(cm.exception.message, "Unable to save new sensor")

        self.assertEqual(self.session.command_call_count("add_gpio"), 1, "add_gpio should be called")
        self.assertEqual(self.session.command_call_count("delete_gpio"), 1, "delete_gpio should be called")

        devices = self.module.get_module_devices()
        self.assertEqual(len(devices), 0, "No sensor should be saved")
        self.module._delete_device.assert_called_with(sensor1_uuid["uuid"])

        # check task
        self.assertEqual(mock_start.call_count, 0, "_start_sensor_task not should be called")
        self.assertEqual(mock_stop.call_count, 0, "_stop_sensor_task not should be called")

    def test_update_sensor(self):
        self.init_session(True)
        mock_start = Mock()
        mock_stop = Mock()
        self.session.add_mock_command(self.session.make_mock_command("add_gpio", data=self.UPDATE_GPIO_DATA))
        self.session.add_mock_command(self.session.make_mock_command("update_gpio", self.UPDATE_GPIO_DATA))
        self.module._start_sensor_task = mock_start
        self.module._stop_sensor_task = mock_stop

        data = {
            "name": "aname",
            "gpio": "gpio18",
        }
        sensors = self.module.add_sensor("test", "fake", data)
        added_sensor = sensors[0]

        new_data = {
            "name": "newname",
        }
        sensors = self.module.update_sensor(added_sensor["uuid"], new_data)
        self.assertTrue(isinstance(sensors, list), "update_sensor should returns list")
        self.assertEqual(len(sensors), 1, "update_sensor should return one sensor")

        devices = self.module.get_module_devices()
        self.assertEqual(len(devices), 1, "get_module_devices should returns 1 device")
        updated_sensor = list(devices.values())[0]
        self.assertEqual(self.session.command_call_count("update_gpio"), 1, "Update gpio should be called")

        # check _fill_sensor
        self.assertEqual(len(updated_sensor["gpios"]), 1, "Device gpios are missing")
        self.assertTrue("gpio" in updated_sensor["gpios"][0], 'Device gpio should contains "gpio" field')
        self.assertTrue("pin" in updated_sensor["gpios"][0], 'Device gpio should contains "pin" field')
        self.assertTrue("uuid" in updated_sensor["gpios"][0], 'Device gpio should contains "uuid" field')
        self.assertEqual(updated_sensor["gpios"][0]["gpio"], added_sensor["gpios"][0]["gpio"], "Gpio field shouldn't be updated")
        self.assertEqual(updated_sensor["gpios"][0]["pin"], added_sensor["gpios"][0]["pin"], "Pin field shouldn't be updated")
        self.assertEqual(updated_sensor["gpios"][0]["uuid"], added_sensor["gpios"][0]["uuid"], "Pin field shouldn't be updated")

        # check task
        self.assertEqual(mock_start.call_count, 2, "_start_sensor_task should be called twice (add + update)")
        self.assertEqual(mock_stop.call_count, 1, "_stop_sensor_task should be called")

    def test_update_sensor_no_addon_found(self):
        self.init_session()
        sensor = {
            "uuid": "1234567890",
            "name": "aname",
            "type": "test",
            "subtype": "fake",
            "gpios": [{"uuid": "123-456-789-123", "pin": 666, "gpio": "GPIO18"}],
        }
        self.module._get_device = Mock(return_value=sensor)
        self.module._get_addon = Mock(return_value=None)

        with self.assertRaises(CommandError) as cm:
            self.module.update_sensor(sensor["uuid"], sensor)
        self.assertEqual(str(cm.exception), 'Unhandled sensor type "test-fake"')

    def test_update_sensor_with_invalid_params(self):
        self.init_session(True)
        data = {
            "name": "aname",
            "gpio": "gpio18",
        }

        with self.assertRaises(MissingParameter) as cm:
            self.module.update_sensor(None, data)
        self.assertEqual(cm.exception.message, "Uuid parameter is missing")

        with self.assertRaises(MissingParameter) as cm:
            self.module.update_sensor("", data)
        self.assertEqual(cm.exception.message, "Uuid parameter is missing")

        self.session.add_mock_command(self.session.make_mock_command("add_gpio", data=self.UPDATE_GPIO_DATA))
        sensors = self.module.add_sensor("test", "fake", data)
        added_sensor = sensors[0]

        with self.assertRaises(InvalidParameter) as cm:
            self.module.update_sensor("666-666-666", data)
        self.assertEqual(cm.exception.message, 'Sensor with uuid "666-666-666" doesn\'t exist')

    def test_update_sensor_with_update_gpio_failed(self):
        self.init_session(True)
        self.session.add_mock_command(self.session.make_mock_command("add_gpio", data=self.UPDATE_GPIO_DATA))
        self.session.add_mock_command(self.session.make_mock_command("update_gpio", fail=True))
        mock_start = Mock()
        mock_stop = Mock()
        self.module._start_sensor_task = mock_start
        self.module._stop_sensor_task = mock_stop

        data = {
            "name": "aname",
            "gpio": "GPIO18",
        }
        sensors = self.module.add_sensor("test", "fake", data)
        added_sensor = sensors[0]

        new_data = {
            "name": "newname",
        }
        with self.assertRaises(CommandError) as cm:
            self.module.update_sensor(added_sensor["uuid"], new_data)
        self.assertEqual(cm.exception.message, 'TEST: command "update_gpio" fails for tests')

        devices = self.module.get_module_devices()
        self.assertEqual(len(devices), 1, "One sensor should be exist")

        # check task
        self.assertEqual(mock_start.call_count, 1, "_start_sensor_task should be called only once (during add)")
        self.assertEqual(mock_stop.call_count, 0, "_stop_sensor_task not should be called")

    def test_update_sensor_with_update_device_failed(self):
        self.init_session(True)
        self.session.add_mock_command(self.session.make_mock_command("add_gpio", data=self.UPDATE_GPIO_DATA))
        self.module._update_device = Mock(return_value=None)
        self.session.add_mock_command(self.session.make_mock_command("update_gpio", fail=False))
        mock_start = Mock()
        mock_stop = Mock()
        self.module._start_sensor_task = mock_start
        self.module._stop_sensor_task = mock_stop

        data = {
            "name": "aname",
            "gpio": "GPIO18",
        }
        sensors = self.module.add_sensor("test", "fake", data)
        added_sensor = sensors[0]

        new_data = {
            "name": "newname",
        }
        with self.assertRaises(CommandError) as cm:
            self.module.update_sensor(added_sensor["uuid"], new_data)
        self.assertEqual(cm.exception.message, "Unable to update sensor")

        devices = self.module.get_module_devices()
        self.assertEqual(len(devices), 1, "One sensor should be exist")

        # check task
        self.assertEqual(mock_start.call_count, 1, "_start_sensor_task should be called only once (during add)")
        self.assertEqual(mock_stop.call_count, 0, "_stop_sensor_task not should be called")

    def test_delete_sensor(self):
        self.init_session(True)
        self.session.add_mock_command(self.session.make_mock_command("add_gpio", data=self.UPDATE_GPIO_DATA))
        self.session.add_mock_command(self.session.make_mock_command("delete_gpio", data=True))
        self.session.add_mock_command(self.session.make_mock_command("is_reserved_gpio", data=False))
        mock_start = Mock()
        mock_stop = Mock()
        self.module._start_sensor_task = mock_start
        self.module._stop_sensor_task = mock_stop

        data = {
            "name": "aname",
            "gpio": "GPIO18",
        }
        sensors = self.module.add_sensor("test", "fake", data)
        added_sensor = sensors[0]

        res = self.module.delete_sensor(added_sensor["uuid"])
        self.assertTrue(isinstance(res, bool), "delete_sensor should returns bool")

        devices = self.module.get_module_devices()
        self.assertEqual(len(devices), 0, "get_module_devices should returns 0 device")

        self.assertEqual(self.session.command_call_count("delete_gpio"), 1, "Delete gpio should be called")
        self.session.assert_command_called_with("is_reserved_gpio", {"gpio": "GPIO18"}, to="gpios")

        # check task
        self.assertEqual(mock_start.call_count, 1, "_start_sensor_task should be called only once (during add)")
        self.assertEqual(mock_stop.call_count, 1, "_stop_sensor_task should be called once (during deletion)")

    def test_delete_sensor_no_addon_found(self):
        self.init_session()
        sensor = {
            "uuid": "1234567890",
            "name": "aname",
            "type": "test",
            "subtype": "fake",
            "gpios": [{"uuid": "123-456-789-123", "pin": 666, "gpio": "GPIO18"}],
        }
        self.module._get_device = Mock(return_value=sensor)
        self.module._get_addon = Mock(return_value=None)

        with self.assertRaises(CommandError) as cm:
            self.module.delete_sensor("1234567890")
        self.assertEqual(str(cm.exception), 'Unhandled sensor type "test-fake"')

    def test_delete_sensor_with_invalid_params(self):
        self.init_session(True)
        with self.assertRaises(MissingParameter) as cm:
            self.module.delete_sensor(None)
        self.assertEqual(cm.exception.message, "Uuid parameter is missing")

        with self.assertRaises(MissingParameter) as cm:
            self.module.delete_sensor("")
        self.assertEqual(cm.exception.message, "Uuid parameter is missing")

        with self.assertRaises(InvalidParameter) as cm:
            self.module.delete_sensor("123-456-123")
        self.assertEqual(cm.exception.message, 'Sensor with uuid "123-456-123" doesn\'t exist')

    def test_delete_sensor_with_is_reserved_gpio_failed(self):
        self.init_session(True)
        self.session.add_mock_command(self.session.make_mock_command("add_gpio", self.UPDATE_GPIO_DATA))
        self.session.add_mock_command(self.session.make_mock_command("delete_gpio", data=True))
        self.session.add_mock_command(self.session.make_mock_command("is_reserved_gpio", fail=True))

        data = {
            "name": "aname",
            "gpio": "GPIO18",
        }
        sensors = self.module.add_sensor("test", "fake", data)
        added_sensor = sensors[0]

        with self.assertRaises(CommandError) as cm:
            self.module.delete_sensor(added_sensor["uuid"])
        self.assertEqual(cm.exception.message, 'TEST: command "is_reserved_gpio" fails for tests')

    def test_delete_sensor_with_delete_gpio_failed(self):
        self.init_session(True)
        self.session.add_mock_command(self.session.make_mock_command("add_gpio", data=self.UPDATE_GPIO_DATA))
        self.session.add_mock_command(self.session.make_mock_command("is_reserved_gpio", fail=False))
        self.session.add_mock_command(self.session.make_mock_command("delete_gpio", fail=True))

        data = {
            "name": "aname",
            "gpio": "GPIO18",
        }
        sensors = self.module.add_sensor("test", "fake", data)
        added_sensor = sensors[0]

        try:
            self.module.delete_sensor(added_sensor["uuid"])
        except:
            self.fail("Should not failed deleting gpio device")

    def test_delete_sensor_with_reserved_gpio(self):
        self.init_session(True)
        self.session.add_mock_command(self.session.make_mock_command("add_gpio", self.UPDATE_GPIO_DATA))
        self.session.add_mock_command(self.session.make_mock_command("delete_gpio", data=True))
        self.session.add_mock_command(self.session.make_mock_command("is_reserved_gpio", data=True))
        mock_start = Mock()
        mock_stop = Mock()
        self.module._start_sensor_task = mock_start
        self.module._stop_sensor_task = mock_stop

        data = {
            "name": "aname",
            "gpio": "GPIO18",
        }
        sensors = self.module.add_sensor("test", "fake", data)
        added_sensor = sensors[0]

        res = self.module.delete_sensor(added_sensor["uuid"])
        self.assertTrue(isinstance(res, bool), "delete_sensor should returns bool")

        devices = self.module.get_module_devices()
        self.assertEqual(len(devices), 0, "get_module_devices should returns 0 device")

        self.assertEqual(self.session.command_call_count("delete_gpio"), 0, "Delete gpio should not be called for reserved gpio")
        self.session.assert_command_called_with("is_reserved_gpio", {"gpio": "GPIO18"}, to="gpios")

        # check task
        self.assertEqual(mock_start.call_count, 1, "_start_sensor_task should be called only once (during add)")
        self.assertEqual(mock_stop.call_count, 1, "_stop_sensor_task should be called once (during deletion)")

    def test_delete_sensor_with_gpio_still_used(self):
        self.init_session(True)
        self.session.add_mock_command(self.session.make_mock_command("delete_gpio", data=True))
        self.session.add_mock_command(self.session.make_mock_command("is_reserved_gpio", data=False))

        sensor1 = {
            "uuid": "123-456-789",
            "type": "test",
            "subtype": "fake",
            "gpios": [{"gpio": "GPIO18", "uuid": "666-666-666", "pin": 18}],
            "name": "sensor1",
        }
        sensor2 = {
            "uuid": "321-654-987",
            "type": "test",
            "subtype": "fake",
            "gpios": [{"gpio": "GPIO18", "uuid": "666-666-666", "pin": 18}],
            "name": "sensor2",
        }
        self.module._add_device(sensor1)
        self.module._add_device(sensor2)

        res = self.module.delete_sensor(sensor1["uuid"])
        self.assertTrue(res, "Sensor should be deleted")
        self.assertEqual(self.session.command_call_count("delete_gpio"), 0, "Gpio should not be deleted")

    def test_search_by_gpio(self):
        self.init_session(True)
        self.session.add_mock_command(self.session.make_mock_command("add_gpio", self.ADD_GPIO_DATA))

        data = {
            "name": "aname",
            "gpio": "GPIO18",
        }
        sensors = self.module.add_sensor("test", "fake", data)
        added_sensor = sensors[0]
        logging.error(added_sensor)

        sensor = self.module._search_by_gpio(added_sensor["gpios"][0]["uuid"])
        self.assertIsNotNone(sensor)
        self.assertEqual(sensor["name"], data["name"], "Found sensor should have same name")

    def test_search_by_gpio_with_unknown_gpio_uuid(self):
        self.init_session(True)
        self.session.add_mock_command(self.session.make_mock_command("add_gpio", self.ADD_GPIO_DATA))

        data = {
            "name": "aname",
            "gpio": "GPIO18",
        }
        sensors = self.module.add_sensor("test", "fake", data)
        added_sensor = sensors[0]
        logging.error(added_sensor)

        sensor = self.module._search_by_gpio("666-666-666-666")
        self.assertIsNone(sensor)

    """
    Event
    """

    def test_receive_startup_event_rejected(self):
        self.init_session(True)
        mock = Mock()
        self.addon.process_event = mock

        event = {"startup": True, "event": "system.startup.fake"}
        self.module.on_event(event)
        self.assertEqual(mock.call_count, 0, "Addon process_event should not be called")

    def test_receive_install_driver_event(self):
        self.init_session(True)
        self.addon.process_event = Mock()
        self.addon.has_drivers = Mock(return_value=True)

        install_event = {"startup": False, "event": "system.driver.install"}
        self.module.on_event(install_event)
        self.assertEqual(self.addon.process_event.call_count, 1, "Addon process_event should be called")
        self.assertEqual(self.addon.process_event.call_args.args[0], install_event, "Process_event first param should be event")
        self.assertIsNone(
            self.addon.process_event.call_args.args[1], "Process_event sensors value should be None for driver event"
        )

    def test_receive_uninstall_driver_event(self):
        self.init_session(True)
        self.addon.process_event = Mock()
        self.addon.has_drivers = Mock(return_value=True)

        uninstall_event = {"startup": False, "event": "system.driver.uninstall"}
        self.module.on_event(uninstall_event)
        self.assertEqual(self.addon.process_event.call_count, 1, "Addon process_event should be called")
        self.assertEqual(self.addon.process_event.call_args.args[0], uninstall_event, "Process_event first param should be event")
        self.assertIsNone(
            self.addon.process_event.call_args.args[1], "Process_event sensors value should be None for driver event"
        )

    def test_receive_drop_init_gpio_event(self):
        self.init_session(True)
        self.addon.process_event = Mock()

        event = {"event": "gpios.gpio.on", "startup": False, "params": {"init": True}}
        self.module.on_event(event)
        self.assertEqual(self.addon.process_event.call_count, 0, "Init gpio event should be dropped")

    def test_receive_gpio_event(self):
        self.init_session(True)
        mock = Mock()
        self.addon.process_event = mock
        self.module._search_by_gpio = Mock(
            return_value={
                "uuid": "123-456-789",
                "type": "test",
                "subtype": "fake",
                "name": "aname",
            }
        )

        event = {
            "event": "gpios.gpio.on",
            "startup": False,
            "device_id": "123-456-789",
            "params": {
                "init": False,
            },
        }
        self.module.on_event(event)
        self.assertEqual(mock.call_count, 1, "Addon process_event should be called")

    def test_receive_gpio_event_with_no_sensor_found(self):
        self.init_session(True)
        mock = Mock()
        self.addon.process_event = mock
        self.module._search_by_gpio = Mock(return_value=None)

        event = {
            "event": "gpios.gpio.on",
            "startup": False,
            "device_id": "123-456-789",
            "params": {
                "init": False,
            },
        }
        self.module.on_event(event)
        self.assertEqual(mock.call_count, 0, "Addon process_event should not be called")

    def test_receive_gpio_event_with_no_addon_found(self):
        self.init_session(True)
        mock = Mock()
        self.addon.process_event = mock
        self.module._search_by_gpio = Mock(
            return_value={
                "uuid": "123-456-789",
                "type": "invalidtype",
                "subtype": "fake",
                "name": "aname",
            }
        )

        event = {
            "event": "gpios.gpio.on",
            "startup": False,
            "device_id": "123-456-789",
            "params": {
                "init": False,
            },
        }
        self.module.on_event(event)
        self.assertEqual(mock.call_count, 0, "Addon process_event should not be called")

    """
    Task
    """

    def test_start_sensor_task(self):
        self.init_session(True)
        sensor = {"name": "aname", "gpios": [{"uuid": "987-654-321", "gpio": "GPIO18", "pin": 18}], "uuid": "123-456-789"}
        mock_task = Mock()
        self.module._start_sensor_task(
            mock_task,
            [
                sensor,
            ],
        )

        self.assertEqual(len(self.module._tasks_by_device_uuid), 1, "Start_sensor_task should save task")
        self.assertEqual(
            list(self.module._tasks_by_device_uuid.keys())[0], sensor["uuid"], "Task should be saved with sensor uuid"
        )
        mock_task.start.assert_called()

    def test_start_sensor_task_does_not_restart_running_task(self):
        self.init_session(True)
        sensor = {"name": "aname", "gpios": [{"uuid": "987-654-321", "gpio": "GPIO18", "pin": 18}], "uuid": "123-456-789"}
        mock_task = Mock()
        mock_task.is_running.return_value = True
        self.module._start_sensor_task(
            mock_task,
            [
                sensor,
            ],
        )

        self.assertEqual(self.module._tasks_by_device_uuid[sensor["uuid"]], mock_task)
        mock_task.start.assert_not_called()

    def test_start_sensor_task_triggers_addon_immediate_hook(self):
        self.init_session(True)
        sensor = {
            "name": "aname",
            "type": "test",
            "subtype": "fake",
            "gpios": [{"uuid": "987-654-321", "gpio": "GPIO18", "pin": 18}],
            "uuid": "123-456-789",
        }
        mock_task = Mock()
        mock_task.is_running.return_value = False
        self.addon._on_task_started = Mock()

        self.module._start_sensor_task(mock_task, [sensor])

        mock_task.start.assert_called()
        self.addon._on_task_started.assert_called_once_with([sensor])

    def test_start_sensor_task_with_two_sensors(self):
        self.init_session(True)
        sensor1 = {"name": "aname", "gpios": [{"uuid": "987-654-321", "gpio": "GPIO18", "pin": 18}], "uuid": "123-456-789"}
        sensor2 = {"name": "aname2", "gpios": [{"uuid": "987-654-321", "gpio": "GPIO19", "pin": 19}], "uuid": "321-654-987"}
        mock_task = Mock()
        self.module._start_sensor_task(mock_task, [sensor1, sensor2])

        self.assertEqual(len(self.module._tasks_by_device_uuid), 2, "Start_sensor_task should save task for each sensor")
        self.assertTrue(
            all(key in [sensor1["uuid"], sensor2["uuid"]] for key in self.module._tasks_by_device_uuid.keys()),
            "Task should be saved with sensors uuid",
        )
        self.assertEqual(
            self.module._tasks_by_device_uuid[sensor1["uuid"]],
            self.module._tasks_by_device_uuid[sensor2["uuid"]],
            "Same task should be save for all sensors",
        )
        mock_task.start.assert_called()

    def test_start_sensor_task_with_no_task(self):
        self.init_session(True)
        sensor = {"name": "aname", "gpios": [{"uuid": "987-654-321", "gpio": "GPIO18", "pin": 18}], "uuid": "123-456-789"}
        self.module._start_sensor_task(
            None,
            [
                sensor,
            ],
        )

        self.assertEqual(len(self.module._tasks_by_device_uuid), 0, "Start_sensor_task should not save task if no task specified")

    def test_stop_sensor_task(self):
        self.init_session(True)
        sensor = {"name": "aname", "gpios": [{"uuid": "987-654-321", "gpio": "GPIO18", "pin": 18}], "uuid": "123-456-789"}
        mock_task = Mock()
        mock_task.is_running.return_value = False
        self.module._start_sensor_task(
            mock_task,
            [
                sensor,
            ],
        )

        self.module._stop_sensor_task(sensor)

        self.assertEqual(len(self.module._tasks_by_device_uuid), 0, "Task should be deleted when stopped")
        mock_task.stop.assert_called()

    def test_stop_sensor_task_with_unknow_sensor(self):
        self.init_session(True)
        sensor = {"name": "aname", "gpios": [{"uuid": "987-654-321", "gpio": "GPIO18", "pin": 18}], "uuid": "123-456-789"}
        mock_task = Mock()
        self.module._start_sensor_task(
            mock_task,
            [
                sensor,
            ],
        )

        self.module._stop_sensor_task({"name": "othersensor", "uuid": "666-666-999"})

        self.assertEqual(len(self.module._tasks_by_device_uuid), 1, "Task should not be deleted")
        mock_task.stop.assert_not_called()

    def test_configure_start_sensor_task(self):
        self.init_session(True)
        self.session.add_mock_command(self.session.make_mock_command("add_gpio", data=self.ADD_GPIO_DATA))

        data = {
            "name": "aname",
            "gpio": "GPIO18",
        }
        sensors = self.module.add_sensor("test", "fake", data)
        added_sensor = sensors[0]

        self.session.respawn_module()
        # we can't check if task is started because addon cannot be loaded during respawn :(


class TestsSensorsHumidityUpdateEvent(unittest.TestCase):

    def setUp(self):
        logging.basicConfig(level=LOG_LEVEL, format="%(asctime)s %(name)s:%(lineno)d %(levelname)s : %(message)s")
        self.session = session.TestSession(self)
        self.event = self.session.setup_event(SensorsHumidityUpdateEvent)

    def test_event_params(self):
        self.assertCountEqual(self.event.EVENT_PARAMS, ["sensor", "lastupdate", "humidity", "chartable"])
        self.assertTrue(self.event.EVENT_CHARTABLE)
        self.assertCountEqual(self.event.EVENT_CHART_PARAMS, ["humidity"])

    def test_chart_values_default_to_chartable(self):
        values = self.event.get_chart_values({"sensor": "salon", "lastupdate": 1, "humidity": 48})
        self.assertEqual(values, [{"field": "humidity", "value": 48}])

    def test_chart_values_can_opt_out(self):
        self.assertIsNone(self.event.get_chart_values({"sensor": "salon", "lastupdate": 1, "humidity": 48, "chartable": False}))


class TestsSensorsDht22UpdateEvent(unittest.TestCase):

    def setUp(self):
        logging.basicConfig(level=LOG_LEVEL, format="%(asctime)s %(name)s:%(lineno)d %(levelname)s : %(message)s")
        self.session = session.TestSession(self)
        self.event = self.session.setup_event(SensorsDht22UpdateEvent)

    def test_event_params(self):
        self.assertCountEqual(self.event.EVENT_PARAMS, ["sensor", "lastupdate", "celsius", "fahrenheit", "humidity"])
        self.assertTrue(self.event.EVENT_CHARTABLE)
        self.assertCountEqual(self.event.EVENT_CHART_PARAMS, ["celsius", "fahrenheit", "humidity"])
        self.assertTrue(self.event.EVENT_PROPAGATE)


class TestsSensorsTemperatureUpdateEvent(unittest.TestCase):

    def setUp(self):
        logging.basicConfig(level=LOG_LEVEL, format="%(asctime)s %(name)s:%(lineno)d %(levelname)s : %(message)s")
        self.session = session.TestSession(self)
        self.event = self.session.setup_event(SensorsTemperatureUpdateEvent)

    def test_event_params(self):
        self.assertCountEqual(self.event.EVENT_PARAMS, ["sensor", "lastupdate", "celsius", "fahrenheit", "chartable"])
        self.assertTrue(self.event.EVENT_CHARTABLE)
        self.assertCountEqual(self.event.EVENT_CHART_PARAMS, ["celsius", "fahrenheit"])

    def test_chart_values_default_to_chartable(self):
        values = self.event.get_chart_values({"sensor": "salon", "lastupdate": 1, "celsius": 21.5, "fahrenheit": 70.7})
        self.assertEqual(
            values,
            [{"field": "celsius", "value": 21.5}, {"field": "fahrenheit", "value": 70.7}],
        )

    def test_chart_values_can_opt_out(self):
        self.assertIsNone(
            self.event.get_chart_values(
                {
                    "sensor": "salon",
                    "lastupdate": 1,
                    "celsius": 21.5,
                    "fahrenheit": 70.7,
                    "chartable": False,
                }
            )
        )


class TestsSensorsMotionUpdateEvent(unittest.TestCase):

    def setUp(self):
        logging.basicConfig(level=LOG_LEVEL, format="%(asctime)s %(name)s:%(lineno)d %(levelname)s : %(message)s")
        self.session = session.TestSession(self)
        self.event = self.session.setup_event(SensorsMotionUpdateEvent)

    def test_event_params(self):
        self.assertCountEqual(self.event.EVENT_PARAMS, ["sensor", "lastupdate", "on"])
        self.assertTrue(self.event.EVENT_CHARTABLE)
        self.assertCountEqual(self.event.EVENT_CHART_PARAMS, ["on"])
        self.assertEqual(
            self.event.get_chart_values({"sensor": "hall", "lastupdate": 1, "on": True}),
            [{"field": "on", "value": True}],
        )
        self.assertEqual(
            self.event.get_chart_values({"sensor": "hall", "lastupdate": 1, "on": False}),
            [{"field": "on", "value": False}],
        )


class TestsSensorsMotionOnEvent(unittest.TestCase):

    def setUp(self):
        logging.basicConfig(level=LOG_LEVEL, format="%(asctime)s %(name)s:%(lineno)d %(levelname)s : %(message)s")
        self.session = session.TestSession(self)
        self.event = self.session.setup_event(SensorsMotionOnEvent)

    def test_event_params(self):
        self.assertCountEqual(self.event.EVENT_PARAMS, ["sensor", "lastupdate", "chartable"])
        self.assertTrue(self.event.EVENT_CHARTABLE)
        self.assertEqual(
            self.event.get_chart_values({"sensor": "hall", "lastupdate": 1}),
            [{"field": "on", "value": True}],
        )
        self.assertIsNone(self.event.get_chart_values({"sensor": "hall", "lastupdate": 1, "chartable": False}))


class TestsSensorsMotionOffEvent(unittest.TestCase):

    def setUp(self):
        logging.basicConfig(level=LOG_LEVEL, format="%(asctime)s %(name)s:%(lineno)d %(levelname)s : %(message)s")
        self.session = session.TestSession(self)
        self.event = self.session.setup_event(SensorsMotionOffEvent)

    def test_event_params(self):
        self.assertCountEqual(self.event.EVENT_PARAMS, ["sensor", "lastupdate", "duration", "chartable"])
        self.assertTrue(self.event.EVENT_CHARTABLE)
        self.assertEqual(
            self.event.get_chart_values({"sensor": "hall", "lastupdate": 1, "duration": 12}),
            [{"field": "on", "value": False}],
        )
        self.assertIsNone(self.event.get_chart_values({"sensor": "hall", "lastupdate": 1, "duration": 12, "chartable": False}))


class TestsSensorsContactUpdateEvent(unittest.TestCase):

    def setUp(self):
        logging.basicConfig(level=LOG_LEVEL, format="%(asctime)s %(name)s:%(lineno)d %(levelname)s : %(message)s")
        self.session = session.TestSession(self)
        self.event = self.session.setup_event(SensorsContactUpdateEvent)

    def test_event_params(self):
        self.assertCountEqual(self.event.EVENT_PARAMS, ["sensor", "lastupdate", "open"])
        self.assertTrue(self.event.EVENT_CHARTABLE)
        self.assertCountEqual(self.event.EVENT_CHART_PARAMS, ["open"])
        self.assertEqual(
            self.event.get_chart_values({"sensor": "porte", "lastupdate": 1, "open": True}),
            [{"field": "open", "value": True}],
        )


class TestsSensorsContactOpenEvent(unittest.TestCase):

    def setUp(self):
        logging.basicConfig(level=LOG_LEVEL, format="%(asctime)s %(name)s:%(lineno)d %(levelname)s : %(message)s")
        self.session = session.TestSession(self)
        self.event = self.session.setup_event(SensorsContactOpenEvent)

    def test_event_params(self):
        self.assertCountEqual(self.event.EVENT_PARAMS, ["sensor", "lastupdate", "chartable"])
        self.assertTrue(self.event.EVENT_CHARTABLE)
        self.assertIsNone(self.event.get_chart_values({"sensor": "porte", "lastupdate": 1, "chartable": False}))


class TestsSensorsContactCloseEvent(unittest.TestCase):

    def setUp(self):
        logging.basicConfig(level=LOG_LEVEL, format="%(asctime)s %(name)s:%(lineno)d %(levelname)s : %(message)s")
        self.session = session.TestSession(self)
        self.event = self.session.setup_event(SensorsContactCloseEvent)

    def test_event_params(self):
        self.assertCountEqual(self.event.EVENT_PARAMS, ["sensor", "lastupdate", "duration", "chartable"])
        self.assertTrue(self.event.EVENT_CHARTABLE)
        self.assertIsNone(self.event.get_chart_values({"sensor": "porte", "lastupdate": 1, "duration": 12, "chartable": False}))


class TestsSensorsImuUpdateEvent(unittest.TestCase):

    def setUp(self):
        logging.basicConfig(level=LOG_LEVEL, format="%(asctime)s %(name)s:%(lineno)d %(levelname)s : %(message)s")
        self.session = session.TestSession(self)
        self.event = self.session.setup_event(SensorsImuUpdateEvent)

    def test_event_params(self):
        self.assertCountEqual(self.event.EVENT_PARAMS, ["sensor", "lastupdate", "pitch", "roll", "vibration"])
        self.assertTrue(self.event.EVENT_CHARTABLE)
        self.assertCountEqual(self.event.EVENT_CHART_PARAMS, ["pitch", "roll", "vibration"])


class TestsSensorsImuShockEvent(unittest.TestCase):

    def setUp(self):
        logging.basicConfig(level=LOG_LEVEL, format="%(asctime)s %(name)s:%(lineno)d %(levelname)s : %(message)s")
        self.session = session.TestSession(self)
        self.event = self.session.setup_event(SensorsImuShockEvent)

    def test_event_params(self):
        self.assertCountEqual(self.event.EVENT_PARAMS, ["sensor", "lastupdate", "magnitude", "chartable"])
        self.assertTrue(self.event.EVENT_CHARTABLE)
        self.assertIsNone(self.event.get_chart_values({"sensor": "boite", "lastupdate": 1, "magnitude": 2.5, "chartable": False}))


class TestsSensorsNfcUpdateEvent(unittest.TestCase):

    def setUp(self):
        logging.basicConfig(level=LOG_LEVEL, format="%(asctime)s %(name)s:%(lineno)d %(levelname)s : %(message)s")
        self.session = session.TestSession(self)
        self.event = self.session.setup_event(SensorsNfcUpdateEvent)

    def test_event_params(self):
        self.assertCountEqual(self.event.EVENT_PARAMS, ["sensor", "lastupdate", "present", "uid"])
        self.assertTrue(self.event.EVENT_CHARTABLE)
        self.assertCountEqual(self.event.EVENT_CHART_PARAMS, ["present"])


class TestsSensorsNfcDetectedEvent(unittest.TestCase):

    def setUp(self):
        logging.basicConfig(level=LOG_LEVEL, format="%(asctime)s %(name)s:%(lineno)d %(levelname)s : %(message)s")
        self.session = session.TestSession(self)
        self.event = self.session.setup_event(SensorsNfcDetectedEvent)

    def test_event_params(self):
        self.assertCountEqual(self.event.EVENT_PARAMS, ["sensor", "lastupdate", "uid", "chartable"])
        self.assertTrue(self.event.EVENT_CHARTABLE)
        self.assertIsNone(self.event.get_chart_values({"sensor": "porte", "lastupdate": 1, "uid": "04A1", "chartable": False}))


class TestsSensorsNfcAwayEvent(unittest.TestCase):

    def setUp(self):
        logging.basicConfig(level=LOG_LEVEL, format="%(asctime)s %(name)s:%(lineno)d %(levelname)s : %(message)s")
        self.session = session.TestSession(self)
        self.event = self.session.setup_event(SensorsNfcAwayEvent)

    def test_event_params(self):
        self.assertCountEqual(self.event.EVENT_PARAMS, ["sensor", "lastupdate", "uid", "duration", "chartable"])
        self.assertTrue(self.event.EVENT_CHARTABLE)
        self.assertIsNone(
            self.event.get_chart_values({"sensor": "porte", "lastupdate": 1, "uid": "04A1", "duration": 3, "chartable": False})
        )


if __name__ == "__main__":
    unittest.main()
