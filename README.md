# Sensors

Read temperature, humidity, motion, opening contacts, MPU6050 tilt and PN5180 NFC badges from sensors wired to a Raspberry Pi.

Requires Cleep ≥ 0.2.1 (`update` with InstallManifest). Depends on the **gpios** application.

## Features

- DS18B20 temperature sensors on the 1-Wire bus (onewire driver)
- DHT22 temperature + humidity sensors (one Cleep device and one dashboard widget)
- Generic PIR / motion inputs
- Magnetic door and window contacts
- MPU6050 tilt, vibration and shock over I2C
- PN5180 NFC badge presence and identifier over SPI
- Dashboard widgets with last value and history chart
- Events: `sensors.temperature.update`, `sensors.dht22.update`, `sensors.humidity.update`, `sensors.motion.update`, `sensors.motion.on`, `sensors.motion.off`, `sensors.contact.update`, `sensors.contact.open`, `sensors.contact.close`, `sensors.imu.update`, `sensors.imu.shock`, `sensors.nfc.update`, `sensors.nfc.detected`, `sensors.nfc.away`
- Sensors events are chartable by default. A DHT22 also emits temperature and humidity updates for subscribers, without a second charts series. Motion history uses `sensors.motion.update`. Contact history uses `sensors.contact.update`. IMU history uses `sensors.imu.update`; `sensors.imu.shock` is for subscribers. NFC history uses `sensors.nfc.update`; `sensors.nfc.detected` and `sensors.nfc.away` are for subscribers.
- Temperature display and offset are Celsius until Parameters exposes a metric choice

## Hardware

- **DS18B20**: install the onewire driver from the sensor form, then scan the bus. GPIO4 is reserved for 1-Wire.
- **DHT22**: one data GPIO, reserved so gpios does not watch it. The app reads temperature and humidity in Python from the physical pin number and stores both values on a single device. The reservation is released when the sensor is deleted.
- **Motion**: one input GPIO, optional inverted state.
- **Opening contact**: one input GPIO between the contact and GND, optional inverted state. The magnet has no cable.
- **MPU6050**: I2C wiring on 3.3V, GND, SDA and SCL. Install the I2C driver from the sensor form, then reboot. Leave AD0 unconnected for a single module. To use two modules on the same wires, leave AD0 unconnected on the first and connect AD0 to 3.3V on the second.
- **PN5180**: SPI wiring on 5V, 3.3V, GND, CE0, MOSI, MISO, SCK, GPIO24 and GPIO25. Install the SPI driver from the sensor form, then reboot. One reader can be added.

## Commands

- `add_sensor(sensor_type, sensor_subtype, data)`
- `update_sensor(sensor_uuid, data)`
- `delete_sensor(sensor_uuid)`
- `get_onewire_devices()`
