# Changelog

## 1.2.3

* Mimic card: the confirmation popup is now off by default (`confirm: true` brings it back).

## 1.2.2

* Mimic card: fixed the bottom keys jumping across the card when pressed.

## 1.2.1

* Card registration now logs why it failed instead of failing silently.

## 1.2.0

* New **DSE controller mimic** Lovelace card (`type: custom:dse-controller-card`),
  styled on the DSE7420 MKII front panel: green LCD (three rows per page, D-pad to
  change page / scroll), mains / generator mimic diagram with on-load and available
  LEDs, Stop / Manual / Transfer-to-mains / Auto / Transfer-to-generator / Start keys
  and Mute / Lamp test soft keys. Served and loaded automatically by the integration;
  it finds its entities by itself.

## 1.1.2

* Entities are now created for every register the controller *implements*, not only
  those with a usable value when the integration loaded. A fitted sensor that was
  faulty / out of range / unpowered at that moment (for example ECU values while the
  engine was stopped) now gets an entity that shows unavailable until it has a value,
  instead of never being created.
* "Under measurable range" is shown as 0 for fuel level, atmospheric pressure and
  auxiliary pressure / level senders too (as for oil, coolant, fuel and turbo
  pressure in 1.1.1). Temperatures are unchanged.
* The "Manually create entities" list now means "not implemented by the controller".

## 1.1.1

* Fix oil pressure (and coolant / fuel / turbo pressure) going unavailable when the
  engine is stopped: the controller reports the "under measurable range" value for
  a pressure just below zero, which is now shown as 0.

## 1.1.0

* **Reconfigure** flow (connection, update delay, control entities) and a
  **Manually create entities** switch: lists every entity the controller gave no
  value for at load time and lets you create them anyway. Also available from
  **Configure**.
* New **Engine running** binary sensor (engine speed, falling back to generator
  frequency).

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
