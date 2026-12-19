#!/usr/bin/env python
# -*- coding: utf-8 -*-

from cleep.libs.internals.event import Event


class SensorsImuUpdateEvent(Event):
    """
    Sensors.imu.update event
    """

    EVENT_NAME = "sensors.imu.update"
    EVENT_PARAMS = ["sensor", "lastupdate", "pitch", "roll", "vibration"]
    EVENT_CHARTABLE = True
    EVENT_CHART_PARAMS = ["pitch", "roll", "vibration"]

    def __init__(self, params):
        """
        Constructor

        Args:
            params (dict): event parameters
        """
        Event.__init__(self, params)
