import logging
import sys
import unittest

from cleep.libs.tests import session

sys.path.append("../")
from unittest.mock import Mock

from cleep.exception import CommandError, InvalidParameter
from cleep.libs.tests.common import get_log_level

from backend.pn5180_reader import Pn5180Error
from backend.sensors import Sensors

LOG_LEVEL = get_log_level()

NFC_GPIOS = {
    "GPIO8": 24,
    "GPIO9": 21,
    "GPIO10": 19,
    "GPIO11": 23,
    "GPIO24": 18,
    "GPIO25": 22,
}


class NfcPn5180SensorTests(unittest.TestCase):

    def setUp(self):
        logging.basicConfig(level=LOG_LEVEL, format="%(asctime)s %(name)s:%(lineno)d %(levelname)s : %(message)s")
        self.session = session.TestSession(self)
        self.module = self.session.setup(Sensors)
        self.session.add_mock_command(self.session.make_mock_command("get_raspi_gpios", data=NFC_GPIOS))
        self.session.add_mock_command(self.session.make_mock_command("get_assigned_gpios", data=[]))
        self.session.start_module(self.module)

    def tearDown(self):
        self.session.clean()

    def get_addon(self):
        addon = self.module.addons_by_name["SensorNfcPn5180"]
        addon.raspi_gpios = NFC_GPIOS
        addon.spi_driver.is_installed = Mock(return_value=True)
        addon._reader.probe = Mock()
        addon._search_device = Mock(return_value=None)
        addon._search_devices = Mock(return_value=[])
        addon._get_assigned_gpios = Mock(return_value=[])
        return addon

    def test_sensor_init_ok(self):
        self.assertIn("SensorNfcPn5180", self.module.addons_by_name)
        addon = self.get_addon()
        self.assertEqual(addon.TYPES, ["nfc"])
        self.assertEqual(addon.SUBTYPE, "pn5180")

    def test_add(self):
        addon = self.get_addon()
        result = addon.add({"name": "porte"})
        sensor = result["sensors"][0]
        self.assertEqual(sensor["type"], "nfc")
        self.assertFalse(sensor["present"])
        self.assertEqual(len(result["gpios"]), 6)
        self.assertEqual(result["gpios"][0]["usage"], "nfc")
        addon._reader.probe.assert_called_once_with()

    def test_add_requires_spi(self):
        addon = self.get_addon()
        addon.spi_driver.is_installed = Mock(return_value=False)
        with self.assertRaises(CommandError) as cm:
            addon.add({"name": "porte"})
        self.assertEqual(cm.exception.message, "SPI driver is not installed")

    def test_add_rejects_missing_reader(self):
        addon = self.get_addon()
        addon._reader.probe = Mock(side_effect=Pn5180Error("No PN5180 found"))
        with self.assertRaises(CommandError) as cm:
            addon.add({"name": "porte"})
        self.assertEqual(cm.exception.message, "No PN5180 found")

    def test_add_rejects_second_reader(self):
        addon = self.get_addon()
        addon._search_devices = Mock(return_value=[{"uuid": "other"}])
        with self.assertRaises(InvalidParameter) as cm:
            addon.add({"name": "porte"})
        self.assertEqual(cm.exception.message, "Only one PN5180 reader can be added")

    def test_task_publishes_detected_then_away(self):
        addon = self.get_addon()
        sensor = {
            "uuid": "nfc-1",
            "name": "porte",
            "present": False,
            "uid": "",
        }
        addon._reader.read_uid = Mock(return_value="04A1B2C3")
        addon.update_value = Mock(return_value=True)

        addon._task(sensor)

        self.assertTrue(sensor["present"])
        self.assertEqual(sensor["uid"], "04A1B2C3")
        self.session.assert_event_called_with(
            "sensors.nfc.update",
            {"sensor": "porte", "lastupdate": session.AnyArg(), "present": True, "uid": "04A1B2C3"},
        )
        self.session.assert_event_called_with(
            "sensors.nfc.detected",
            {"sensor": "porte", "lastupdate": session.AnyArg(), "uid": "04A1B2C3", "chartable": False},
        )

        addon._reader.read_uid = Mock(return_value=None)
        addon._task(sensor)
        self.assertTrue(sensor["present"])
        addon._task(sensor)
        self.assertFalse(sensor["present"])
        self.session.assert_event_called_with(
            "sensors.nfc.away",
            {
                "sensor": "porte",
                "lastupdate": session.AnyArg(),
                "uid": "04A1B2C3",
                "duration": session.AnyArg(),
                "chartable": False,
            },
        )

    def test_task_skips_publish_on_read_error(self):
        addon = self.get_addon()
        sensor = {"uuid": "nfc-1", "name": "porte", "present": True, "uid": "04A1B2C3"}
        addon._reader.read_uid = Mock(side_effect=Pn5180Error("read failed"))
        addon.update_value = Mock()

        addon._task(sensor)

        self.assertTrue(sensor["present"])
        self.assertEqual(self.session.event_call_count("sensors.nfc.update"), 0)
        self.assertEqual(self.session.event_call_count("sensors.nfc.away"), 0)

    def test_add_sensor_reserves_reader_pins(self):
        addon = self.get_addon()
        addon._reader.read_uid = Mock(return_value=None)
        self.module._start_sensor_task = Mock()
        self.session.add_mock_command(
            self.session.make_mock_command(
                "reserve_gpio",
                data={"uuid": "gpio-uuid", "pin": 24, "gpio": "GPIO8"},
            )
        )

        added = self.module.add_sensor("nfc", "pn5180", {"name": "porte"})[0]

        self.assertEqual(added["type"], "nfc")
        self.assertEqual(added["subtype"], "pn5180")
        self.assertEqual(self.session.command_call_count("reserve_gpio"), 6)
        self.assertEqual(self.session.command_call_count("add_gpio"), 0)

    def test_update_keeps_reader(self):
        addon = self.get_addon()
        sensor = addon.add({"name": "porte"})["sensors"][0]
        sensor["uuid"] = "nfc-1"
        addon._search_device = Mock(side_effect=lambda key, value: sensor if key == "uuid" else None)

        updated = addon.update(sensor, {"name": "entree"})["sensors"][0]

        self.assertEqual(updated["name"], "entree")
        self.assertEqual(updated["subtype"], "pn5180")

    def test_delete_sensor_releases_reserved_gpios(self):
        sensor = {
            "uuid": "nfc-1",
            "name": "porte",
            "type": "nfc",
            "subtype": "pn5180",
            "present": False,
            "uid": "",
            "lastupdate": 1,
            "gpios": [
                {"uuid": "gpio-8", "pin": 24, "gpio": "GPIO8"},
                {"uuid": "gpio-9", "pin": 21, "gpio": "GPIO9"},
                {"uuid": "gpio-10", "pin": 19, "gpio": "GPIO10"},
                {"uuid": "gpio-11", "pin": 23, "gpio": "GPIO11"},
                {"uuid": "gpio-24", "pin": 18, "gpio": "GPIO24"},
                {"uuid": "gpio-25", "pin": 22, "gpio": "GPIO25"},
            ],
        }
        self.module._add_device(sensor)
        self.session.add_mock_command(self.session.make_mock_command("is_reserved_gpio", data=True))
        self.session.add_mock_command(self.session.make_mock_command("delete_gpio", data=True))
        self.module._stop_sensor_task = Mock()

        self.assertTrue(self.module.delete_sensor(sensor["uuid"]))
        self.assertEqual(self.session.command_call_count("delete_gpio"), 6)

    def test_public_gpio_error_hides_nfc_pin_name(self):
        message = self.module._public_gpio_error('Name "porte_nfc_nss" is already used', "porte")
        self.assertEqual(message, 'Name "porte" is already used')
