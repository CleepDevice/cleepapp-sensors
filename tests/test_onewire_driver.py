from cleep.libs.tests import lib
import unittest
import logging
import sys
sys.path.append('../')
from backend.onewiredriver import OnewireDriver
from cleep.libs.tests.common import get_log_level
from unittest.mock import Mock, patch

LOG_LEVEL = get_log_level()


class TestsOnewireDriver(unittest.TestCase):

    def setUp(self):
        logging.basicConfig(level=LOG_LEVEL, format=u'%(asctime)s %(name)s:%(lineno)d %(levelname)s : %(message)s')
        self.lib = lib.TestLib()

    def init_session(self):
        self.fs = Mock()
        self.driver = OnewireDriver()
        self.driver.cleep_filesystem = Mock()
        self.driver._on_registered()

    @patch('backend.onewiredriver.ConfigTxt')
    @patch('backend.onewiredriver.EtcModules')
    def test_install(self, mock_etcmodules, mock_configtxt):
        self.init_session()

        self.assertTrue(self.driver._install())

        mock_configtxt.return_value.enable_onewire.assert_called()
        mock_etcmodules.return_value.enable_module.assert_called_with('w1-gpio')

    @patch('backend.onewiredriver.ConfigTxt')
    @patch('backend.onewiredriver.EtcModules')
    def test_install_failed(self, mock_etcmodules, mock_configtxt):
        self.init_session()

        mock_etcmodules.return_value.enable_module.return_value = False
        with self.assertRaises(Exception) as cm:
            self.driver._install()
        self.assertEqual(str(cm.exception), 'Unable to install onewire driver')

        mock_configtxt.return_value.enable_onewire.return_value = False
        with self.assertRaises(Exception) as cm:
            self.driver._install()
        self.assertEqual(str(cm.exception), 'Unable to install onewire driver')
        
    @patch('backend.onewiredriver.ConfigTxt')
    @patch('backend.onewiredriver.EtcModules')
    def test_uninstall(self, mock_etcmodules, mock_configtxt):
        self.init_session()

        try:
            self.driver._uninstall()
        except:
            self.fail('Uninstall should not fail')

        self.assertFalse(mock_configtxt.return_value.enable_i2c.called)
        self.assertFalse(mock_etcmodules.return_value.enable_module.called)
        mock_configtxt.return_value.disable_onewire.assert_called()
        mock_etcmodules.return_value.disable_module.assert_called_with('w1-gpio')

    @patch('backend.onewiredriver.ConfigTxt')
    @patch('backend.onewiredriver.EtcModules')
    def test_uninstall_failed(self, mock_etcmodules, mock_configtxt):
        self.init_session()

        mock_etcmodules.return_value.disable_module.return_value = False
        with self.assertRaises(Exception) as cm:
            self.driver._uninstall()
        self.assertEqual(str(cm.exception), 'Unable to uninstall onewire driver')

        mock_configtxt.return_value.disable_onewire.return_value = False
        with self.assertRaises(Exception) as cm:
            self.driver._uninstall()
        self.assertEqual(str(cm.exception), 'Unable to uninstall onewire driver')

    @patch('backend.onewiredriver.ConfigTxt')
    @patch('backend.onewiredriver.EtcModules')
    def test_is_installed_installed(self, mock_etcmodules, mock_configtxt):
        self.init_session()
        mock_configtxt.return_value.is_onewire_enabled.return_value = True
        mock_etcmodules.return_value.is_module_enabled.return_value = True

        self.assertTrue(self.driver.is_installed())

    @patch('backend.onewiredriver.ConfigTxt')
    @patch('backend.onewiredriver.EtcModules')
    def test_is_installed_not_installed(self, mock_etcmodules, mock_configtxt):
        self.init_session()

        mock_configtxt.return_value.is_onewire_enabled.return_value = False
        mock_etcmodules.return_value.is_module_enabled.return_value = True
        self.assertFalse(self.driver.is_installed())

        mock_configtxt.return_value.is_onewire_enabled.return_value = True
        mock_etcmodules.return_value.is_module_enabled.return_value = False
        self.assertFalse(self.driver.is_installed())

        mock_configtxt.return_value.is_onewire_enabled.return_value = False
        mock_etcmodules.return_value.is_module_enabled.return_value = False
        self.assertFalse(self.driver.is_installed())

    def test_require_reboot(self):
        self.init_session()

        self.assertTrue(self.driver.require_reboot())
