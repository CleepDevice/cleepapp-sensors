#!/usr/bin/env python
# -*- coding: utf-8 -*-
import logging
import unittest
from unittest.mock import MagicMock, patch

from backend.dht22_reader import (
    HIGH,
    LOW,
    Dht22Error,
    Dht22Reader,
    RpiGpioBackend,
    decode_frame,
    decode_pulses,
    pulses_from_edges,
)


def _frame_bytes(humidity, celsius):
    raw_h = int(round(humidity * 10))
    raw_t = int(round(abs(celsius) * 10))
    if celsius < 0:
        raw_t |= 0x8000
    data = [
        (raw_h >> 8) & 0xFF,
        raw_h & 0xFF,
        (raw_t >> 8) & 0xFF,
        raw_t & 0xFF,
    ]
    data.append(sum(data) & 0xFF)
    return data


def _bits_from_bytes(data):
    bits = []
    for value in data:
        for shift in range(7, -1, -1):
            bits.append((value >> shift) & 1)
    return bits


def _waveform(humidity, celsius, truncate_last_bit=False, bad_checksum=False):
    data = _frame_bytes(humidity, celsius)
    if bad_checksum:
        data[4] ^= 0xFF
    bits = _bits_from_bytes(data)
    pulses = [
        (0.000030, HIGH),
        (0.000080, LOW),
        (0.000080, HIGH),
    ]
    for index, bit in enumerate(bits):
        pulses.append((0.000050, LOW))
        high = 0.000070 if bit else 0.000027
        if truncate_last_bit and index == 39:
            pulses.append((0.000400, HIGH))
        else:
            pulses.append((high, HIGH))
    pulses.append((0.000200, HIGH))
    return pulses


def _decode_waveform(*args, **kwargs):
    return [(level, duration) for duration, level in _waveform(*args, **kwargs)]


class FakeClock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds


class PlaybackGpio:
    SAMPLE = 0.000001

    def __init__(self, clock, waveforms):
        self.clock = clock
        self.waveforms = list(waveforms)
        self.attempt = -1
        self.t0 = None
        self.mode = "in"
        self.level = HIGH
        self.setup_input_calls = 0

    def setup_output(self, pin):
        self.mode = "out"
        self.attempt += 1
        self.t0 = None

    def setup_input(self, pin):
        self.mode = "in"
        self.setup_input_calls += 1
        if self.t0 is None:
            self.t0 = self.clock()

    def write(self, pin, high):
        self.level = HIGH if high else LOW

    def read(self, pin):
        if self.mode == "out":
            return self.level
        self.clock.now += self.SAMPLE
        waveform = self.waveforms[min(self.attempt, len(self.waveforms) - 1)]
        elapsed = 0.0
        now = self.clock() - self.t0
        level = HIGH
        for duration, pulse_level in waveform:
            elapsed += duration
            level = pulse_level
            if now < elapsed:
                return pulse_level
        return HIGH


class TestDecodeFrame(unittest.TestCase):
    def test_decode_positive_temperature(self):
        self.assertEqual(decode_frame(_frame_bytes(45.6, 22.4)), (22.4, 45.6))

    def test_decode_negative_temperature(self):
        self.assertEqual(decode_frame(_frame_bytes(80.0, -10.5)), (-10.5, 80.0))

    def test_decode_high_temperature(self):
        self.assertEqual(decode_frame(_frame_bytes(10.0, 31.2)), (31.2, 10.0))

    def test_bad_checksum(self):
        data = _frame_bytes(40.0, 20.0)
        data[4] ^= 0x01
        with self.assertRaises(Dht22Error):
            decode_frame(data)

    def test_invalid_length(self):
        with self.assertRaises(Dht22Error):
            decode_frame([1, 2, 3])

    def test_humidity_out_of_range(self):
        with self.assertRaises(Dht22Error):
            decode_frame(_frame_bytes(120.0, 20.0))

    def test_temperature_out_of_range(self):
        with self.assertRaises(Dht22Error):
            decode_frame(_frame_bytes(40.0, 90.0))


