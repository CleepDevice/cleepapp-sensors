angular
.module('Cleep')
.directive('sensorsConfigComponent', ['$rootScope', 'toastService', 'cleepService', 'sensorsService', 'confirmService', '$filter', '$timeout', '$location',
function($rootScope, toast, cleepService, sensorsService, confirm, $filter, $timeout, $location) {

    var sensorsController = ['$scope', function($scope) {
        var self = this;
        self.drivers = {};
        self.devices = cleepService.devices;
        self.name = '';
        self.selectedGpios = [];
        self.inverted = false;
        self.onewires = [];
        self.onewire = undefined;
        self.intervals = [
            { label:'5 minutes', value: 300 },
            { label:'15 minutes', value: 900 },
            { label:'30 minutes', value: 1800 },
            { label:'1 hour', value: 3600 },
        ];
        self.interval = self.intervals[1].value;
        self.offset = 0;
        self.offsetUnit = 'celsius';
        self.addresses = [
            { label: 'Only one, or the first: AD0 left unconnected', value: 104 },
            { label: 'The second one: AD0 connected to 3.3V', value: 105 },
        ];
        self.address = self.addresses[0].value;
        self.TYPES = {
            MULTI: 'multi',
            MOTION: 'motion',
            CONTACT: 'contact',
            IMU: 'imu',
            NFC: 'nfc',
            TEMPERATURE: 'temperature',
            DHT22: 'dht22',
        };
        self.SUBTYPES = {
            GENERIC: 'generic',
            MAGNETIC: 'magnetic',
            MPU6050: 'mpu6050',
            PN5180: 'pn5180',
            ONEWIRE: 'onewire',
            DHT22: 'dht22',
        };
        self.type = null;
        self.typeKey = null;
        self.sensors = [];
        self.types = [];
        self.updateDevice = false;
        self.editingUuid = null;
        self.editButtons = [
            { label: 'Cancel', click: function() { self.cancelEdit(); } },
            { label: 'Update sensor', icon: 'pencil', click: function() { self.updateSensor(); } },
        ];
        self._unsubscribers = [];

        self._typeFromKey = function(key) {
            for (const item of self.types) {
                if (item.value === key) {
                    return { type: item.sensorType, subtype: item.subtype };
                }
            }

            if (!self.types[0]) {
                return null;
            }
            console.error('No sensor type found, return default value');
            return { type: self.types[0].sensorType, subtype: self.types[0].subtype };
        };

        self._getSensorType = function(sensor) {
            for (const item of self.types) {
                if (item.sensorType === sensor.type && item.subtype === sensor.subtype) {
                    return { type: item.sensorType, subtype: item.subtype };
                }
            }

            console.error('No sensor type found, return default value');
            return self.types[0] ? { type: self.types[0].sensorType, subtype: self.types[0].subtype } : null;
        };

        self._setTypeKey = function(key) {
            self.typeKey = key;
            self.type = self._typeFromKey(key);
        };

        self._refreshGpios = function() {
            $rootScope.$broadcast('refresh-gpios');
        };

        self._resetEditorValues = function() {
            self.name = '';
            self.inverted = false;
            self.updateDevice = false;
            self.editingUuid = null;
            self._setTypeKey(self.types[0] ? self.types[0].value : null);
            self.onSensorTypeChanged();
            self.interval = self.intervals[1].value;
            self.offset = 0;
            self.offsetUnit = 'celsius';
            self.onewires = [];
            self.onewire = undefined;
            self.address = self.addresses[0].value;
            self._refreshGpios();
        };

        self.gotoDriversPage = function() {
            $location.url('/module/system?tab=drivers');
        };

        self._validateSensorForm = function() {
            if (!self.name || !self.name.length) {
                toast.error('Please fill the sensor name');
                return false;
            }
            if (self.type && self.type.subtype === self.SUBTYPES.ONEWIRE) {
                if (!self.onewire || !self.onewire.device) {
                    toast.error('Please scan and select an onewire device');
                    return false;
                }
            } else if (self.type && self.type.subtype === self.SUBTYPES.MPU6050) {
                if (!self.drivers.i2c) {
                    toast.error('Please install the I2C driver');
                    return false;
                }
                if (self.address !== 104 && self.address !== 105) {
                    toast.error('Please choose which MPU6050 module to use');
                    return false;
                }
            } else if (self.type && self.type.subtype === self.SUBTYPES.PN5180) {
                if (!self.drivers.spi) {
                    toast.error('Please install the SPI driver');
                    return false;
                }
            } else if (!self.selectedGpios[0] || !self.selectedGpios[0].gpio) {
                toast.error('Please select a gpio pin');
                return false;
            }
            return true;
        };

        self.cancelEdit = function() {
            self._resetEditorValues();
        };

        self.onSensorTypeChanged = function(key) {
            if (key) {
                self.typeKey = key;
            }
            self.type = self._typeFromKey(self.typeKey);
            if (self.updateDevice) {
                return;
            }
            if (!self.type) {
                self.selectedGpios = [];
                return;
            }

            if (self.type.subtype === self.SUBTYPES.ONEWIRE || self.type.subtype === self.SUBTYPES.MPU6050 || self.type.subtype === self.SUBTYPES.PN5180) {
                self.selectedGpios = [];
                return;
            }

            self.selectedGpios = [{'gpio':null, 'label':'gpio'}];
        };

        self.getSensorData = function(update) {
            var data = {};
            if (self.type.type === self.TYPES.MOTION || self.type.type === self.TYPES.CONTACT) {
                data = {
                    name: self.name,
                    gpio: self.selectedGpios[0].gpio,
                    inverted: self.inverted,
                };
            } else if (self.type.type === self.TYPES.TEMPERATURE && self.type.subtype === self.SUBTYPES.ONEWIRE) {
                data = {
                    name: self.name,
                    device: self.onewire.device,
                    path: self.onewire.path,
                    interval: self.interval,
                    offset: self.offset,
                    offset_unit: self.offsetUnit,
                };
            } else if (self.type.subtype === self.SUBTYPES.DHT22) {
                data = {
                    name: self.name,
                    gpio: self.selectedGpios[0].gpio,
                    interval: self.interval,
                    offset: self.offset,
                    offset_unit: self.offsetUnit,
                };
            } else if (self.type.subtype === self.SUBTYPES.MPU6050) {
                data = {
                    name: self.name,
                    address: self.address,
                };
            } else if (self.type.subtype === self.SUBTYPES.PN5180) {
                data = {
                    name: self.name,
                };
            }

            return data;
        };

        self.addSensor = function() {
            if (!self._validateSensorForm()) {
                return;
            }
            const sensorData = self.getSensorData(false);
            sensorsService.addSensor(self.type.type, self.type.subtype, sensorData)
                .then(function(response) {
                    if (response && response.error) {
                        return;
                    }
                    return cleepService.reloadDevices().then(function() {
                        toast.success('Sensor added');
                        self._resetEditorValues();
                        self._refreshGpios();
                    });
                });
        };

        self._fillEditorValues = function(device) {
            self.name = device.name;
            self.type = self._getSensorType(device);
            self.typeKey = self.type ? self.type.subtype : null;
            if (!self.type) {
                return;
            }

            if (self.type.subtype === self.SUBTYPES.DHT22) {
                self.selectedGpios = [{gpio:device.gpios[0].gpio, label:'gpio'}];
                self.interval = device.interval;
                self.offset = device.offset;
                self.offsetUnit = 'celsius';
            } else if (self.type.type === self.TYPES.MOTION || self.type.type === self.TYPES.CONTACT) {
                self.selectedGpios = [{gpio:device.gpios[0].gpio, label:'gpio'}];
                self.inverted = device.inverted;
            } else if (self.type.subtype === self.SUBTYPES.ONEWIRE) {
                self.selectedGpios = [];
                self.onewire = { device: device.device, path: device.path };
                self.interval = device.interval;
                self.offset = device.offset;
                self.offsetUnit = 'celsius';
            } else if (self.type.type === self.TYPES.TEMPERATURE) {
                self.selectedGpios = [{gpio:device.gpios[0].gpio, label:'gpio'}];
                self.interval = device.interval;
                self.offset = device.offset;
                self.offsetUnit = 'celsius';
            } else if (self.type.subtype === self.SUBTYPES.MPU6050) {
                self.selectedGpios = [];
                self.address = device.address;
            } else if (self.type.subtype === self.SUBTYPES.PN5180) {
                self.selectedGpios = [];
            }
        };

        self._scrollToForm = function() {
            $timeout(function() {
                const form = document.getElementById('sensor-form');
                if (form) {
                    form.scrollIntoView({ behavior: 'smooth', block: 'start' });
                }
            });
        };

        self.openUpdateForm = function(device) {
            self.updateDevice = true;
            self.editingUuid = device.uuid;
            self._fillEditorValues(device);
            self._scrollToForm();
        };

        self.updateSensor = function() {
            if (!self._validateSensorForm() || !self.editingUuid) {
                return;
            }
            const sensorData = self.getSensorData(true);
            sensorsService.updateSensor(self.editingUuid, sensorData)
                .then(function(response) {
                    if (response && response.error) {
                        return;
                    }
                    return cleepService.reloadDevices().then(function() {
                        toast.success('Sensor updated');
                        self._resetEditorValues();
                        self._refreshGpios();
                    });
                });
        };

        self.openDeleteDialog = function(device) {
            confirm.open('Delete sensor?', 'All sensor data will be deleted and you will not be able to restore it!', 'Delete')
                .then(function() {
                    return sensorsService.deleteSensor(device.uuid);
                })
                .then(function(response) {
                    if (response && response.error) {
                        return;
                    }
                    return cleepService.reloadDevices().then(function() {
                        toast.success('Sensor deleted');
                        if (self.editingUuid === device.uuid) {
                            self._resetEditorValues();
                        }
                        self._refreshGpios();
                    });
                })
                .catch(angular.noop);
        };

        self.capitalize = function(str) {
            return str.charAt(0).toUpperCase() + str.slice(1);
        };

        self.$onInit = function() {
            cleepService.getModuleConfig('sensors')
                .then(function(config) {
                    self.drivers = config.drivers;
                    var types = [];
                    var typeLabels = {
                        generic: 'Motion sensor',
                        magnetic: 'Door / window contact',
                        mpu6050: 'MPU6050 tilt + vibration',
                        pn5180: 'PN5180 NFC reader',
                        onewire: 'DS18B20 temperature',
                        dht22: 'DHT22 temperature + humidity',
                    };
                    for (const addon in config.sensorstypes) {
                        var addonTypes = config.sensorstypes[addon].types;
                        var subtype = config.sensorstypes[addon].subtype;
                        types.push({
                            label: typeLabels[subtype] || (self.capitalize(subtype) + ': ' + addonTypes.join('+')),
                            value: subtype,
                            sensorType: addonTypes[0],
                            subtype: subtype,
                        });
                    }
                    self.types = types;
                    self._resetEditorValues();
                });
        };

        self.$onDestroy = function() {
            (self._unsubscribers || []).forEach(function(off) {
                if (typeof off === 'function') {
                    off();
                }
            });
            self._unsubscribers = [];
        };

        self._refreshSensorList = function(devices) {
            if (!devices) {
                self.sensors = [];
                return;
            }

            self.devices = devices;
            const sensorDevices = devices.filter((device) => device.module === 'sensors');
            const sensors = [];
            for (const device of sensorDevices) {
                sensors.push({
                    icon: self.getSensorIcon(device.type),
                    title: self.getSensorTitle(device),
                    subtitle: self.getSensorSubtitle(device),
                    clicks: [
                        {
                            icon: 'pencil',
                            tooltip: 'Edit sensor',
                            click: self.openUpdateForm,
                            meta: { device },
                        },
                        {
                            icon: 'delete',
                            tooltip: 'Delete sensor',
                            click: self.openDeleteDialog,
                            style: 'md-accent',
                            meta: { device },
                        },
                    ],
                });
            }
            self.sensors = sensors;
        };

        self._unsubscribers.push($rootScope.$watchCollection(
            () => cleepService.devices,
            (newDevices) => {
                self._refreshSensorList(newDevices);
            }
        ));
        self._unsubscribers.push($rootScope.$on('devices.updated', function() {
            self._refreshSensorList(cleepService.devices);
        }));

        self.getSensorSubtitle = function (sensor) {
            let subtitle = (sensor.gpios || []).map((gpio) => gpio.gpio).join(', ');

            switch (sensor.type) {
                case 'temperature':
                case 'dht22':
                    subtitle += ' · offset ' + sensor.offset + '°C';
                    subtitle += ' · every ' + (sensor.interval / 60) + ' min';
                    break;
                case 'imu':
                    subtitle = Number(sensor.address) === 105 ? 'AD0 connected to 3.3V' : 'AD0 left unconnected';
                    break;
                case 'nfc':
                    subtitle = 'SPI reader';
                    break;
                case 'motion':
                case 'contact':
                    break;
            }

            return subtitle;
        };

        self.getSensorTitle = function (sensor) {
            let title = '<strong>' + sensor.name + '</strong>: ';

            switch (sensor.type) {
                case 'temperature':
                    title += sensor.celsius == null ? '-' : sensor.celsius + '°C';
                    break;
                case 'dht22':
                    title += sensor.celsius == null ? '-' : sensor.celsius + '°C';
                    title += ', ' + (sensor.humidity == null ? '-' : sensor.humidity) + '%';
                    break;
                case 'motion':
                    title += sensor.on ? 'ON' : 'OFF';
                    title += ', last motion ' + (sensor.lastduration || 0) + ' s';
                    break;
                case 'contact':
                    title += sensor.open ? 'OPEN' : 'CLOSED';
                    title += ', last open ' + (sensor.lastduration || 0) + ' s';
                    break;
                case 'imu':
                    title += sensor.pitch == null ? '-' : sensor.pitch + '°';
                    title += ' / ' + (sensor.roll == null ? '-' : sensor.roll + '°');
                    title += ', vibration ' + (sensor.vibration == null ? '-' : sensor.vibration);
                    break;
                case 'nfc':
                    title += sensor.present ? 'PRESENT' : 'AWAY';
                    if (sensor.present && sensor.uid) {
                        title += ' · ' + sensor.uid;
                    }
                    break;
            }

            title += ' · ' + $filter('hrDatetime')(sensor.lastupdate);

            return title;
        };

        self.getSensorIcon = function (sensorType) {
            switch (sensorType) {
                case 'motion': return 'motion-sensor';
                case 'contact': return 'door';
                case 'imu': return 'axis-arrow';
                case 'nfc': return 'nfc';
                case 'temperature':
                case 'dht22': return 'thermometer';
                default: return 'lightbulb-question';
            }
        };

        $scope.$watch(
            function() { return self.typeKey; },
            function(key, previous) {
                if (key === previous) {
                    return;
                }
                self.onSensorTypeChanged(key);
            }
        );

    }];

    return {
        templateUrl: 'sensors.config.html',
        replace: true,
        scope: true,
        controller: sensorsController,
        controllerAs: '$ctrl',
    };
}]);
