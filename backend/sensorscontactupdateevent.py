#!/usr/bin/env python
# -*- coding: utf-8 -*-

from cleep.libs.internals.event import Event


class SensorsContactUpdateEvent(Event):
    """
    Sensors.contact.update event
    """

    EVENT_NAME = "sensors.contact.update"
    EVENT_PARAMS = ["sensor", "lastupdate", "open"]
    EVENT_CHARTABLE = True
    EVENT_CHART_PARAMS = ["open"]

    def __init__(self, params):
        """
        Constructor

        Args:
            params (dict): event parameters
        """
        Event.__init__(self, params)
