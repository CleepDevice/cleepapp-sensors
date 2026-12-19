angular
.module('Cleep')
.component('configSensorImg', {
    template: `
    <config-basic cl-title="$ctrl.clTitle">
        <cl-app-img
            ng-if="$ctrl.type && $ctrl.type.subtype === $ctrl.subtypes.ONEWIRE"
            cl-src="images/ds18b20.png" cl-height="240px"
        ></cl-app-img>
        <cl-app-img
            ng-if="$ctrl.type && $ctrl.type.subtype === $ctrl.subtypes.GENERIC"
            cl-src="images/pir_motion.png" cl-height="240px"
        ></cl-app-img>
        <cl-app-img
            ng-if="$ctrl.type && $ctrl.type.subtype === $ctrl.subtypes.DHT22"
            cl-src="images/dht22.png" cl-height="240px"
        ></cl-app-img>
        <cl-app-img
            ng-if="$ctrl.type && $ctrl.type.subtype === $ctrl.subtypes.MAGNETIC"
            cl-src="images/opening_contact.png" cl-height="240px"
        ></cl-app-img>
        <cl-app-img
            ng-if="$ctrl.type && $ctrl.type.subtype === $ctrl.subtypes.MPU6050"
            cl-src="images/mpu6050.png" cl-height="240px"
        ></cl-app-img>
        <cl-app-img
            ng-if="$ctrl.type && $ctrl.type.subtype === $ctrl.subtypes.PN5180"
            cl-src="images/pn5180.png" cl-height="300px"
        ></cl-app-img>
    </config-basic>
    `,
    bindings: {
        clTitle: '@',
        type: '<',
        subtypes: '<',
        types: '<',
    },
});

angular
.module('Cleep')
.component('configSensorOnewire', {
    template: `
    <config-basic cl-title="$ctrl.title" ng-if="!$ctrl.hasDriverInstalled">
        <md-button
            class="md-raised md-accent"
            ng-click="$ctrl.gotoDriversPage()"
        >
            <cl-icon cl-icon="plus"></cl-icon>
            Install driver
        </md-button>
    </config-basic>
    <config-select
        ng-if="$ctrl.hasDriverInstalled"
        cl-title="Select onewire device to use" cl-btn-icon="magnify-scan" cl-btn-tooltip="Scan onewire bus"
        cl-items="$ctrl.onewires" cl-model="$ctrl.onewire" cl-click="$ctrl.getOnewires()"
    ></config-select>
    `,
    bindings: {
        drivers: '<',
        devices: '<',
        onewire: '=',
        updateDevice: '<',
        types: '<',
        subtypes: '<',
    },
    controller: function ($location, sensorsService, toastService) {
        const ctrl = this;
        ctrl.hasDriverInstalled = false;
        ctrl.title = '';
        ctrl.onewires = [];
        ctrl.currentDevice = undefined;

        ctrl.$onChanges = function (changes) {
            if (changes.drivers?.currentValue) {
                ctrl.hasDriverInstalled = !!changes.drivers.currentValue['onewire'];
            }
            if (changes.onewire?.currentValue?.device && !ctrl.onewires.length) {
                ctrl.currentDevice = changes.onewire.currentValue.device;
                ctrl.onewires = [{
                    label: 'DS18B20 ' + changes.onewire.currentValue.device,
                    value: changes.onewire.currentValue,
                    disabled: false,
                }];
            }
            ctrl.setTitle();
        };

        ctrl.setTitle = function () {
            ctrl.title = ctrl.hasDriverInstalled ? 'Scan Onewire bus' : 'Onewire driver is not installed';
        };

        ctrl.getOnewires = function () {
            sensorsService.getOnewires()
                .then(function(resp) {
                    if (resp && resp.error) {
                        return;
                    }
                    const onewires = [];
                    for (const onewire of (resp.data || [])) {
                        const disabled = (ctrl.devices || []).some(function(device) {
                            if (ctrl.updateDevice && ctrl.currentDevice && device.device === ctrl.currentDevice) {
                                return false;
                            }
                            return ctrl.__compareDevices(device, onewire);
                        });
                        onewires.push({
                            label: 'DS18B20 ' + onewire.device,
                            value: onewire,
                            disabled: disabled,
                        });
                    }
                    ctrl.onewires = onewires;
                    const current = ctrl.updateDevice && ctrl.currentDevice
                        ? onewires.find(function(item) { return item.value.device === ctrl.currentDevice && !item.disabled; })
                        : undefined;
                    const firstFree = onewires.find(function(item) { return !item.disabled; });
                    ctrl.onewire = current ? current.value : (firstFree ? firstFree.value : undefined);

                    if (!ctrl.onewires.length) {
                        toastService.info('No device detected. Please check connections or reboot raspberry if not already done.');
                    }
                });
        };

        ctrl.__compareDevices = function (device, onewire) {
            return device.type === ctrl.types.TEMPERATURE
                && device.subtype === ctrl.subtypes.ONEWIRE
                && device.device === onewire.device;
        };

        ctrl.gotoDriversPage = function () {
            $location.url('/module/system?tab=drivers');
        };
    },
});
