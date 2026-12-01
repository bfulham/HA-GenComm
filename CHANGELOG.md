# Changelog

## 1.0.0

* Continuous polling: the next read starts a configurable delay (0.05 s minimum,
  1 s default) after the previous read finishes, so the update rate adapts to the
  link. Rarely changing blocks (accumulators, ECU extras, auxiliary senders) are
  read every 10 s.
* Removed duplicate entities: control mode sensor is dropped when the operating
  mode select exists; telemetry start/cancel buttons removed in favour of the
  telemetry-start switch; lock / telemetry-start state shown as binary sensors
  only when the switches are not created.
* Fixed panel-lock flags using the Home Assistant "lock" device class, which
  displays inverted state.
* Select exposes `reported_mode` for modes that cannot be selected remotely.

## 0.1.0

* Initial release: sensors, ~80 named alarms, mode select, control buttons and
  switches, remote control outputs, Modbus TCP / RTU config flow.
