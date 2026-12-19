#!/usr/bin/env python
# -*- coding: utf-8 -*-

from cleep.libs.configs.configtxt import ConfigTxt
from cleep.libs.configs.etcmodules import EtcModules
from cleep.libs.drivers.driver import Driver


class I2cDriver(Driver):
    """
    Enable the Raspberry Pi I2C bus for sensors such as the MPU6050.
    """

    DRIVER_NAME = "i2c"
    MODULE_I2C_DEV = "i2c-dev"

    def __init__(self):
        """
        Constructor
        """
        Driver.__init__(self, Driver.DRIVER_ELECTRONIC, I2cDriver.DRIVER_NAME)
        self.configtxt = None
        self.etcmodules = None

    def _system_filesystem(self):
        """
        Return a filesystem allowed to update boot and module configuration.
        """
        return getattr(self.cleep_filesystem, "underlying", None) or self.cleep_filesystem

    def _on_registered(self):
        """
        Driver registered
        """
        filesystem = self._system_filesystem()
        self.configtxt = ConfigTxt(filesystem)
        self.etcmodules = EtcModules(filesystem)

    def _install(self, params=None):
        """
        Enable I2C in boot config and load the i2c-dev module.
        """
        if not self.configtxt.enable_i2c() or not self.etcmodules.enable_module(self.MODULE_I2C_DEV):
            raise RuntimeError("Unable to install i2c driver")
        return True

    def _uninstall(self, params=None):
        """
        Leave I2C enabled because other applications may share the bus.
        """
        return True

    def is_installed(self):
        """
        Is driver installed?

        Returns:
            bool: True if I2C is enabled
        """
        return self.configtxt.is_i2c_enabled() and self.etcmodules.is_module_enabled(self.MODULE_I2C_DEV)

    def require_reboot(self):
        """
        Require reboot after driver install.

        Returns:
            bool: True because enabling I2C needs a reboot
        """
        return True
