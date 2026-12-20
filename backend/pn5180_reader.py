#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
PN5180 NFC reader over the Raspberry Pi SPI bus.
"""

import time

from gevent import sleep as gevent_sleep

__all__ = ["Pn5180Error", "Pn5180Reader", "format_uid"]

# Host commands
WRITE_REGISTER = 0x00
WRITE_REGISTER_OR_MASK = 0x01
WRITE_REGISTER_AND_MASK = 0x02
READ_REGISTER = 0x04
READ_EEPROM = 0x07
SEND_DATA = 0x09
READ_DATA = 0x0A
LOAD_RF_CONFIG = 0x11
RF_ON = 0x16
RF_OFF = 0x17

# Registers
SYSTEM_CONFIG = 0x00
IRQ_CLEAR = 0x03
CRC_RX_CONFIG = 0x12
RX_STATUS = 0x13
CRC_TX_CONFIG = 0x19

PRODUCT_VERSION = 0x10

# BOARD pins matching the wiring diagram
PIN_NSS = 24  # CE0 / GPIO8
PIN_RST = 18  # GPIO24
PIN_BUSY = 22  # GPIO25

SPI_BUS = 0
SPI_DEVICE = 0
SPI_SPEED_HZ = 1000000
BUSY_TIMEOUT_SECONDS = 0.2


class Pn5180Error(Exception):
    """
    PN5180 read or detection failure.
    """


def format_uid(uid):
    """
    Return a badge identifier as uppercase hex pairs.

    Args:
        uid (bytes): raw identifier

    Returns:
        str: identifier such as 04A1B2C3
    """
    return "".join(f"{byte:02X}" for byte in uid)


class Pn5180Reader:
    """
    Detect one NFC badge and return its identifier.
    """

    def __init__(self, spi=None, gpio=None, sleeper=None):
        """
        Constructor

        Args:
            spi (object): optional SPI device used by tests
            gpio (object): optional GPIO backend used by tests
            sleeper (callable): optional sleep function used by tests
        """
        self._spi = spi
        self._gpio = gpio
        self._sleep = sleeper or gevent_sleep
        self._ready = False

    def _get_spi(self):
        if self._spi is None:
            try:
                import spidev
            except ImportError as error:
                raise Pn5180Error("SPI support is not installed") from error
            spi = spidev.SpiDev()
            spi.open(SPI_BUS, SPI_DEVICE)  # noqa: unmanaged-fs
            spi.max_speed_hz = SPI_SPEED_HZ
            spi.mode = 0
            if not hasattr(spi, "no_cs"):
                raise Pn5180Error("SPI chip select cannot be controlled")
            spi.no_cs = True
            self._spi = spi
        return self._spi

    def _get_gpio(self):
        if self._gpio is None:
            try:
                import RPi.GPIO as gpio_module  # pylint: disable=import-error
            except ImportError as error:
                raise Pn5180Error("GPIO support is not installed") from error
            self._gpio = gpio_module
            mode = self._gpio.getmode() if hasattr(self._gpio, "getmode") else None
            if mode is None:
                self._gpio.setmode(self._gpio.BOARD)
                self._gpio.setwarnings(False)
            elif mode != self._gpio.BOARD:
                raise Pn5180Error("RPi.GPIO must use BOARD numbering")
        return self._gpio

    def _setup_pins(self):
        gpio = self._get_gpio()
        gpio.setup(PIN_NSS, gpio.OUT)
        gpio.setup(PIN_RST, gpio.OUT)
        gpio.setup(PIN_BUSY, gpio.IN)
        gpio.output(PIN_NSS, gpio.HIGH)
        gpio.output(PIN_RST, gpio.HIGH)

    def _busy(self):
        gpio = self._get_gpio()
        return bool(gpio.input(PIN_BUSY))

    def _wait_busy(self, level, timeout=BUSY_TIMEOUT_SECONDS, required=True):
        deadline = time.monotonic() + timeout
        while self._busy() != level:
            if time.monotonic() >= deadline:
                if required:
                    raise Pn5180Error("PN5180 busy timeout")
                return
            self._sleep(0.001)

    def _transfer(self, payload):
        self._wait_busy(False)
        gpio = self._get_gpio()
        gpio.output(PIN_NSS, gpio.LOW)
        try:
            received = self._get_spi().xfer2(list(payload))
            # BUSY high is optional in normal mode.
            self._wait_busy(True, timeout=0.02, required=False)
        finally:
            gpio.output(PIN_NSS, gpio.HIGH)
        self._wait_busy(False)
        return received

    def _write(self, payload):
        self._transfer(payload)

    def _read(self, command, length):
        self._write(command)
        return bytes(self._transfer([0xFF] * length))

    def _write_register(self, address, value):
        self._write([WRITE_REGISTER, address, value & 0xFF, (value >> 8) & 0xFF, (value >> 16) & 0xFF, (value >> 24) & 0xFF])

    def _and_register(self, address, mask):
        self._write([WRITE_REGISTER_AND_MASK, address, mask & 0xFF, (mask >> 8) & 0xFF, (mask >> 16) & 0xFF, (mask >> 24) & 0xFF])

    def _or_register(self, address, mask):
        self._write([WRITE_REGISTER_OR_MASK, address, mask & 0xFF, (mask >> 8) & 0xFF, (mask >> 16) & 0xFF, (mask >> 24) & 0xFF])

    def _read_register(self, address):
        data = self._read([READ_REGISTER, address], 4)
        return int.from_bytes(data, "little")

    def reset(self):
        """
        Hardware reset of the PN5180.
        """
        self._setup_pins()
        gpio = self._get_gpio()
        gpio.output(PIN_RST, gpio.LOW)
        self._sleep(0.01)
        gpio.output(PIN_RST, gpio.HIGH)
        self._sleep(0.01)
        self._ready = False

    def probe(self):
        """
        Check that a PN5180 answers on SPI.
        """
        self.reset()
        try:
            version = self._read([READ_EEPROM, PRODUCT_VERSION, 2], 2)
        except Exception as error:
            raise Pn5180Error("Unable to reach PN5180") from error
        if version in (b"\x00\x00", b"\xff\xff"):
            raise Pn5180Error("No PN5180 found")
        self._ready = True

    def _prepare_transceive(self):
        self._and_register(CRC_TX_CONFIG, 0xFFFFFFFE)
        self._and_register(CRC_RX_CONFIG, 0xFFFFFFFE)
        self._and_register(SYSTEM_CONFIG, 0xFFFFFFF8)
        self._or_register(SYSTEM_CONFIG, 0x00000003)
        self._write_register(IRQ_CLEAR, 0x000FFFFF)

    def _received_length(self):
        status = self._read_register(RX_STATUS)
        return status & 0x1FF

    def _read_data(self, length):
        if length <= 0:
            return b""
        return self._read([READ_DATA, 0x00], length)

    def _activate_iso14443a(self):
        self._write([LOAD_RF_CONFIG, 0x00, 0x80])
        self._write([RF_ON, 0x00])
        self._sleep(0.005)

    def _activate_iso15693(self):
        self._write([LOAD_RF_CONFIG, 0x0D, 0x8D])
        self._write([RF_ON, 0x00])
        self._sleep(0.005)

    def _rf_off(self):
        try:
            self._write([RF_OFF, 0x00])
        except Pn5180Error:
            pass

    def _read_iso14443a(self):
        self._activate_iso14443a()
        self._prepare_transceive()
        self._write([SEND_DATA, 0x07, 0x26])
        self._sleep(0.01)
        atqa_length = self._received_length()
        if atqa_length <= 0:
            return None
        self._read_data(atqa_length)

        uid = bytearray()
        for cascade in (0x93, 0x95, 0x97):
            self._prepare_transceive()
            self._write([SEND_DATA, 0x00, cascade, 0x20])
            self._sleep(0.01)
            length = self._received_length()
            if length < 5:
                return None
            data = self._read_data(5)
            self._or_register(CRC_TX_CONFIG, 0x00000001)
            self._or_register(CRC_RX_CONFIG, 0x00000001)
            self._and_register(SYSTEM_CONFIG, 0xFFFFFFF8)
            self._or_register(SYSTEM_CONFIG, 0x00000003)
            self._write_register(IRQ_CLEAR, 0x000FFFFF)
            self._write([SEND_DATA, 0x00, cascade, 0x70] + list(data))
            self._sleep(0.01)
            if self._received_length() <= 0:
                return None
            if data[0] == 0x88:
                uid.extend(data[1:4])
                continue
            uid.extend(data[0:4])
            return bytes(uid)
        return bytes(uid) if uid else None

    def _read_iso15693(self):
        self._activate_iso15693()
        self._prepare_transceive()
        self._or_register(CRC_TX_CONFIG, 0x00000001)
        self._or_register(CRC_RX_CONFIG, 0x00000001)
        self._write([SEND_DATA, 0x00, 0x06, 0x01, 0x00])
        self._sleep(0.02)
        length = self._received_length()
        if length < 10:
            return None
        data = self._read_data(length)
        uid = bytes(reversed(data[2:10]))
        return uid

    def read_uid(self):
        """
        Return the identifier of a badge in the field, or None.

        Returns:
            str or None: badge identifier
        """
        if not self._ready:
            self.probe()
        try:
            uid = self._read_iso14443a()
            if not uid:
                uid = self._read_iso15693()
        finally:
            self._rf_off()
        if not uid:
            return None
        return format_uid(uid)
