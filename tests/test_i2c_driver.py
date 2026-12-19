import logging
import sys
import unittest
from unittest.mock import Mock, patch

sys.path.append("../")
from cleep.libs.tests.common import get_log_level

from backend.i2c_driver import I2cDriver

LOG_LEVEL = get_log_level()


class TestsI2cDriver(unittest.TestCase):

    def setUp(self):
        logging.basicConfig(level=LOG_LEVEL, format="%(asctime)s %(name)s:%(lineno)d %(levelname)s : %(message)s")
        self.driver = I2cDriver()
        self.driver.cleep_filesystem = Mock()
        self.driver._on_registered()

    @patch("backend.i2c_driver.ConfigTxt")
    @patch("backend.i2c_driver.EtcModules")
    def test_install(self, mock_etcmodules, mock_configtxt):
        self.driver._on_registered()
        mock_configtxt.return_value.enable_i2c.return_value = True
        mock_etcmodules.return_value.enable_module.return_value = True

        self.assertTrue(self.driver._install())
        mock_configtxt.return_value.enable_i2c.assert_called()
        mock_etcmodules.return_value.enable_module.assert_called_with("i2c-dev")

    @patch("backend.i2c_driver.ConfigTxt")
    @patch("backend.i2c_driver.EtcModules")
    def test_install_failed(self, mock_etcmodules, mock_configtxt):
        self.driver._on_registered()
        mock_configtxt.return_value.enable_i2c.return_value = False
        mock_etcmodules.return_value.enable_module.return_value = True

        with self.assertRaises(RuntimeError) as cm:
            self.driver._install()
        self.assertEqual(str(cm.exception), "Unable to install i2c driver")

    @patch("backend.i2c_driver.ConfigTxt")
    @patch("backend.i2c_driver.EtcModules")
    def test_uninstall_keeps_i2c(self, mock_etcmodules, mock_configtxt):
        self.driver._on_registered()
        self.assertTrue(self.driver._uninstall())
        self.assertFalse(mock_configtxt.return_value.disable_i2c.called)
        self.assertFalse(mock_etcmodules.return_value.disable_module.called)

    @patch("backend.i2c_driver.ConfigTxt")
    @patch("backend.i2c_driver.EtcModules")
    def test_is_installed_and_reboot(self, mock_etcmodules, mock_configtxt):
        self.driver._on_registered()
        mock_configtxt.return_value.is_i2c_enabled.return_value = True
        mock_etcmodules.return_value.is_module_enabled.return_value = True

        self.assertTrue(self.driver.is_installed())
        self.assertTrue(self.driver.require_reboot())
