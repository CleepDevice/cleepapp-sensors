# Changelog

## [2.0.0] - 2026-12-19

### Changed

- Bump to 2.0.0 for Cleep ≥ 0.2.1 delivery
- Replace legacy `postinst.sh` / `postuninst.sh` with InstallManifest (`postinst.json` / `postuninst.json`)
- Read DHT22 sensors in Python through the shared RPi.GPIO stack; drop the WiringPi helper binary and its C sources
- Add black/isort pre-commit hooks, `.codacy.yml`, `pyproject.toml`, `pytest.ini`, richer `.gitignore`
- Module URLs point to `CleepDevice/cleepapp-sensors`
- Sensor dialog: Cancel action, pin/onewire validation, inverted-state switch, wiring images, and onewire device selection
- Split backend tests by addon (`test_sensor_dht22.py`, `test_sensor_onewire.py`, `test_sensor_motion_generic.py`, …)
- Represent one DHT22 as a single Cleep device (`dht22`) with temperature and humidity, one widget, and a chartable `sensors.dht22.update` event carrying celsius, fahrenheit and humidity
- Keep sensors UI in Celsius until Parameters exposes a metric choice
- Remove the temperature offset unit selector and always send a Celsius offset
- Make sensors events chartable by default so onewire, humidity and motion history can be stored
- DHT22 re-emits `sensors.temperature.update` and `sensors.humidity.update` after `sensors.dht22.update`, with `chartable=False` so charts keeps the combined DHT22 series
- Motion history is stored from `sensors.motion.update` with `on` true/false; `sensors.motion.on` and `sensors.motion.off` stay available for subscribers with `chartable=False`
- Read a DHT22 immediately when its task starts, instead of waiting for the first interval
- Remove the unused humidity device widget and config branches; DHT22 still stores and displays humidity
- Reserve each DHT22 GPIO so gpios does not watch the pin, convert existing DHT22 inputs at startup, and release the reservation when the sensor is deleted
- Replace the floating add button with an Add action on the sensors list header
- Bind the sensor type selector to a string key so opening the add dialog no longer raises a JavaScript error
- Show the sensors list and the add/edit form on the same configuration page, without a modal
- Add a placeholder on the sensor name field
- Place the motion inverted-state switch after the GPIO pin selector
- Add a gray wiring note under the motion sensor diagram, pointing 5V, GND and GPIO cables to the colored pins on the board below, and mentioning optional PIR potentiometers and hardware delay
- Explain the motion inverted-state switch with a subtitle
- Add a gray installation note under the DS18B20 wiring diagram, including how to wire several sensors on the same bus
- Place the onewire device selector just below the DS18B20 installation note
- Add a gray installation note under the DHT22 wiring diagram and place the GPIO selector just below it, before interval and offset
- Slightly enlarge the sensor wiring diagrams
- Use clearer sensor type labels: Motion sensor, DS18B20 temperature, DHT22 temperature + humidity
- Place Cancel and Update sensor on the same row when editing a sensor
- Show the motion widget last update under ON/OFF in smaller text
- Use simpler labels in the sensors configuration list
- Label scanned 1-Wire devices as DS18B20
- Allow changing a sensor GPIO or DS18B20 device while keeping the same device and chart history
- Add magnetic door and window contacts as opening sensors, with OPEN/CLOSED state, chart history and dedicated events
- Add MPU6050 sensors over I2C, with tilt, vibration, shock events and a wiring diagram
- Explain the two MPU6050 AD0 wirings without showing I2C addresses in the form
- Add PN5180 NFC readers over SPI, with badge presence, identifier, and a wiring diagram
- Quote the I2C and SPI driver install titles so selecting a PN5180 no longer raises a JavaScript error
- Align I2C and SPI driver filenames with the Cleep driver class-name rule
- Declare the sensors website URL and reference wiring images from the configuration HTML so publication analysis stays clean
- Expose `get_onewire_devices` on the sensors module so documentation checks can see the command
- Keep PN5180 GPIO setup on the imported RPi.GPIO instance so code quality checks stay clean

### Fixed

- Let the onewire driver update `/boot/config.txt` and `/etc/modules` through the unrestricted filesystem, so sensors can start on Cleep 0.2.1
- Sensor wiring image now follows the selected type after switching to onewire or DHT22
- Align form row chevrons by removing the extra padding applied to sensors-specific components
- Align sensors list row icons with the add/edit form rows
- Motion dialog never showed the inverted-state switch (`TYPE_MOTION` vs `TYPES.MOTION`)
- Onewire add/update could not read the selected bus device
- Onewire scan marked every device as already used
- Config list showed Fahrenheit as `-` because of the `farenheit` typo
- DHT22 edit ignored a lone temperature device when restoring the offset
- Interval updates restart the sensor task with the new period
- Each physical sensor now owns its polling task, so several DHT22 or DS18B20 probes can run together
- Frontend success toasts skip when the RPC response has an error
- Add/update/delete sensor commands keep the original validation or GPIO error message
- Failed onewire readings keep the last value and do not publish an update event
- Onewire does not publish a temperature event when the device cannot be updated
- Humidity widget displays `0` instead of `-`
- Onewire GPIO4 is reserved when the driver is already installed, reservation failures are logged, and add uses `get_reserved_gpios` with a clear error if the pin is missing
- Driver uninstall frees GPIO4 with `device_uuid`, and sensor deletion checks reservation with the GPIO name so the last DS18B20 does not delete GPIO4
- Refresh sensor values in the configuration list when a device update arrives
- Store motion `lastduration` from the `sensors.motion.off` duration so the configuration list shows the latest OFF duration
- Change a sensor GPIO without treating the internal GPIO name as an already used sensor name

## [1.2.0] - 2024-10-25

### Changed

- Migrate to Cleep components
- Use task_factory
- Improve code quality


## [1.1.0] - 2021-05-24

### Changed

- Migration to python3
- Update after core changes
- Update after gpios changes
- Improve code quality and confidence

## [1.0.0] - 2019-12-30

- First release
