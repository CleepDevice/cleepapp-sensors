#!/usr/bin/env python
# -*- coding: utf-8 -*-

from cleep.libs.configs.configtxt import ConfigTxt
from cleep.libs.drivers.driver import Driver


class SpiDriver(Driver):
    """
    Enable the Raspberry Pi SPI bus for sensors such as the PN5180.
    """

    DRIVER_NAME = "spi"

    def __init__(self):
        """
        Constructor
        """
        Driver.__init__(self, Driver.DRIVER_ELECTRONIC, SpiDriver.DRIVER_NAME)
        self.configtxt = None

    def _system_filesystem(self):
        """
        Return a filesystem allowed to update boot configuration.
        """
        return getattr(self.cleep_filesystem, "underlying", None) or self.cleep_filesystem

    def _on_registered(self):
        """
        Driver registered
        """
        self.configtxt = ConfigTxt(self._system_filesystem())

    def _install(self, params=None):
        """
        Enable SPI in boot config.
        """
        if not self.configtxt.enable_spi():
            raise RuntimeError("Unable to install spi driver")
        return True

    def _uninstall(self, params=None):
        """
        Leave SPI enabled because other applications may share the bus.
        """
        return True

    def is_installed(self):
        """
        Is driver installed?

        Returns:
            bool: True if SPI is enabled
        """
        return self.configtxt.is_spi_enabled()

    def require_reboot(self):
        """
        Require reboot after driver install.

        Returns:
            bool: True because enabling SPI needs a reboot
        """
        return True
