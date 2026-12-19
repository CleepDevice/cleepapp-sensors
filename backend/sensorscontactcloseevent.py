#!/usr/bin/env python
# -*- coding: utf-8 -*-

from cleep.libs.internals.event import Event


class SensorsContactCloseEvent(Event):
    """
    Sensors.contact.close event
    """

    EVENT_NAME = "sensors.contact.close"
    EVENT_PARAMS = ["sensor", "lastupdate", "duration", "chartable"]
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
        Store the contact CLOSE pulse unless this emission opts out.

        Charts keeps one event per device UUID. Contact history is owned by
        sensors.contact.update, so the follow-up CLOSE event must not be historized.
        Until Event.send() can carry chartable, emitters pass chartable=False.
        """
        if params and params.get("chartable") is False:
            return None
        return [{"field": "open", "value": False}]
