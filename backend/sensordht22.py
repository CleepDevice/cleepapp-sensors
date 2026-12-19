#!/usr/bin/env python
# -*- coding: utf-8 -*-

import time

from cleep.exception import InvalidParameter

from .dht22_reader import Dht22Error, Dht22Reader
from .sensor import Sensor
from .sensorsutils import SensorsUtils


class SensorDht22(Sensor):
    """
    Sensor DHT22 addon
    """

    TYPE_DHT22 = "dht22"
    TYPES = [TYPE_DHT22]
    SUBTYPE = "dht22"
    USAGE_DHT22 = "dht22"
    RELEASE_RESERVED_GPIO = True

    def __init__(self, sensors):
        """
        Constructor

        Args:
            sensors (Sensors): Sensors instance
        """
        Sensor.__init__(self, sensors)

        # events
        self.sensors_dht22_update = self._get_event("sensors.dht22.update")
        self.sensors_temperature_update = self._get_event("sensors.temperature.update")
        self.sensors_humidity_update = self._get_event("sensors.humidity.update")
        self._reader = Dht22Reader(logger=self.logger)

    def add(self, params):
        """
        Return sensor data to add.
        Can perform specific stuff

        Args:
            params (dict): sensor params::

                {
                    name (str): sensor name
                    gpio (str): gpio name
                    interval (int): interval value
                    offset (int): offset value
                    offset_unit (str): offset unit
                }

        Returns:
            dict: sensor data to add::

                {
                    gpios (list): list of gpios data to add
                    sensors (list): list sensors data to add
                }

        """
        # get assigned gpios
        assigned_gpios = self._get_assigned_gpios()

        # check parameters
        self._check_parameters(
            [
                {
                    "name": "name",
                    "value": params.get("name"),
                    "type": str,
                    "validator": lambda val: self._search_device("name", val) is None,
                    "message": f'Name "{params.get("name")}" is already used',
                },
                {
                    "name": "gpio",
                    "value": params.get("gpio"),
                    "type": str,
                    "validator": lambda val: params.get("gpio") not in assigned_gpios,
                    "message": f'Gpio "{params.get("gpio")}" is already used',
                },
                {
                    "name": "interval",
                    "value": params.get("interval"),
                    "type": int,
                    "validator": lambda val: val >= 60,
                    "message": "Interval must be greater or equal than 60",
                },
                {
                    "name": "offset",
                    "value": params.get("offset"),
                    "type": int,
                },
                {
                    "name": "offset_unit",
                    "value": params.get("offset_unit"),
                    "type": str,
                    "validator": lambda val: val in (SensorsUtils.TEMP_CELSIUS, SensorsUtils.TEMP_FAHRENHEIT),
                    "message": 'Offset_unit value must be either "celsius" or "fahrenheit"',
                },
            ]
        )
        # TODO add new validator in Cleep core
        if params.get("gpio") not in self.raspi_gpios:
            raise InvalidParameter(f'Gpio "{params.get("gpio")}" does not exist for this raspberry pi')

        gpio_data = {
            "name": params.get("name") + "_dht22",
            "gpio": params.get("gpio"),
            "usage": self.USAGE_DHT22,
        }

        sensor_data = {
            "name": params.get("name"),
            "gpios": [],
            "type": self.TYPE_DHT22,
            "subtype": self.SUBTYPE,
            "interval": params.get("interval"),
            "offset": params.get("offset"),
            "offsetunit": params.get("offset_unit"),
            "lastupdate": int(time.time()),
            "celsius": None,
            "fahrenheit": None,
            "humidity": None,
        }

        return {
            "gpios": [
                gpio_data,
            ],
            "sensors": [
                sensor_data,
            ],
        }

    def _replacement_gpio(self, sensor, params):
        """
        Return the reserved gpio request for a DHT22 pin change.
        """
        return {
            "name": params.get("name") + "_dht22",
            "gpio": params.get("gpio"),
            "usage": self.USAGE_DHT22,
        }

    def update(self, sensor, params):
        """
        Returns sensor data to update
        Can perform specific stuff

        Args:
            sensor (dict): sensor data
            params (dict): update params::

                {
                    name (str): sensor name
                    interval (int): interval value
                    offset (int): offset value
                    offset_unit (str): offset unit
                }

        Returns:
            dict: sensor data to update::

                {
                    gpios (list): list of gpios data to add
                    sensors (list): list sensors data to add
                }

        """
        # check parameters
        self._check_parameters(
            [
                {
                    "name": "sensor",
                    "value": sensor,
                    "type": dict,
                },
                {
                    "name": "name",
                    "value": params.get("name"),
                    "type": str,
                    "validator": lambda val: sensor["name"] == val or self._search_device("name", val) is None,
                    "message": f'Name "{params.get("name")}" is already used',
                },
                {
                    "name": "interval",
                    "value": params.get("interval"),
                    "type": int,
                    "validator": lambda val: val >= 60,
                    "message": "Interval must be greater or equal than 60",
                },
                {
                    "name": "offset",
                    "value": params.get("offset"),
                    "type": int,
                },
                {
                    "name": "offset_unit",
                    "value": params.get("offset_unit"),
                    "type": str,
                    "validator": lambda val: val in (SensorsUtils.TEMP_CELSIUS, SensorsUtils.TEMP_FAHRENHEIT),
                    "message": 'Offset_unit value must be either "celsius" or "fahrenheit"',
                },
            ]
        )

        gpios = []
        if sensor["name"] != params.get("name"):
            gpios.append(
                {
                    "uuid": sensor["gpios"][0]["uuid"],
                    "name": params.get("name") + "_dht22",
                    "keep": False,
                    "inverted": False,
                }
            )

        sensor["name"] = params.get("name")
        sensor["interval"] = params.get("interval")
        sensor["offset"] = params.get("offset")
        sensor["offsetunit"] = params.get("offset_unit")

        return {
            "gpios": gpios,
            "sensors": [
                sensor,
            ],
        }

    def _read_dht22(self, sensor):
        """
        Read temperature from dht22 sensor

        Params:
            sensor (dict): sensor data

        Returns:
            tuple: (temp celsius, temp fahrenheit, humidity)
        """
        temp_c = None
        temp_f = None
        hum_p = None

        try:
            pin = sensor["gpios"][0]["pin"]
            celsius, humidity = self._reader.read(pin)
            temp_c, temp_f = SensorsUtils.convert_temperatures_from_celsius(celsius, sensor["offset"], sensor["offsetunit"])
            hum_p = humidity
            self.logger.info("Read values from DHT22: %s°C, %s°F, %s%%", temp_c, temp_f, hum_p)

        except Dht22Error as error:
            self.logger.error("Error reading DHT22 sensor: %s", error)
        except Exception:
            self.logger.exception("Error reading DHT22 sensor")

        return (temp_c, temp_f, hum_p)

    def _task(self, sensor):
        """
        DHT22 task

        Args:
            sensor (dict): sensor data
        """
        temp_c, temp_f, hum_p = self._read_dht22(sensor)
        if temp_c is None or temp_f is None or hum_p is None:
            self.logger.warning('No value returned by DHT22 sensor "%s"', sensor["name"])
            return

        now = int(time.time())
        sensor["celsius"] = temp_c
        sensor["fahrenheit"] = temp_f
        sensor["humidity"] = hum_p
        sensor["lastupdate"] = now

        if self.update_value(sensor):
            params = {
                "sensor": sensor["name"],
                "celsius": temp_c,
                "fahrenheit": temp_f,
                "humidity": hum_p,
                "lastupdate": now,
            }
            self.sensors_dht22_update.send(params=params, device_id=sensor["uuid"])
            self.sensors_temperature_update.send(
                params={
                    "sensor": sensor["name"],
                    "celsius": temp_c,
                    "fahrenheit": temp_f,
                    "lastupdate": now,
                    "chartable": False,
                },
                device_id=sensor["uuid"],
            )
            self.sensors_humidity_update.send(
                params={
                    "sensor": sensor["name"],
                    "humidity": hum_p,
                    "lastupdate": now,
                    "chartable": False,
                },
                device_id=sensor["uuid"],
            )

    def _get_task(self, sensor):
        """
        Prepare task for DHT22 sensor

        Args:
            sensor (dict): DHT22 sensor

        Returns:
            Task: sensor task
        """
        return self.task_factory.create_task(float(sensor["interval"]), self._task, [sensor])

    def _on_task_started(self, sensors):
        """
        Read the DHT22 immediately, without waiting for the first interval.

        The periodic task waits for its interval before the first run. A one-shot
        task keeps add/boot responsive while still publishing the first values.
        """
        if not sensors:
            return
        self.task_factory.create_task(None, self._task, [sensors[0]]).start()

    def _on_start(self):
        """
        Convert legacy DHT22 input GPIOs into reservations so gpios stops watching the pin.
        """
        sensors = self._search_devices("type", self.TYPE_DHT22) or []
        for sensor in sensors:
            self._ensure_reserved_gpio(sensor)

    def _ensure_reserved_gpio(self, sensor):
        """
        Make sure the DHT22 pin is reserved and the sensor stores that gpio device.
        """
        gpios = sensor.get("gpios") or []
        if not gpios:
            self.logger.error('DHT22 sensor "%s" has no gpio', sensor.get("name"))
            return

        gpio = gpios[0]
        reserved = self.send_command("is_reserved_gpio", "gpios", {"gpio": gpio["gpio"]})
        if reserved.error:
            self.logger.error('Unable to check DHT22 gpio "%s": %s', gpio["gpio"], reserved.message)
            return

        if reserved.data:
            reserved_gpio = self._find_reserved_dht22_gpio(gpio["gpio"])
            if reserved_gpio and reserved_gpio["uuid"] != gpio.get("uuid"):
                self._store_sensor_gpio(sensor, reserved_gpio)
            return

        deleted = self.send_command("delete_gpio", "gpios", {"device_uuid": gpio["uuid"]})
        if deleted.error:
            self.logger.error('Unable to release legacy DHT22 gpio "%s": %s', gpio["gpio"], deleted.message)
            return

        reserved_gpio = self.send_command(
            "reserve_gpio",
            "gpios",
            {
                "name": sensor["name"] + "_dht22",
                "gpio": gpio["gpio"],
                "usage": self.USAGE_DHT22,
            },
        )
        if reserved_gpio.error:
            self.logger.error('Unable to reserve DHT22 gpio "%s": %s', gpio["gpio"], reserved_gpio.message)
            return

        self._store_sensor_gpio(sensor, reserved_gpio.data)

    def _find_reserved_dht22_gpio(self, gpio_name):
        """
        Return the reserved DHT22 gpio device for the given pin name.
        """
        resp = self.send_command("get_reserved_gpios", "gpios", {"usage": self.USAGE_DHT22})
        if resp.error or not resp.data:
            return None
        for gpio in resp.data:
            if gpio.get("gpio") == gpio_name:
                return gpio
        return None

    def _store_sensor_gpio(self, sensor, gpio_device):
        """
        Persist the reserved gpio identity on the DHT22 sensor.
        """
        sensor["gpios"] = [
            {
                "uuid": gpio_device["uuid"],
                "pin": gpio_device["pin"],
                "gpio": gpio_device["gpio"],
            }
        ]
        if not self.sensors_fn["update_device"](sensor["uuid"], sensor):
            self.logger.error('Unable to store reserved gpio for DHT22 sensor "%s"', sensor.get("name"))
