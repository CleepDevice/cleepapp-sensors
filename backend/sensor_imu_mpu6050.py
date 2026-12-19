#!/usr/bin/env python
# -*- coding: utf-8 -*-

import time

from cleep.exception import CommandError, InvalidParameter

from .i2c_driver import I2cDriver
from .mpu6050_reader import MPU6050_ADDRESSES, Mpu6050Error, Mpu6050Reader
from .sensor import Sensor


class SensorImuMpu6050(Sensor):
    """
    MPU6050 inertial sensor addon.
    """

    TYPE_IMU = "imu"
    TYPES = [TYPE_IMU]
    SUBTYPE = "mpu6050"
    TASK_INTERVAL = 1.0
    SHOCK_COOLDOWN_SECONDS = 2.0

    def __init__(self, sensors):
        """
        Constructor

        Args:
            sensors (Sensors): Sensors instance
        """
        Sensor.__init__(self, sensors)

        self.sensors_imu_update = self._get_event("sensors.imu.update")
        self.sensors_imu_shock = self._get_event("sensors.imu.shock")
        self._reader = Mpu6050Reader()
        self._last_shock = {}

        self.i2c_driver = I2cDriver()
        self._register_driver(self.i2c_driver)

    def _check_i2c_ready(self):
        if not self.i2c_driver.is_installed():
            raise CommandError("I2C driver is not installed")

    def _check_address_free(self, address, sensor_uuid=None):
        for sensor in self._search_devices("type", self.TYPE_IMU) or []:
            if sensor.get("address") == address and sensor.get("uuid") != sensor_uuid:
                raise InvalidParameter(f'MPU6050 address "0x{address:02X}" is already used')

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
                },
                {
                    "name": "address",
                    "value": params.get("address"),
                    "type": int,
                    "validator": lambda val: params.get("address") in MPU6050_ADDRESSES,
                    "message": "Address must be 0x68 or 0x69",
                },
            ]
        )
        self._check_i2c_ready()
        address = params.get("address")
        self._check_address_free(address)
        try:
            self._reader.probe(address)
        except Mpu6050Error as error:
            raise CommandError(str(error)) from error

        sensor_data = {
            "name": params.get("name"),
            "gpios": [],
            "type": self.TYPE_IMU,
            "subtype": self.SUBTYPE,
            "address": address,
            "pitch": None,
            "roll": None,
            "vibration": None,
            "lastupdate": int(time.time()),
        }
        return {"gpios": [], "sensors": [sensor_data]}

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
                {
                    "name": "address",
                    "value": params.get("address"),
                    "type": int,
                    "validator": lambda val: params.get("address") in MPU6050_ADDRESSES,
                    "message": "Address must be 0x68 or 0x69",
                },
            ]
        )
        address = params.get("address")
        if address != sensor.get("address"):
            self._check_i2c_ready()
            self._check_address_free(address, sensor.get("uuid"))
            try:
                self._reader.probe(address)
            except Mpu6050Error as error:
                raise CommandError(str(error)) from error
            sensor["address"] = address

        sensor["name"] = params.get("name")
        return {"gpios": [], "sensors": [sensor]}

    def _task(self, sensor):
        """
        Read the MPU6050 and publish tilt, vibration and shock.
        """
        try:
            sample = self._reader.read(sensor["address"])
        except Mpu6050Error as error:
            self.logger.warning('No value returned by MPU6050 "%s": %s', sensor["name"], error)
            return

        now = int(time.time())
        sensor["pitch"] = sample["pitch"]
        sensor["roll"] = sample["roll"]
        sensor["vibration"] = sample["vibration"]
        sensor["lastupdate"] = now

        if not self.update_value(sensor):
            self.logger.warning('MPU6050 sensor "%s" could not be updated', sensor["name"])
            return

        self.sensors_imu_update.send(
            params={
                "sensor": sensor["name"],
                "lastupdate": now,
                "pitch": sample["pitch"],
                "roll": sample["roll"],
                "vibration": sample["vibration"],
            },
            device_id=sensor["uuid"],
        )

        if sample["shock"]:
            last = self._last_shock.get(sensor["uuid"], 0)
            if now - last >= self.SHOCK_COOLDOWN_SECONDS:
                self._last_shock[sensor["uuid"]] = now
                self.sensors_imu_shock.send(
                    params={
                        "sensor": sensor["name"],
                        "lastupdate": now,
                        "magnitude": sample["magnitude"],
                        "chartable": False,
                    },
                    device_id=sensor["uuid"],
                )

    def _get_task(self, sensor):
        """
        Prepare the MPU6050 polling task.
        """
        return self.task_factory.create_task(self.TASK_INTERVAL, self._task, [sensor])

    def _on_task_started(self, sensors):
        """
        Read the MPU6050 immediately, without waiting for the first interval.
        """
        if not sensors:
            return
        self.task_factory.create_task(None, self._task, [sensors[0]]).start()
