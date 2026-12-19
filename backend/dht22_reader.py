#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Native DHT22 / AM2302 reader for Raspberry Pi.

The sensor answers a start pulse with 40 timed bits (about 26 µs HIGH for 0,
70 µs HIGH for 1). This module bit-bangs that protocol through the same
RPi.GPIO stack as cleepapp-gpios (BOARD / physical pin numbers), measures
edges with a monotonic clock, then decodes humidity and temperature.
"""

from __future__ import annotations

import gc
import logging
import os
import time
from typing import List, Optional, Sequence, Tuple

__all__ = ["Dht22Error", "Dht22Reader", "decode_frame", "decode_pulses"]

HIGH = 1
LOW = 0

# DHT22 timings (seconds)
START_HIGH_SECONDS = 0.05
START_LOW_SECONDS = 0.018
CAPTURE_SECONDS = 0.012
IDLE_HIGH_SECONDS = 0.00012
RETRY_DELAY_SECONDS = 2.0
MAX_RETRIES = 5

ACK_MIN_SECONDS = 0.000040
ACK_MAX_SECONDS = 0.000130
BIT_HIGH_ZERO_MAX_SECONDS = 0.000045
BIT_HIGH_MIN_SECONDS = 0.000010
BIT_HIGH_MAX_SECONDS = 0.000120

TEMP_MIN_C = -40.0
TEMP_MAX_C = 80.0
HUMIDITY_MIN = 0.0
HUMIDITY_MAX = 100.0


class Dht22Error(Exception):
    """Raised when a DHT22 frame cannot be read or decoded."""


def decode_frame(data: Sequence[int]) -> Tuple[float, float]:
    """
    Decode a 5-byte DHT22 frame.

    Args:
        data: humidity high, humidity low, temperature high, temperature low, checksum

    Returns:
        tuple: (celsius, humidity percent)
    """
    if data is None or len(data) != 5:
        raise Dht22Error("DHT22 frame must contain 5 bytes")

    payload = [int(value) & 0xFF for value in data]
    checksum = (payload[0] + payload[1] + payload[2] + payload[3]) & 0xFF
    if payload[4] != checksum:
        raise Dht22Error("DHT22 checksum mismatch")

    humidity = ((payload[0] << 8) | payload[1]) / 10.0
    raw_temp = (payload[2] << 8) | payload[3]
    if raw_temp & 0x8000:
        celsius = -((raw_temp & 0x7FFF) / 10.0)
    else:
        celsius = raw_temp / 10.0

    if humidity < HUMIDITY_MIN or humidity > HUMIDITY_MAX:
        raise Dht22Error("DHT22 humidity out of range: %s" % humidity)
    if celsius < TEMP_MIN_C or celsius > TEMP_MAX_C:
        raise Dht22Error("DHT22 temperature out of range: %s" % celsius)

    return (round(celsius, 1), round(humidity, 1))


def pulses_from_edges(
    start_time: float, start_level: int, edges: Sequence[Tuple[float, int]], end_time: float
) -> List[Tuple[int, float]]:
    """
    Convert timestamped edges into (level, duration) pulses.
    """
    pulses = []
    level = HIGH if start_level else LOW
    previous = start_time
    for edge_time, edge_level in edges:
        duration = edge_time - previous
        if duration > 0:
            pulses.append((level, duration))
        level = HIGH if edge_level else LOW
        previous = edge_time
    tail = end_time - previous
    if tail > 0:
        pulses.append((level, tail))
    return pulses


def _bits_to_bytes(bits: Sequence[int]) -> List[int]:
    data = []
    for offset in range(0, 40, 8):
        value = 0
        for bit in bits[offset : offset + 8]:
            value = (value << 1) | bit
        data.append(value)
    return data


def _classify_high_pulses(highs: Sequence[float]) -> List[int]:
    if not highs:
        raise Dht22Error("DHT22 frame has no data pulses")

    shortest = min(highs)
    longest = max(highs)
    if longest - shortest >= 0.000015:
        threshold = (shortest + longest) / 2.0
    else:
        threshold = BIT_HIGH_ZERO_MAX_SECONDS

    bits = []
    for duration in highs:
        if duration < BIT_HIGH_MIN_SECONDS or duration > BIT_HIGH_MAX_SECONDS:
            raise Dht22Error("DHT22 data pulse out of range: %.1f us" % (duration * 1e6))
        bits.append(1 if duration >= threshold else 0)
    return bits


def _collect_high_pulses(pulses: Sequence[Tuple[int, float]]) -> Tuple[List[float], bool]:
    """
    Return HIGH pulse widths for the 40 data bits.

    The second value is True when the last bit never fell back LOW, which is a
    common DHT22 ending: the line stays HIGH until the pull-up wins.
    """
    index = 0
    while index < len(pulses) and pulses[index][0] == HIGH:
        index += 1

    if index + 1 >= len(pulses):
        raise Dht22Error("DHT22 sensor did not answer the start pulse")

    ack_low_level, ack_low = pulses[index]
    ack_high_level, ack_high = pulses[index + 1]
    if ack_low_level != LOW or ack_high_level != HIGH:
        raise Dht22Error("DHT22 acknowledge pattern is invalid")
    if not (ACK_MIN_SECONDS <= ack_low <= ACK_MAX_SECONDS and ACK_MIN_SECONDS <= ack_high <= ACK_MAX_SECONDS):
        raise Dht22Error("DHT22 acknowledge timing is invalid (%.1f us / %.1f us)" % (ack_low * 1e6, ack_high * 1e6))

    highs = []
    index += 2
    truncated_last_bit = False
    while index < len(pulses) and len(highs) < 40:
        level, duration = pulses[index]
        if level == LOW:
            index += 1
            if index >= len(pulses):
                truncated_last_bit = len(highs) == 39
                break
            high_level, high_duration = pulses[index]
            if high_level != HIGH:
                raise Dht22Error("DHT22 bit pulse is invalid")
            highs.append(high_duration)
            index += 1
            continue
        if level == HIGH and len(highs) == 39:
            highs.append(duration)
            truncated_last_bit = True
            break
        index += 1

    if len(highs) < 39:
        raise Dht22Error("DHT22 frame is incomplete (%s/40 bits)" % len(highs))
    if len(highs) == 40 and highs[-1] > BIT_HIGH_MAX_SECONDS:
        truncated_last_bit = True
    return highs, truncated_last_bit or len(highs) == 39


def decode_pulses(pulses: Sequence[Tuple[int, float]]) -> Tuple[float, float]:
    """
    Decode DHT22 (level, duration) pulses into celsius and humidity.
    """
    highs, truncated_last_bit = _collect_high_pulses(pulses)
    if len(highs) == 40 and not truncated_last_bit:
        return decode_frame(_bits_to_bytes(_classify_high_pulses(highs)))

    known_bits = _classify_high_pulses(highs[:39])
    last_errors = []
    for last_bit in (0, 1):
        try:
            return decode_frame(_bits_to_bytes(known_bits + [last_bit]))
        except Dht22Error as error:
            last_errors.append(str(error))

    raise Dht22Error("DHT22 last bit could not be reconstructed: %s" % "; ".join(last_errors))


class RpiGpioBackend:
    """
    RPi.GPIO backend using BOARD numbering, shared with cleepapp-gpios.
    """

    def __init__(self, gpio_module=None):
        if gpio_module is None:
            try:
                import RPi.GPIO as gpio_module  # pylint: disable=import-error
            except ImportError as error:
                raise Dht22Error("RPi.GPIO is required to read a DHT22 sensor") from error
        self._gpio = gpio_module
        mode = None
        if hasattr(self._gpio, "getmode"):
            mode = self._gpio.getmode()
        if mode is None:
            self._gpio.setmode(self._gpio.BOARD)
            self._gpio.setwarnings(False)
        elif mode != self._gpio.BOARD:
            raise Dht22Error("RPi.GPIO must use BOARD numbering")

    def setup_output(self, pin: int) -> None:
        self._gpio.setup(pin, self._gpio.OUT)

    def setup_input(self, pin: int) -> None:
        self._gpio.setup(pin, self._gpio.IN, pull_up_down=self._gpio.PUD_UP)

    def write(self, pin: int, high: bool) -> None:
        self._gpio.output(pin, self._gpio.HIGH if high else self._gpio.LOW)

    def read(self, pin: int) -> int:
        return HIGH if self._gpio.input(pin) else LOW


class _RealtimeCapture:
    """
    Reduce scheduling jitter for the few milliseconds of a DHT22 frame.
    """

    def __init__(self):
        self._gc_enabled = False
        self._scheduler = None
        self._priority = None

    def __enter__(self):
        self._gc_enabled = gc.isenabled()
        gc.disable()
        try:
            self._scheduler = os.sched_getscheduler(0)
            self._priority = os.sched_getparam(0)
            os.sched_setscheduler(0, os.SCHED_FIFO, os.sched_param(10))
        except (AttributeError, OSError, PermissionError):
            self._scheduler = None
            self._priority = None
        return self

    def __exit__(self, exc_type, exc, traceback):
        if self._scheduler is not None:
            try:
                os.sched_setscheduler(0, self._scheduler, self._priority)
            except (OSError, PermissionError):
                pass
        if self._gc_enabled:
            gc.enable()
        return False


class Dht22Reader:
    """
    Read temperature and humidity from a DHT22 connected to a BOARD pin.
    """

    def __init__(
        self,
        gpio=None,
        clock=None,
        sleeper=None,
        logger: Optional[logging.Logger] = None,
        retries: int = MAX_RETRIES,
        retry_delay: float = RETRY_DELAY_SECONDS,
    ):
        self._gpio = gpio
        self._clock = clock or time.perf_counter
        self._sleep = sleeper or time.sleep
        self.logger = logger or logging.getLogger(self.__class__.__name__)
        self.retries = max(1, int(retries))
        self.retry_delay = max(0.0, float(retry_delay))

    def _backend(self):
        if self._gpio is None:
            self._gpio = RpiGpioBackend()
        return self._gpio

    def _capture_edges(self, pin: int) -> Tuple[float, int, List[Tuple[float, int]], float]:
        gpio = self._backend()
        start_level = gpio.read(pin)
        start_time = self._clock()
        last_level = start_level
        last_edge_time = start_time
        edges = []
        deadline = start_time + CAPTURE_SECONDS

        while True:
            now = self._clock()
            if now >= deadline:
                break
            level = gpio.read(pin)
            if level != last_level:
                edges.append((now, level))
                last_level = level
                last_edge_time = now
            elif last_level == HIGH and len(edges) >= 80 and (now - last_edge_time) >= IDLE_HIGH_SECONDS:
                break

        return start_time, start_level, edges, self._clock()

    def _read_once(self, pin: int) -> Tuple[float, float]:
        gpio = self._backend()
        gpio.setup_output(pin)
        gpio.write(pin, True)
        self._sleep(START_HIGH_SECONDS)
        gpio.write(pin, False)
        self._sleep(START_LOW_SECONDS)
        gpio.setup_input(pin)

        try:
            with _RealtimeCapture():
                start_time, start_level, edges, end_time = self._capture_edges(pin)
        finally:
            gpio.setup_input(pin)

        pulses = pulses_from_edges(start_time, start_level, edges, end_time)
        self.logger.debug("DHT22 captured %s edges on pin %s", len(edges), pin)
        return decode_pulses(pulses)

    def read(self, pin: int) -> Tuple[float, float]:
        """
        Read one DHT22 sample.

        Args:
            pin: physical BOARD pin number

        Returns:
            tuple: (celsius, humidity percent)
        """
        try:
            pin = int(pin)
        except (TypeError, ValueError) as error:
            raise Dht22Error("DHT22 pin must be an integer") from error
        if pin <= 0:
            raise Dht22Error("DHT22 pin must be a positive BOARD pin number")

        last_error = None
        for attempt in range(1, self.retries + 1):
            try:
                values = self._read_once(pin)
                self.logger.debug(
                    "DHT22 read succeeded on pin %s at attempt %s: %s°C %s%%",
                    pin,
                    attempt,
                    values[0],
                    values[1],
                )
                return values
            except Dht22Error as error:
                last_error = error
                self.logger.debug("DHT22 read attempt %s/%s failed: %s", attempt, self.retries, error)
                if attempt < self.retries and self.retry_delay:
                    self._sleep(self.retry_delay)

        raise Dht22Error("Unable to read DHT22 on pin %s: %s" % (pin, last_error))
