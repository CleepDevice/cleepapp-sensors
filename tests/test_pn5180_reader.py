import unittest
from unittest.mock import Mock

from backend.pn5180_reader import Pn5180Error, Pn5180Reader, format_uid


class FakeGpio:
    BOARD = 1
    OUT = 0
    IN = 1
    HIGH = 1
    LOW = 0

    def __init__(self):
        self.outputs = {}
        self.busy = 0

    def getmode(self):
        return self.BOARD

    def setup(self, pin, mode):
        return None

    def output(self, pin, value):
        self.outputs[pin] = value

    def input(self, pin):
        return self.busy


class Pn5180ReaderTests(unittest.TestCase):

    def test_format_uid(self):
        self.assertEqual(format_uid(b"\x04\xa1\xb2\xc3"), "04A1B2C3")

    def test_probe_accepts_product_version(self):
        spi = Mock()
        spi.xfer2.side_effect = lambda payload: [0x00] * len(payload) if payload[0] != 0xFF else [0x01, 0x02]
        reader = Pn5180Reader(spi=spi, gpio=FakeGpio(), sleeper=lambda _delay: None)

        reader.probe()

        self.assertTrue(reader._ready)

    def test_probe_rejects_empty_chip(self):
        spi = Mock()
        spi.xfer2.side_effect = lambda payload: [0x00] * len(payload) if payload[0] != 0xFF else [0xFF, 0xFF]
        reader = Pn5180Reader(spi=spi, gpio=FakeGpio(), sleeper=lambda _delay: None)

        with self.assertRaises(Pn5180Error) as cm:
            reader.probe()
        self.assertEqual(str(cm.exception), "No PN5180 found")

    def test_read_uid_returns_none_when_no_badge(self):
        reader = Pn5180Reader(spi=Mock(), gpio=FakeGpio(), sleeper=lambda _delay: None)
        reader._ready = True
        reader._read_iso14443a = Mock(return_value=None)
        reader._read_iso15693 = Mock(return_value=None)
        reader._rf_off = Mock()

        self.assertIsNone(reader.read_uid())
        reader._rf_off.assert_called_once()

    def test_read_uid_iso14443a(self):
        reader = Pn5180Reader(spi=Mock(), gpio=FakeGpio(), sleeper=lambda _delay: None)
        reader._ready = True
        reader._activate_iso14443a = Mock()
        reader._prepare_transceive = Mock()
        reader._write = Mock()
        reader._or_register = Mock()
        reader._and_register = Mock()
        reader._write_register = Mock()
        reader._received_length = Mock(side_effect=[2, 5, 1])
        reader._read_data = Mock(side_effect=[b"\x04\x00", b"\x04\xa1\xb2\xc3\x56"])
        reader._rf_off = Mock()

        self.assertEqual(reader.read_uid(), "04A1B2C3")
        reader._rf_off.assert_called_once()

    def test_read_uid_iso15693_when_iso14443a_is_absent(self):
        reader = Pn5180Reader(spi=Mock(), gpio=FakeGpio(), sleeper=lambda _delay: None)
        reader._ready = True
        reader._read_iso14443a = Mock(return_value=None)
        reader._activate_iso15693 = Mock()
        reader._prepare_transceive = Mock()
        reader._or_register = Mock()
        reader._write = Mock()
        reader._received_length = Mock(return_value=10)
        reader._read_data = Mock(return_value=bytes([0x00, 0x00, 0x08, 0x07, 0x06, 0x05, 0x04, 0x03, 0x02, 0x01]))
        reader._rf_off = Mock()

        self.assertEqual(reader.read_uid(), "0102030405060708")
        reader._or_register.assert_any_call(0x19, 0x00000001)
        reader._or_register.assert_any_call(0x12, 0x00000001)
