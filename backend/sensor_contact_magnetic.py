#!/usr/bin/env python
# -*- coding: utf-8 -*-

import time

from cleep.exception import InvalidParameter

from .sensor import Sensor


class SensorContactMagnetic(Sensor):
    """
    Magnetic door or window contact addon.
    """

    TYPE_CONTACT = "contact"
    TYPES = [TYPE_CONTACT]
    SUBTYPE = "magnetic"

    def __init__(self, sensors):
        """
        Constructor

        Args:
            sensors (Sensors): Sensors instance
        """
        Sensor.__init__(self, sensors)

        self.sensors_contact_update = self._get_event("sensors.contact.update")
        self.sensors_contact_open = self._get_event("sensors.contact.open")
        self.sensors_contact_close = self._get_event("sensors.contact.close")

    def add(self, params):
        """
        Return sensor data to add.

        Args:
            params (dict): add params::

                {
                    name (str): sensor name
                    gpio (str): used gpio
                    inverted (bool): True if gpio is inverted
                }

        Returns:
            dict: sensor data to add
        """
        assigned_gpios = self._get_assigned_gpios()

        self._check_parameters(
            [
                {
                    "name": "name",
                    "value": params.get("name"),
                    "type": str,
                    "validator": lambda val: self._search_device("name", params.get("name")) is None,
                    "message": f'Name "{params.get("name")}" is already used',
                },
                {
                    "name": "gpio",
                    "value": params.get("gpio"),
                    "type": str,
                    "validator": lambda val: params.get("gpio") not in assigned_gpios,
                    "message": f'Gpio "{params.get("gpio")}" is already used',
                },
                {"name": "inverted", "value": params.get("inverted"), "type": bool},
            ]
        )
        if params.get("gpio") not in self.raspi_gpios:
            raise InvalidParameter(f'Gpio "{params.get("gpio")}" does not exist for this raspberry pi')

        gpio_data = {
            "name": params.get("name") + "_contact",
            "gpio": params.get("gpio"),
            "mode": "input",
            "keep": False,
            "inverted": params.get("inverted"),
        }

        sensor_data = {
            "name": params.get("name"),
            "gpios": [],
            "type": self.TYPE_CONTACT,
            "subtype": self.SUBTYPE,
            "open": False,
            "inverted": params.get("inverted"),
            "lastupdate": 0,
            "lastduration": 0,
        }

        resp = self.send_command("is_gpio_on", "gpios", {"gpio": params.get("gpio")})
        if not resp.error:
            sensor_data["open"] = resp.data
        sensor_data["lastupdate"] = int(time.time())

        return {
            "gpios": [gpio_data],
            "sensors": [sensor_data],
        }

    def _replacement_gpio(self, sensor, params):
        """
        Return the input gpio request for a contact pin change.
        """
        return {
            "name": params.get("name") + "_contact",
            "gpio": params.get("gpio"),
            "mode": "input",
            "keep": False,
            "inverted": params.get("inverted"),
        }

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
                {"name": "inverted", "value": params.get("inverted"), "type": bool},
            ]
        )

        gpio_data = {
            "uuid": sensor["gpios"][0]["uuid"],
            "name": params.get("name") + "_contact",
            "keep": False,
            "inverted": params.get("inverted"),
        }

        sensor["name"] = params.get("name")
        sensor["inverted"] = params.get("inverted")

        return {
            "gpios": [gpio_data],
            "sensors": [sensor],
        }

    def process_event(self, event, sensor):
        """
        Process received gpio event.

        Args:
            event (MessageRequest): event
            sensor (dict): sensor data
        """
        now = int(time.time())

        if event["event"] == "gpios.gpio.on" and not sensor["open"]:
            self.logger.debug('Contact sensor "%s" opened', sensor["name"])
            sensor["lastupdate"] = now
            sensor["open"] = True
            self.update_value(sensor)

            self.sensors_contact_update.send(
                params={"sensor": sensor["name"], "lastupdate": now, "open": True},
                device_id=sensor["uuid"],
            )
            self.sensors_contact_open.send(
                params={"sensor": sensor["name"], "lastupdate": now, "chartable": False},
                device_id=sensor["uuid"],
            )

        elif event["event"] == "gpios.gpio.off" and sensor["open"]:
            self.logger.debug('Contact sensor "%s" closed', sensor["name"])
            sensor["lastupdate"] = now
            sensor["open"] = False
            sensor["lastduration"] = event["params"]["duration"]
            self.update_value(sensor)

            self.sensors_contact_update.send(
                params={"sensor": sensor["name"], "lastupdate": now, "open": False},
                device_id=sensor["uuid"],
            )
            self.sensors_contact_close.send(
                params={
                    "sensor": sensor["name"],
                    "duration": sensor["lastduration"],
                    "lastupdate": now,
                    "chartable": False,
                },
                device_id=sensor["uuid"],
            )

    def _get_task(self, sensor):
        """
        Return sensor task
        """
        return None
