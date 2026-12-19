#!/usr/bin/env python
# -*- coding: utf-8 -*-

from cleep.libs.internals.event import Event


class SensorsDht22UpdateEvent(Event):
    """
    Sensors.dht22.update event
    """

    EVENT_NAME = "sensors.dht22.update"
    EVENT_PARAMS = ["sensor", "lastupdate", "celsius", "fahrenheit", "humidity"]
    EVENT_CHARTABLE = True
    EVENT_CHART_PARAMS = ["celsius", "fahrenheit", "humidity"]
    EVENT_PROPAGATE = True

    def __init__(self, params):
        """
        Constructor

        Args:
            params (dict): event parameters
        """
        Event.__init__(self, params)
