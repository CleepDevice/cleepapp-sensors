from cleep.libs.tests import session
import logging
import sys
import unittest

sys.path.append("../")
from unittest.mock import Mock

from cleep.exception import InvalidParameter, MissingParameter
from cleep.libs.tests.common import get_log_level

from backend.sensors import Sensors

LOG_LEVEL = get_log_level()


class ContactMagneticSensorTests(unittest.TestCase):

    def setUp(self):
        logging.basicConfig(level=LOG_LEVEL, format="%(asctime)s %(name)s:%(lineno)d %(levelname)s : %(message)s")
        self.session = session.TestSession(self)

        self.module = self.session.setup(Sensors)
        self.module.raspi_gpios = {"GPIO18": 56}
        self.session.add_mock_command(self.session.make_mock_command("get_raspi_gpios", data={"GPIO18": 56}))
        self.session.add_mock_command(self.session.make_mock_command("get_assigned_gpios", data=[]))
        self.session.add_mock_command(self.session.make_mock_command("is_gpio_on", data=False))
        self.session.start_module(self.module)

    def tearDown(self):
        self.session.clean()

    def get_addon(self):
        addon = self.module.addons_by_name["SensorContactMagnetic"]
        addon.raspi_gpios = {"GPIO18": 56}
        return addon

    def _sensor(self, **overrides):
        sensor = {
            "lastupdate": 12345678,
            "lastduration": 123,
            "uuid": "123-456-789",
            "name": "name",
            "type": "contact",
            "subtype": "magnetic",
            "open": False,
            "inverted": False,
            "gpios": [{"gpio": "GPIO18", "pin": 18, "uuid": "123-456-789"}],
        }
        sensor.update(overrides)
        return sensor

    def test_sensor_init_ok(self):
        self.assertTrue("SensorContactMagnetic" in self.module.addons_by_name)
        addon = self.get_addon()
        self.assertEqual(addon.TYPES, ["contact"])
        self.assertEqual(addon.SUBTYPE, "magnetic")

    def test_add(self):
        addon = self.get_addon()
        res = addon.add({"name": "porte", "gpio": "GPIO18", "inverted": False})

        self.assertEqual(len(res["gpios"]), 1)
        self.assertEqual(res["gpios"][0]["name"], "porte_contact")
        self.assertEqual(res["gpios"][0]["mode"], "input")
        sensor = res["sensors"][0]
        self.assertEqual(sensor["type"], "contact")
        self.assertEqual(sensor["subtype"], "magnetic")
        self.assertFalse(sensor["open"])
        self.assertEqual(self.session.command_call_count("is_gpio_on"), 1)

    def test_add_invalid_params(self):
        addon = self.get_addon()
        with self.assertRaises(MissingParameter) as cm:
            addon.add({"name": None, "gpio": "GPIO18", "inverted": False})
        self.assertEqual(cm.exception.message, 'Parameter "name" is missing')
        with self.assertRaises(InvalidParameter) as cm:
            addon.add({"name": "porte", "gpio": "GPIO666", "inverted": False})
        self.assertEqual(cm.exception.message, 'Gpio "GPIO666" does not exist for this raspberry pi')

    def test_update(self):
        sensor = self._sensor()
        addon = self.get_addon()
        addon._search_device = lambda key, value: sensor if key == "uuid" else None

        res = addon.update(sensor, {"name": "fenetre", "inverted": True})
        updated = res["sensors"][0]
        self.assertEqual(updated["name"], "fenetre")
        self.assertTrue(updated["inverted"])
        self.assertEqual(res["gpios"][0]["name"], "fenetre_contact")

    def test_process_event_gpio_on(self):
        sensor = self._sensor(open=False)
        addon = self.get_addon()
        addon.process_event({"event": "gpios.gpio.on", "params": {}}, sensor)

        self.assertTrue(sensor["open"])
        self.session.assert_event_called_with(
            "sensors.contact.update",
            {"lastupdate": session.AnyArg(), "sensor": "name", "open": True},
        )
        self.session.assert_event_called_with(
            "sensors.contact.open",
            {"lastupdate": session.AnyArg(), "sensor": "name", "chartable": False},
        )
        self.assertEqual(self.session.event_call_count("sensors.contact.close"), 0)

    def test_process_event_gpio_off(self):
        sensor = self._sensor(open=True)
        addon = self.get_addon()
        addon.process_event({"event": "gpios.gpio.off", "params": {"duration": 42}}, sensor)

        self.assertFalse(sensor["open"])
        self.assertEqual(sensor["lastduration"], 42)
        self.session.assert_event_called_with(
            "sensors.contact.update",
            {"lastupdate": session.AnyArg(), "sensor": "name", "open": False},
        )
        self.session.assert_event_called_with(
            "sensors.contact.close",
            {"lastupdate": session.AnyArg(), "sensor": "name", "duration": 42, "chartable": False},
        )

    def test_update_sensor_moves_gpio(self):
        self.module.raspi_gpios = {"GPIO18": 12, "GPIO19": 35}
        self.get_addon().raspi_gpios = self.module.raspi_gpios
        self.session.add_mock_command(
            self.session.make_mock_command(
                "add_gpio",
                side_effect=[
                    {"uuid": "gpio-18", "pin": 12, "gpio": "GPIO18"},
                    {"uuid": "gpio-19", "pin": 35, "gpio": "GPIO19"},
                ],
            )
        )
        self.session.add_mock_command(
            self.session.make_mock_command(
                "update_gpio",
                data={"uuid": "gpio-19", "pin": 35, "gpio": "GPIO19"},
            )
        )
        self.session.add_mock_command(self.session.make_mock_command("delete_gpio", data=True))
        self.module._start_sensor_task = Mock()
        self.module._stop_sensor_task = Mock()

        added = self.module.add_sensor(
            "contact",
            "magnetic",
            {"name": "porte", "gpio": "GPIO18", "inverted": False},
        )[0]

        self.session.set_mock_command_response("get_assigned_gpios", data=["GPIO18"])
        updated = self.module.update_sensor(
            added["uuid"],
            {"name": "porte", "gpio": "GPIO19", "inverted": False},
        )[0]

        self.assertEqual(updated["uuid"], added["uuid"])
        self.assertEqual(updated["gpios"][0]["gpio"], "GPIO19")
        self.assertTrue(
            self.session.command_called_with(
                "add_gpio",
                {
                    "name": "porte_contact." + added["uuid"],
                    "gpio": "GPIO19",
                    "mode": "input",
                    "keep": False,
                    "inverted": False,
                },
                to="gpios",
            )
        )
