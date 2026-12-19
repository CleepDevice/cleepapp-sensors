#!/usr/bin/env python
# -*- coding: utf-8 -*-

from cleep.libs.internals.event import Event


class SensorsMotionUpdateEvent(Event):
    """
    Sensors.motion.update event
    """

    EVENT_NAME = "sensors.motion.update"
    EVENT_PARAMS = ["sensor", "lastupdate", "on"]
    EVENT_CHARTABLE = True
    EVENT_CHART_PARAMS = ["on"]

    def __init__(self, params):
        """
        Constructor

        Args:
            params (dict): event parameters
        """
        Event.__init__(self, params)
