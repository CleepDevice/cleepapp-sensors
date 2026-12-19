#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
MPU6050 reader over the Raspberry Pi I2C bus.
"""

import math

from gevent import sleep as gevent_sleep

__all__ = ["Mpu6050Error", "Mpu6050Reader", "tilt_from_accel", "vibration_from_magnitudes"]

MPU6050_ADDRESSES = (0x68, 0x69)
PWR_MGMT_1 = 0x6B
ACCEL_XOUT_H = 0x3B
WHO_AM_I = 0x75
ACCEL_SCALE = 16384.0
I2C_BUS = 1
VIBRATION_SAMPLES = 16
VIBRATION_DELAY_SECONDS = 0.02
SHOCK_DELTA_G = 1.2


class Mpu6050Error(Exception):
    """
    MPU6050 read or detection failure.
    """


def _signed(high, low):
    value = (high << 8) | low
    if value >= 0x8000:
        value -= 0x10000
    return value


def tilt_from_accel(ax, ay, az):
    """
    Return pitch and roll in degrees from accelerometer values in g.

    Args:
        ax (float): acceleration on X
        ay (float): acceleration on Y
        az (float): acceleration on Z

    Returns:
        tuple: (pitch, roll)
    """
    roll = math.degrees(math.atan2(ay, az))
    pitch = math.degrees(math.atan2(-ax, math.sqrt(ay * ay + az * az)))
    return (round(pitch, 1), round(roll, 1))


def vibration_from_magnitudes(magnitudes):
    """
    Return a vibration level from acceleration magnitudes.

    The level is the standard deviation of the magnitudes, scaled so a quiet
    sensor stays near 0.

    Args:
        magnitudes (list): acceleration magnitudes in g

    Returns:
        float: vibration level
    """
    if not magnitudes:
        return 0.0
    mean = sum(magnitudes) / len(magnitudes)
    variance = sum((value - mean) ** 2 for value in magnitudes) / len(magnitudes)
    return round(math.sqrt(variance) * 100.0, 1)


def is_shock(magnitude, threshold=SHOCK_DELTA_G):
    """
    Return True when acceleration magnitude suddenly leaves gravity.

    Args:
        magnitude (float): acceleration magnitude in g
        threshold (float): allowed deviation from 1 g

    Returns:
        bool: True if the sample looks like a shock
    """
    return abs(magnitude - 1.0) >= threshold


class Mpu6050Reader:
    """
    Read tilt, vibration and shock samples from an MPU6050.
    """

    def __init__(self, bus=None, sleeper=None):
        """
        Constructor

        Args:
            bus (object): optional I2C bus used by tests
            sleeper (callable): optional sleep function used by tests
        """
        self._bus = bus
        self._sleep = sleeper or gevent_sleep
        self._awake = set()

    def _get_bus(self):
        if self._bus is None:
            try:
                from smbus import SMBus
            except ImportError as error:
                raise Mpu6050Error("I2C support is not installed") from error
            self._bus = SMBus(I2C_BUS)
        return self._bus

    def _wake(self, address):
        if address in self._awake:
            return
        bus = self._get_bus()
        try:
            who = bus.read_byte_data(address, WHO_AM_I)
            if who not in (0x68, 0x69, 0x70, 0x71, 0x98):
                raise Mpu6050Error(f"No MPU6050 found at address 0x{address:02X}")
            bus.write_byte_data(address, PWR_MGMT_1, 0x00)
        except Mpu6050Error:
            raise
        except Exception as error:
            raise Mpu6050Error(f"Unable to reach MPU6050 at address 0x{address:02X}") from error
        self._awake.add(address)

    def read_accel(self, address):
        """
        Read one accelerometer sample.

        Args:
            address (int): I2C address

        Returns:
            tuple: (ax, ay, az) in g
        """
        self._wake(address)
        try:
            data = self._get_bus().read_i2c_block_data(address, ACCEL_XOUT_H, 6)
        except Exception as error:
            raise Mpu6050Error(f"Unable to read MPU6050 at address 0x{address:02X}") from error
        ax = _signed(data[0], data[1]) / ACCEL_SCALE
        ay = _signed(data[2], data[3]) / ACCEL_SCALE
        az = _signed(data[4], data[5]) / ACCEL_SCALE
        return (ax, ay, az)

    def probe(self, address):
        """
        Check that an MPU6050 answers at the given address.

        Args:
            address (int): I2C address
        """
        self.read_accel(address)

    def read(self, address):
        """
        Read tilt, vibration and the strongest shock sample.

        Args:
            address (int): I2C address

        Returns:
            dict: pitch, roll, vibration, shock, magnitude
        """
        magnitudes = []
        last = None
        shocked = False
        peak = 1.0
        for index in range(VIBRATION_SAMPLES):
            ax, ay, az = self.read_accel(address)
            magnitude = math.sqrt(ax * ax + ay * ay + az * az)
            magnitudes.append(magnitude)
            last = (ax, ay, az)
            if is_shock(magnitude):
                shocked = True
                peak = magnitude
            if index < VIBRATION_SAMPLES - 1:
                self._sleep(VIBRATION_DELAY_SECONDS)

        pitch, roll = tilt_from_accel(*last)
        return {
            "pitch": pitch,
            "roll": roll,
            "vibration": vibration_from_magnitudes(magnitudes),
            "shock": shocked,
            "magnitude": round(peak if shocked else magnitudes[-1], 2),
        }
