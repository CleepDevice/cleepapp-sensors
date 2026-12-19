import logging
import sys
import unittest
from unittest.mock import Mock, patch

sys.path.append("../")
from cleep.libs.tests.common import get_log_level

from backend.spi_driver import SpiDriver

LOG_LEVEL = get_log_level()


class TestsSpiDriver(unittest.TestCase):

    def setUp(self):
        logging.basicConfig(level=LOG_LEVEL, format="%(asctime)s %(name)s:%(lineno)d %(levelname)s : %(message)s")
        self.driver = SpiDriver()
        self.driver.cleep_filesystem = Mock()
        self.driver._on_registered()

    @patch("backend.spi_driver.ConfigTxt")
    def test_install(self, mock_configtxt):
        self.driver._on_registered()
        mock_configtxt.return_value.enable_spi.return_value = True

        self.assertTrue(self.driver._install())
        mock_configtxt.return_value.enable_spi.assert_called()

    @patch("backend.spi_driver.ConfigTxt")
    def test_install_failed(self, mock_configtxt):
        self.driver._on_registered()
        mock_configtxt.return_value.enable_spi.return_value = False

        with self.assertRaises(RuntimeError) as cm:
            self.driver._install()
        self.assertEqual(str(cm.exception), "Unable to install spi driver")

    @patch("backend.spi_driver.ConfigTxt")
    def test_uninstall_keeps_spi(self, mock_configtxt):
        self.driver._on_registered()
        self.assertTrue(self.driver._uninstall())
        self.assertFalse(mock_configtxt.return_value.disable_spi.called)

    @patch("backend.spi_driver.ConfigTxt")
    def test_is_installed_and_reboot(self, mock_configtxt):
        self.driver._on_registered()
        mock_configtxt.return_value.is_spi_enabled.return_value = True

        self.assertTrue(self.driver.is_installed())
        self.assertTrue(self.driver.require_reboot())
