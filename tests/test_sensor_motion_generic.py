from cleep.libs.tests import session
import unittest
import logging
import sys
sys.path.append('../')
from backend.sensors import Sensors
from cleep.exception import InvalidParameter, MissingParameter
from cleep.libs.tests.common import get_log_level
from unittest.mock import Mock

LOG_LEVEL = get_log_level()


class MotionGenericSensorTests(unittest.TestCase):

    def setUp(self):
        logging.basicConfig(level=LOG_LEVEL, format=u'%(asctime)s %(name)s:%(lineno)d %(levelname)s : %(message)s')
        self.session = session.TestSession(self)

        self.module = self.session.setup(Sensors)
        self.module.raspi_gpios = {'GPIO18': 56}
        self.session.add_mock_command(self.session.make_mock_command('get_raspi_gpios', data={'GPIO18': 56}))
        self.session.add_mock_command(self.session.make_mock_command('get_assigned_gpios', data=[]))
        self.session.add_mock_command(self.session.make_mock_command('is_gpio_on', data=False))
        self.session.start_module(self.module)

    def tearDown(self):
        self.session.clean()

    def get_addon(self):
        try:
            addon = self.module.addons_by_name['SensorMotionGeneric']
            addon.raspi_gpios = {'GPIO18': 56}
            return addon
        except:
            return None

    def test_sensor_init_ok(self):
        # test addons init
        self.assertTrue('SensorMotionGeneric' in self.module.addons_by_name)

    def test_add(self):
        self.session.add_mock_command(self.session.make_mock_command('get_reserved_gpio', data={
            'gpio': 'GPIO18',
            'pin': 18,
            'uuid': '123-456-789'
        }))
        addon = self.get_addon()

        res = addon.add({"name": 'name', "gpio": 'GPIO18', "inverted": False})

        self.assertTrue('gpios' in res, 'Gpios should be part of result')
        self.assertEqual(len(res['gpios']), 1, 'Gpios should contains value')
        self.assertTrue('sensors' in res, 'Sensors should be part of result')
        self.assertEqual(len(res['sensors']), 1, 'Sensors should contains one value')
        self.assertEqual(self.session.command_call_count('is_gpio_on'), 1, 'Command is_gpio_on should be called')

        sensor = res['sensors'][0]
        logging.debug('Sensor: %s' % sensor)
        self.assertTrue('name' in sensor, '"name" field must exist in generic motion sensor')
        self.assertEqual(sensor['name'], 'name', 'Name should be the same than param')
        self.assertTrue('lastupdate' in sensor, '"lastupdate" field must exist in generic motion sensor')
        self.assertTrue('lastduration' in sensor, '"lastduration" field must exist in generic motion sensor')
        self.assertTrue('type' in sensor, '"type" field must exist in generic motion sensor')
        self.assertEqual(sensor['type'], 'motion', 'Type should be temperature')
        self.assertTrue('subtype' in sensor, '"subtype" field must exist in generic motion sensor')
        self.assertEqual(sensor['subtype'], 'generic', 'Subtype should be generic motion')
        self.assertTrue('on' in sensor, '"on" field should exist in generic motion sensor')
        self.assertTrue(isinstance(sensor['on'], bool), '"on" field should be bool')
        self.assertTrue('inverted' in sensor, '"inverted" field should exist in generic motion sensor')
        self.assertTrue(isinstance(sensor['inverted'], bool), '"inverted" field should be bool')

    def test_add_is_gpio_on_failed(self):
        get_reserved_gpio_mock = self.session.make_mock_command('get_reserved_gpio', data=[{
            'gpio': 'GPIO18',
            'pin': 18,
            'uuid': '123-456-789'
        }])
        self.session.add_mock_command(get_reserved_gpio_mock)
        self.session.set_mock_command_fail('is_gpio_on')
        addon = self.get_addon()

        addon.add({"name": 'name', "gpio": 'GPIO18', "inverted": False})

        self.assertEqual(self.session.command_call_count('is_gpio_on'), 1, 'Command is_gpio_on should be called')

    def test_add_invalid_params(self):
        addon = self.get_addon()
        default_search_device = addon._search_device
        default_get_assigned_gpios = addon._get_assigned_gpios

        with self.assertRaises(MissingParameter) as cm:
            addon.add({"name": None, "gpio": 'GPIO18', "inverted": False})
        self.assertEqual(cm.exception.message, 'Parameter "name" is missing')
        with self.assertRaises(InvalidParameter) as cm:
            addon.add({"name": '', "gpio": 'GPIO18', "inverted": False})
        self.assertEqual(cm.exception.message, 'Parameter "name" is invalid (specified="")')
        addon._search_device = lambda k,v: {'name': 'name'}
        with self.assertRaises(InvalidParameter) as cm:
            addon.add({"name": 'name', "gpio": 'GPIO18', "inverted": False})
        self.assertEqual(cm.exception.message, 'Name "name" is already used')
        addon._search_device = default_search_device
        addon._get_assigned_gpios = lambda: ['GPIO18']
        with self.assertRaises(InvalidParameter) as cm:
            addon.add({"name": 'name', "gpio": 'GPIO18', "inverted": False})
        self.assertEqual(cm.exception.message, 'Gpio "GPIO18" is already used')
        addon._get_assigned_gpios = default_get_assigned_gpios

        with self.assertRaises(MissingParameter) as cm:
            addon.add({"name": 'name', "gpio": None, "inverted": False})
        self.assertEqual(cm.exception.message, 'Parameter "gpio" is missing')
        with self.assertRaises(InvalidParameter) as cm:
            addon.add({"name": 'name', "gpio": '', "inverted": False})
        self.assertEqual(cm.exception.message, 'Parameter "gpio" is invalid (specified="")')
        with self.assertRaises(InvalidParameter) as cm:
            addon.add({"name": 'name', "gpio": 'GPIO666', "inverted": False})
        self.assertEqual(cm.exception.message, 'Gpio "GPIO666" does not exist for this raspberry pi')

        with self.assertRaises(MissingParameter) as cm:
            addon.add({"name": 'name', "gpio": 'GPIO18', "inverted": None})
        self.assertEqual(cm.exception.message, 'Parameter "inverted" is missing')

    def test_update(self):
        sensor = {
            'lastupdate': 12345678,
            'lastduration': 123,
            'uuid': '123-456-789',
            'name': 'name',
            'type': 'motion',
            'subtype': 'generic',
            'on': False,
            'inverted': False,
            'gpios': [{'gpio':'GPIO18', 'pin':18, 'uuid':'123-456-789'}]
        }
        addon = self.get_addon()
        def search_device_found_by_uuid(key, value):
            if key=='uuid':
                return {'name': 'name'}
            return None
        addon._search_device = search_device_found_by_uuid

        res = addon.update(sensor, {"name": "newname", "inverted": True})

        self.assertTrue('gpios' in res, 'Gpios should be part of result')
        self.assertEqual(len(res['gpios']), 1, 'Gpios should contains value')
        self.assertTrue('sensors' in res, 'Sensors should be part of result')
        self.assertEqual(len(res['sensors']), 1, 'Sensors should contains one value')

        updated_sensor = res['sensors'][0]
        self.assertTrue('name' in sensor, '"name" field must exist in generic motion sensor')
        self.assertEqual(updated_sensor['name'], 'newname', 'Name should be the same than param')
        self.assertTrue('lastupdate' in sensor, '"lastupdate" field must exist in generic motion sensor')
        self.assertTrue('lastduration' in sensor, '"lastduration" field must exist in generic motion sensor')
        self.assertTrue('type' in sensor, '"type" field must exist in generic motion sensor')
        self.assertEqual(sensor['type'], 'motion', 'Type should be temperature')
        self.assertTrue('subtype' in sensor, '"subtype" field must exist in generic motion sensor')
        self.assertEqual(sensor['subtype'], 'generic', 'Subtype should be generic motion')
        self.assertTrue('on' in sensor, '"on" field should exist in generic motion sensor')
        self.assertTrue(isinstance(sensor['on'], bool), '"on" field should be bool')
        self.assertTrue('inverted' in sensor, '"inverted" field should exist in generic motion sensor')
        self.assertTrue(isinstance(sensor['inverted'], bool), '"inverted" field should be bool')
        self.assertEqual(sensor['inverted'], True, '"inverted" field should be True')

    def test_update_invalid_params(self):
        sensor = {
            'lastupdate': 12345678,
            'lastduration': 123,
            'uuid': '123-456-789',
            'name': 'name',
            'type': 'motion',
            'subtype': 'generic',
            'on': False,
            'inverted': False,
            'gpios': [{'gpio':'GPIO18', 'pin':18, 'uuid':'123-456-789'}]
        }
        addon = self.get_addon()
        default_search_device = addon._search_device

        def search_device_not_found_by_uuid(key, value):
            if key=='uuid':
                return None
            return {'name': 'name'}

        with self.assertRaises(MissingParameter) as cm:
            addon.update(None, {"name": "name", "inverted": False})
        self.assertEqual(cm.exception.message, 'Parameter "sensor" is missing')

        addon._search_device = Mock(return_value=sensor)
        with self.assertRaises(MissingParameter) as cm:
            addon.update(sensor, {"name": None, "inverted": False})
        self.assertEqual(cm.exception.message, 'Parameter "name" is missing')
        with self.assertRaises(InvalidParameter) as cm:
            addon.update(sensor, {"name": "", "inverted": False})
        self.assertEqual(cm.exception.message, 'Parameter "name" is invalid (specified="")')
        addon._search_device = Mock(return_value={'name': 'name'})
        with self.assertRaises(InvalidParameter) as cm:
            addon.update(sensor, {"name": "newname", "inverted": False})
        self.assertEqual(cm.exception.message, 'Name "newname" is already used')
        addon._search_device = default_search_device

        addon._search_device = search_device_not_found_by_uuid
        with self.assertRaises(InvalidParameter) as cm:
            addon.update(sensor, {"name": "name", "inverted": False})
        self.assertEqual(cm.exception.message, 'Sensor does not exist')
        addon._search_device = default_search_device

        addon._search_device = Mock(return_value=sensor)
        with self.assertRaises(MissingParameter) as cm:
            addon.update(sensor, {"name": "name", "inverted": None})
        self.assertEqual(cm.exception.message, 'Parameter "inverted" is missing')

    def test_get_task(self):
        addon = self.get_addon()

        task = addon.get_task(None)
        self.assertTrue(task is None, 'No task should be returned')

    def test_process_event_gpio_on(self):
        event = {
            'startup': False,
            'event': 'gpios.gpio.on',
            'params': {
                'uuid': '123-456-789'
            }
        }
        sensor = {
            'lastupdate': 12345678,
            'lastduration': 123,
            'uuid': '123-456-789',
            'name': 'name',
            'type': 'motion',
            'subtype': 'generic',
            'on': False,
            'inverted': False,
            'gpios': [{'gpio':'GPIO18', 'pin':18, 'uuid':'123-456-789'}]
        }
        addon = self.get_addon()
                
        addon.process_event(event, sensor)
        self.session.assert_event_called('sensors.motion.update')
        self.session.assert_event_called('sensors.motion.on')
        self.assertEqual(self.session.event_call_count('sensors.motion.off'), 0, 'Sensors.motion.off should not be called')
        self.session.assert_event_called_with('sensors.motion.update', {
            'lastupdate': session.AnyArg(),
            'sensor': 'name',
            'on': True,
        })
        self.session.assert_event_called_with('sensors.motion.on', {
            'lastupdate': session.AnyArg(),
            'sensor': 'name',
            'chartable': False,
        })

    def test_process_event_gpio_on_not_triggered(self):
        event = {
            'startup': False,
            'event': 'gpios.gpio.on',
            'params': {
                'uuid': '123-456-789',
                'duration': 666,
            }
        }
        sensor = {
            'lastupdate': 12345678,
            'lastduration': 123,
            'uuid': '123-456-789',
            'name': 'name',
            'type': 'motion',
            'subtype': 'generic',
            'on': True,
            'inverted': False,
            'gpios': [{'gpio':'GPIO18', 'pin':18, 'uuid':'123-456-789'}]
        }
        addon = self.get_addon()
                
        addon.process_event(event, sensor)
        self.assertEqual(self.session.event_call_count('sensors.motion.update'), 0, 'Sensors.motion.update should not be called')
        self.assertEqual(self.session.event_call_count('sensors.motion.on'), 0, 'Sensors.motion.on event not should be called')
        self.assertEqual(self.session.event_call_count('sensors.motion.off'), 0, 'Sensors.motion.off should not be called')

    def test_process_event_gpio_off(self):
        event = {
            'startup': False,
            'event': 'gpios.gpio.off',
            'params': {
                'uuid': '123-456-789',
                'duration': 666,
            }
        }
        sensor = {
            'lastupdate': 12345678,
            'lastduration': 123,
            'uuid': '123-456-789',
            'name': 'name',
            'type': 'motion',
            'subtype': 'generic',
            'on': True,
            'inverted': False,
            'gpios': [{'gpio':'GPIO18', 'pin':18, 'uuid':'123-456-789'}]
        }
        addon = self.get_addon()
                
        addon.process_event(event, sensor)
        self.assertEqual(self.session.event_call_count('sensors.motion.on'), 0, 'Sensors.motion.on event not should be called')
        self.assertEqual(self.session.event_call_count('sensors.motion.update'), 1, 'Sensors.motion.update should be called')
        self.assertEqual(self.session.event_call_count('sensors.motion.off'), 1, 'Sensors.motion.off should be called')
        self.session.assert_event_called_with('sensors.motion.update', {
            'lastupdate': session.AnyArg(),
            'sensor': 'name',
            'on': False,
        })
        self.session.assert_event_called_with('sensors.motion.off', {
            'lastupdate': session.AnyArg(),
            'sensor': 'name',
            'duration': 666,
            'chartable': False,
        })

    def test_process_event_gpio_off_not_triggered(self):
        event = {
            'startup': False,
            'event': 'gpios.gpio.off',
            'params': {
                'uuid': '123-456-789',
                'duration': 666,
            }
        }
        sensor = {
            'lastupdate': 12345678,
            'lastduration': 123,
            'uuid': '123-456-789',
            'name': 'name',
            'type': 'motion',
            'subtype': 'generic',
            'on': False,
            'inverted': False,
            'gpios': [{'gpio':'GPIO18', 'pin':18, 'uuid':'123-456-789'}]
        }
        addon = self.get_addon()
                
        addon.process_event(event, sensor)
        self.assertEqual(self.session.event_call_count('sensors.motion.update'), 0, 'Sensors.motion.update should not be called')
        self.assertEqual(self.session.event_call_count('sensors.motion.on'), 0, 'Sensors.motion.on event not should be called')
        self.assertEqual(self.session.event_call_count('sensors.motion.off'), 0, 'Sensors.motion.off should not be called')

    def test_update_sensor_moves_gpio(self):
        self.module.raspi_gpios = {'GPIO18': 12, 'GPIO19': 35}
        self.get_addon().raspi_gpios = self.module.raspi_gpios
        self.session.add_mock_command(self.session.make_mock_command('add_gpio', side_effect=[
            {'uuid': 'gpio-18', 'pin': 12, 'gpio': 'GPIO18'},
            {'uuid': 'gpio-19', 'pin': 35, 'gpio': 'GPIO19'},
        ]))
        self.session.add_mock_command(self.session.make_mock_command('update_gpio', data={
            'uuid': 'gpio-19',
            'pin': 35,
            'gpio': 'GPIO19',
        }))
        self.session.add_mock_command(self.session.make_mock_command('delete_gpio', data=True))
        self.module._start_sensor_task = Mock()
        self.module._stop_sensor_task = Mock()

        added = self.module.add_sensor('motion', 'generic', {
            'name': 'hall',
            'gpio': 'GPIO18',
            'inverted': False,
        })[0]

        self.session.set_mock_command_response('get_assigned_gpios', data=['GPIO18'])

        updated = self.module.update_sensor(added['uuid'], {
            'name': 'hall',
            'gpio': 'GPIO19',
            'inverted': False,
        })[0]

        self.assertEqual(updated['uuid'], added['uuid'], 'Sensor uuid should stay the same')
        self.assertEqual(updated['gpios'][0]['gpio'], 'GPIO19', 'Motion sensor should move to the new gpio')
        self.assertEqual(updated['gpios'][0]['uuid'], 'gpio-19', 'Motion sensor should store the new gpio uuid')
        self.session.assert_command_called_with('delete_gpio', {'device_uuid': 'gpio-18'}, to='gpios')
        self.assertTrue(
            self.session.command_called_with('add_gpio', {
                'name': 'hall_motion.' + added['uuid'],
                'gpio': 'GPIO19',
                'mode': 'input',
                'keep': False,
                'inverted': False,
            }, to='gpios'),
            'New gpio should be created with a temporary name',
        )
        self.assertTrue(
            self.session.command_called_with('update_gpio', {
                'device_uuid': 'gpio-19',
                'name': 'hall_motion',
                'keep': False,
                'inverted': False,
            }, to='gpios'),
            'New gpio should be renamed after the previous gpio is released',
        )
