#!/usr/bin/env python
# -*- coding: utf-8 -*-

from cleep.libs.internals.event import Event


class SensorsMotionOnEvent(Event):
    """
    Sensors.motion.on event
    """

    EVENT_NAME = "sensors.motion.on"
    EVENT_PARAMS = ["sensor", "lastupdate", "chartable"]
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
        Store the motion ON pulse unless this emission opts out.

        Charts keeps one event per device UUID. Motion history is owned by
        sensors.motion.update, so the follow-up ON event must not be historized.
        Until Event.send() can carry chartable, emitters pass chartable=False.
        """
        if params and params.get("chartable") is False:
            return None
        return [{"field": "on", "value": True}]
