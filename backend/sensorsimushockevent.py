#!/usr/bin/env python
# -*- coding: utf-8 -*-

from cleep.libs.internals.event import Event


class SensorsImuShockEvent(Event):
    """
    Sensors.imu.shock event
    """

    EVENT_NAME = "sensors.imu.shock"
    EVENT_PARAMS = ["sensor", "lastupdate", "magnitude", "chartable"]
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
        Ignore shock samples in charts unless a later emitter asks to store them.

        Charts keeps one event per device UUID. IMU history is owned by
        sensors.imu.update.
        """
        if params and params.get("chartable") is False:
            return None
        return [{"field": "vibration", "value": params.get("magnitude")}]
