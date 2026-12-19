import unittest
from unittest.mock import Mock

from backend.sensor import Sensor


class FakeDriver():
    def __init__(self):
        self.name = 'fakedriver'

    def is_installed(self):
        return True


class SensorTests(unittest.TestCase):

    def setUp(self):
        self.sensors = Mock()
        self.sensor = Sensor(self.sensors)

    def test_register_driver(self):
        driver = FakeDriver()
        self.sensor._register_driver(driver)

        self.sensors._register_driver.assert_called_with(driver)
        self.assertEqual(len(self.sensor.drivers), 1)

    def test_has_drivers(self):
        driver = FakeDriver()
        self.sensor._register_driver(driver)

        self.assertTrue(self.sensor.has_drivers())

    def test_get_event(self):
        self.sensor._get_event('dummy.event.test')

        self.sensors._get_event.assert_called_with('dummy.event.test')

    def test_send_command(self):
        self.sensor.send_command('test', 'dummy', {'param': 123}, 5.0)

        self.sensors.send_command.Assert_called_with('test', 'dummy', {'param': 123}, 5.0)

    def test_update_value(self):
        sensor = {
            'name': 'aname',
            'gpios': [{
                'uuid': '987-654-321',
                'gpio': 'GPIO18',
                'pin': 18
            }],
            'uuid': '123-456-789'
        }

        self.sensor.update_value(sensor)

        self.sensors._update_device.assert_called_with(sensor['uuid'], sensor)

    def test_search_device(self):
        self.sensor._search_device('key', 'value')

        self.sensors._search_device.assert_called_with('key', 'value')

    def test_search_devices(self):
        self.sensor._search_devices('key', 'value')

        self.sensors._search_devices.assert_called_with('key', 'value')

    def test_search_by_gpio(self):
        self.sensor._search_by_gpio('GPIO18')

        self.sensors._search_by_gpio.assert_called_with('GPIO18')

    def test_get_device(self):
        self.sensor._get_device('123-456')

        self.sensors._get_device.assert_called_with('123-456')

    def test_get_assigned_gpios(self):
        self.sensor._get_assigned_gpios()

        self.assertTrue(self.sensors._get_assigned_gpios.called)

    def test_delete(self):
        sensor = {
            'name': 'aname',
            'gpios': [{
                'uuid': '987-654-321',
                'gpio': 'GPIO18',
                'pin': 18
            }],
            'uuid': '123-456-789'
        }
        data = self.sensor.delete(sensor)

        self.assertDictEqual(data, {
            'gpios': sensor['gpios'],
            'sensors': [sensor],
        })

    def test_get_task(self):
        sensor = {
            'name': 'aname',
            'gpios': [{
                'uuid': '987-654-321',
                'gpio': 'GPIO18',
                'pin': 18
            }],
            'uuid': '123-456-789'
        }
        mock_task = Mock()
        self.sensor._get_task = mock_task

        # first call should create the sensor task
        task = self.sensor.get_task(sensor)
        self.assertEqual(task, mock_task.return_value)
        mock_task.assert_called_with(sensor)

        # next call should return the same cached task
        self.assertEqual(self.sensor.get_task(sensor), mock_task.return_value)

    def test_get_task_creates_one_task_per_sensor(self):
        first = {
            'name': 'sensor1',
            'uuid': '111-111-111'
        }
        second = {
            'name': 'sensor2',
            'uuid': '222-222-222'
        }
        self.sensor._get_task = Mock(side_effect=[Mock(name='task1'), Mock(name='task2')])

        task1 = self.sensor.get_task(first)
        task2 = self.sensor.get_task(second)

        self.assertIsNot(task1, task2, 'Each physical sensor should own its task')
        self.assertEqual(self.sensor._get_task.call_count, 2)
        self.assertIs(self.sensor.get_task(first), task1)
        self.assertIs(self.sensor.get_task(second), task2)

    def test_reset_task(self):
        sensor = {
            'name': 'aname',
            'gpios': [{
                'uuid': '987-654-321',
                'gpio': 'GPIO18',
                'pin': 18
            }],
            'uuid': '123-456-789'
        }
        mock_task = Mock()
        self.sensor._get_task = mock_task

        first = self.sensor.get_task(sensor)
        self.sensor._reset_task(sensor)
        second = self.sensor.get_task(sensor)

        self.assertEqual(mock_task.call_count, 2, 'get_task should rebuild after _reset_task')
        self.assertEqual(first, mock_task.return_value)
        self.assertEqual(second, mock_task.return_value)

    def test_reset_task_only_drops_selected_sensor(self):
        first = {'name': 'sensor1', 'uuid': '111-111-111'}
        second = {'name': 'sensor2', 'uuid': '222-222-222'}
        task1 = Mock(name='task1')
        task2 = Mock(name='task2')
        rebuilt = Mock(name='task1b')
        self.sensor._get_task = Mock(side_effect=[task1, task2, rebuilt])

        self.assertIs(self.sensor.get_task(first), task1)
        self.assertIs(self.sensor.get_task(second), task2)
        self.sensor._reset_task(first)

        self.assertIs(self.sensor.get_task(second), task2)
        self.assertIs(self.sensor.get_task(first), rebuilt)
