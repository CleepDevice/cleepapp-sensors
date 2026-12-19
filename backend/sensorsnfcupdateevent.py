#!/usr/bin/env python
# -*- coding: utf-8 -*-

from cleep.libs.internals.event import Event


class SensorsNfcUpdateEvent(Event):
    """
    Sensors.nfc.update event
    """

    EVENT_NAME = "sensors.nfc.update"
    EVENT_PARAMS = ["sensor", "lastupdate", "present", "uid"]
    EVENT_CHARTABLE = True
    EVENT_CHART_PARAMS = ["present"]

    def __init__(self, params):
        """
        Constructor

        Args:
            params (dict): event parameters
        """
        Event.__init__(self, params)