class TestPulseDecode(unittest.TestCase):
    def test_pulses_from_edges(self):
        pulses = pulses_from_edges(0.0, HIGH, [(0.125, LOW), (0.375, HIGH)], 0.5)
        self.assertEqual(pulses, [(HIGH, 0.125), (LOW, 0.25), (HIGH, 0.125)])

    def test_decode_nominal_waveform(self):
        self.assertEqual(decode_pulses(_decode_waveform(51.2, 19.8)), (19.8, 51.2))

    def test_decode_truncated_last_bit(self):
        self.assertEqual(decode_pulses(_decode_waveform(33.3, 7.1, truncate_last_bit=True)), (7.1, 33.3))

    def test_missing_acknowledge(self):
        with self.assertRaises(Dht22Error):
            decode_pulses([(HIGH, 0.001)])

    def test_invalid_acknowledge_timing(self):
        pulses = [(HIGH, 0.00003), (LOW, 0.00001), (HIGH, 0.00001)]
        with self.assertRaises(Dht22Error):
            decode_pulses(pulses)

    def test_incomplete_frame(self):
        pulses = _decode_waveform(40.0, 21.0)[:10]
        with self.assertRaises(Dht22Error):
            decode_pulses(pulses)

    def test_bad_checksum_waveform(self):
        with self.assertRaises(Dht22Error):
            decode_pulses(_decode_waveform(40.0, 21.0, bad_checksum=True))

    def test_all_zero_bits_use_absolute_threshold(self):
        # humidity 0.0 and temperature 0.0 produce a frame with many zero bits
        self.assertEqual(decode_pulses(_decode_waveform(0.0, 0.0)), (0.0, 0.0))


class TestDht22Reader(unittest.TestCase):
    def setUp(self):
        logging.basicConfig(level=logging.CRITICAL)
        self.clock = FakeClock()

    def _reader(self, waveforms, retries=1):
        gpio = PlaybackGpio(self.clock, waveforms)
        reader = Dht22Reader(
            gpio=gpio,
            clock=self.clock,
            sleeper=self.clock.sleep,
            retries=retries,
            retry_delay=0.0,
        )
        return reader, gpio

    def test_read_success(self):
        reader, gpio = self._reader([_waveform(48.0, 20.5)])
        self.assertEqual(reader.read(18), (20.5, 48.0))
        self.assertGreaterEqual(gpio.setup_input_calls, 1)

    def test_read_retries_after_bad_frame(self):
        reader, _ = self._reader(
            [_waveform(48.0, 20.5, bad_checksum=True), _waveform(48.0, 20.5)],
            retries=2,
        )
        self.assertEqual(reader.read(18), (20.5, 48.0))

    def test_read_gives_up_after_retries(self):
        reader, _ = self._reader([_waveform(48.0, 20.5, bad_checksum=True)], retries=2)
        with self.assertRaises(Dht22Error):
            reader.read(18)

    def test_invalid_pin(self):
        reader, _ = self._reader([_waveform(48.0, 20.5)])
        with self.assertRaises(Dht22Error):
            reader.read("nope")
        with self.assertRaises(Dht22Error):
            reader.read(0)


class TestRpiGpioBackend(unittest.TestCase):
    def _gpio_module(self, mode=None):
        gpio = MagicMock()
        gpio.BOARD = 10
        gpio.BCM = 11
        gpio.OUT = 0
        gpio.IN = 1
        gpio.HIGH = 1
        gpio.LOW = 0
        gpio.PUD_UP = 22
        gpio.getmode.return_value = mode
        gpio.input.return_value = 1
        return gpio

    def test_sets_board_mode_when_unset(self):
        gpio = self._gpio_module(mode=None)
        backend = RpiGpioBackend(gpio_module=gpio)
        gpio.setmode.assert_called_once_with(gpio.BOARD)
        backend.setup_output(18)
        backend.write(18, False)
        backend.setup_input(18)
        self.assertEqual(backend.read(18), HIGH)
        gpio.setup.assert_any_call(18, gpio.OUT)
        gpio.output.assert_called_with(18, gpio.LOW)
        gpio.setup.assert_any_call(18, gpio.IN, pull_up_down=gpio.PUD_UP)

    def test_rejects_bcm_mode(self):
        gpio = self._gpio_module(mode=11)
        with self.assertRaises(Dht22Error):
            RpiGpioBackend(gpio_module=gpio)

    def test_missing_rpi_gpio(self):
        with patch.dict("sys.modules", {"RPi": None, "RPi.GPIO": None}):
            with self.assertRaises(Dht22Error):
                RpiGpioBackend()

    def test_reader_creates_backend_lazily(self):
        gpio = self._gpio_module(mode=10)
        reader = Dht22Reader(retries=1, retry_delay=0)
        with patch("backend.dht22_reader.RpiGpioBackend", return_value=RpiGpioBackend(gpio_module=gpio)):
            reader._backend()
            self.assertIsInstance(reader._gpio, RpiGpioBackend)


class TestRealtimeCaptureFallback(unittest.TestCase):
    def test_scheduler_errors_are_ignored(self):
        clock = FakeClock()
        gpio = PlaybackGpio(clock, [_waveform(40.0, 18.0)])
        reader = Dht22Reader(gpio=gpio, clock=clock, sleeper=clock.sleep, retries=1, retry_delay=0)
        with patch("backend.dht22_reader.os.sched_setscheduler", side_effect=PermissionError("denied")):
            self.assertEqual(reader.read(7), (18.0, 40.0))
