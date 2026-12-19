#!/usr/bin/env python
# -*- coding: utf-8 -*-

import time

from cleep.exception import CommandError, InvalidParameter

from .pn5180_reader import Pn5180Error, Pn5180Reader
from .sensor import Sensor
from .spi_driver import SpiDriver


class SensorNfcPn5180(Sensor):
    """
    PN5180 NFC reader addon.
    """

    TYPE_NFC = "nfc"
    TYPES = [TYPE_NFC]
    SUBTYPE = "pn5180"
    USAGE_NFC = "nfc"
    RELEASE_RESERVED_GPIO = True
    TASK_INTERVAL = 1.0
    AWAY_MISSES = 2
    RESERVED_GPIOS = (
        ("GPIO8", "nss"),
        ("GPIO9", "miso"),
        ("GPIO10", "mosi"),
        ("GPIO11", "sck"),
        ("GPIO24", "rst"),
        ("GPIO25", "busy"),
    )

    def __init__(self, sensors):
        """
        Constructor

        Args:
            sensors (Sensors): Sensors instance
        """
        Sensor.__init__(self, sensors)

        self.sensors_nfc_update = self._get_event("sensors.nfc.update")
        self.sensors_nfc_detected = self._get_event("sensors.nfc.detected")
        self.sensors_nfc_away = self._get_event("sensors.nfc.away")
        self._reader = Pn5180Reader()
        self._misses = {}
        self._present_since = {}

        self.spi_driver = SpiDriver()
        self._register_driver(self.spi_driver)

    def _check_spi_ready(self):
        if not self.spi_driver.is_installed():
            raise CommandError("SPI driver is not installed")

    def _check_single_reader(self, sensor_uuid=None):
        for sensor in self._search_devices("type", self.TYPE_NFC) or []:
            if sensor.get("uuid") != sensor_uuid:
                raise InvalidParameter("Only one PN5180 reader can be added")

    def _check_pins_available(self):
        assigned = set(self._get_assigned_gpios() or [])
        for gpio_name, _role in self.RESERVED_GPIOS:
            if gpio_name not in self.raspi_gpios:
                raise InvalidParameter(f'Gpio "{gpio_name}" does not exist for this raspberry pi')
            if gpio_name in assigned:
                raise InvalidParameter(f'Gpio "{gpio_name}" is already used')

    def _gpio_requests(self, name):
        return [
            {
                "name": f"{name}_nfc_{role}",
                "gpio": gpio_name,
                "usage": self.USAGE_NFC,
            }
            for gpio_name, role in self.RESERVED_GPIOS
        ]

    def add(self, params):
        """
        Return sensor data to add.

        Args:
            params (dict): add params

        Returns:
            dict: sensor data to add
        """
        self._check_parameters(
            [
                {
                    "name": "name",
                    "value": params.get("name"),
                    "type": str,
                    "validator": lambda val: self._search_device("name", params.get("name")) is None,
                    "message": f'Name "{params.get("name")}" is already used',
                }
            ]
        )
        self._check_spi_ready()
        self._check_single_reader()
        self._check_pins_available()
        try:
            self._reader.probe()
        except Pn5180Error as error:
            raise CommandError(str(error)) from error

        sensor_data = {
            "name": params.get("name"),
            "gpios": [],
            "type": self.TYPE_NFC,
            "subtype": self.SUBTYPE,
            "present": False,
            "uid": "",
            "lastupdate": int(time.time()),
        }
        return {"gpios": self._gpio_requests(params.get("name")), "sensors": [sensor_data]}

    def update(self, sensor, params):
        """
        Returns sensor data to update.

        Args:
            sensor (dict): sensor data
            params (dict): update params

        Returns:
            dict: sensor data to update
        """
        self._check_parameters(
            [
                {
                    "name": "sensor",
                    "value": sensor,
                    "type": dict,
                    "validator": lambda val: self._search_device("uuid", val["uuid"]) is not None,
                    "message": "Sensor does not exist",
                },
                {
                    "name": "name",
                    "value": params.get("name"),
                    "type": str,
                    "validator": lambda val: val == sensor["name"] or self._search_device("name", params.get("name")) is None,
                    "message": f'Name "{params.get("name")}" is already used',
                },
            ]
        )
        sensor["name"] = params.get("name")
        return {"gpios": [], "sensors": [sensor]}

    def _publish_update(self, sensor, now):
        self.sensors_nfc_update.send(
            params={
                "sensor": sensor["name"],
                "lastupdate": now,
                "present": sensor["present"],
                "uid": sensor.get("uid") or "",
            },
            device_id=sensor["uuid"],
        )

    def _task(self, sensor):
        """
        Poll the PN5180 and publish badge presence.
        """
        try:
            uid = self._reader.read_uid()
        except Pn5180Error as error:
            self.logger.warning('No value returned by PN5180 "%s": %s', sensor["name"], error)
            return

        now = int(time.time())
        was_present = bool(sensor.get("present"))
        previous_uid = sensor.get("uid") or ""

        if uid:
            self._misses[sensor["uuid"]] = 0
            changed = (not was_present) or uid != previous_uid
            if not was_present:
                self._present_since[sensor["uuid"]] = now
            sensor["present"] = True
            sensor["uid"] = uid
            sensor["lastupdate"] = now
            if not self.update_value(sensor):
                self.logger.warning('PN5180 sensor "%s" could not be updated', sensor["name"])
                return
            if changed:
                self._publish_update(sensor, now)
                self.sensors_nfc_detected.send(
                    params={
                        "sensor": sensor["name"],
                        "lastupdate": now,
                        "uid": uid,
                        "chartable": False,
                    },
                    device_id=sensor["uuid"],
                )
            return

        if not was_present:
            sensor["lastupdate"] = now
            self.update_value(sensor)
            return

        misses = self._misses.get(sensor["uuid"], 0) + 1
        self._misses[sensor["uuid"]] = misses
        if misses < self.AWAY_MISSES:
            return

        started = self._present_since.pop(sensor["uuid"], now)
        sensor["present"] = False
        sensor["uid"] = ""
        sensor["lastupdate"] = now
        sensor["lastduration"] = max(0, now - started)
        if not self.update_value(sensor):
            self.logger.warning('PN5180 sensor "%s" could not be updated', sensor["name"])
            return
        self._publish_update(sensor, now)
        self.sensors_nfc_away.send(
            params={
                "sensor": sensor["name"],
                "lastupdate": now,
                "uid": previous_uid,
                "duration": sensor["lastduration"],
                "chartable": False,
            },
            device_id=sensor["uuid"],
        )

    def _get_task(self, sensor):
        """
        Prepare the PN5180 polling task.
        """
        return self.task_factory.create_task(self.TASK_INTERVAL, self._task, [sensor])

    def _on_task_started(self, sensors):
        """
        Read the PN5180 immediately, without waiting for the first interval.
        """
        if not sensors:
            return
        self.task_factory.create_task(None, self._task, [sensors[0]]).start()
