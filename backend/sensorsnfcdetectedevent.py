#!/usr/bin/env python
# -*- coding: utf-8 -*-

from cleep.libs.internals.event import Event


class SensorsNfcDetectedEvent(Event):
    """
    Sensors.nfc.detected event
    """

    EVENT_NAME = "sensors.nfc.detected"
    EVENT_PARAMS = ["sensor", "lastupdate", "uid", "chartable"]
    EVENT_CHARTABLE = True

    def __init__(self, params):
        """
        Constructor

        Args:
            params (dict): event parameters
        """
        Event.__init__(self, params)

    def get_chart_values(self, params):
        """
        Ignore detected samples in charts unless a later emitter asks to store them.

        Charts keeps one event per device UUID. NFC history is owned by
        sensors.nfc.update.
        """
        if params and params.get("chartable") is False:
            return None
        return [{"field": "present", "value": True}]
