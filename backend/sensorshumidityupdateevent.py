#!/usr/bin/env python
# -*- coding: utf-8 -*-

from cleep.libs.internals.event import Event


class SensorsHumidityUpdateEvent(Event):
    """
    Sensors.humidity.update event
    """

    EVENT_NAME = "sensors.humidity.update"
    EVENT_PARAMS = ["sensor", "lastupdate", "humidity", "chartable"]
    EVENT_CHARTABLE = True
    EVENT_CHART_PARAMS = ["humidity"]

    def __init__(self, params):
        """
        Constructor

        Args:
            params (dict): event parameters
        """
        Event.__init__(self, params)

    def get_chart_values(self, params):
        """
        Store humidity unless this emission opts out.

        DHT22 already stores humidity on sensors.dht22.update.
        Charts keeps one event per device UUID, so the follow-up humidity
        event must not be historized. Until Event.send() can carry chartable,
        emitters pass chartable=False in params.
        """
        if params and params.get("chartable") is False:
            return None
        return Event.get_chart_values(self, params)
