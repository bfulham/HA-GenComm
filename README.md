# DSE GenComm for Home Assistant

A HACS custom integration for **Deep Sea Electronics (DSE)** generator controllers
that speak **GenComm** over Modbus. Written against the DSE GenComm standard and
targeting the **DSE7410 MKII / DSE7420 MKII** (the 72xx/73xx/74xx MKII register
family); other GenComm controllers should work for the common pages.

* Local, no cloud, **as fast as the link allows**: the next read starts a
  short, configurable delay (minimum 0.05 s, default 1 s) *after the previous one
  finishes*, so the update rate adapts to the speed of your connection. Rarely
  changing blocks (counters, ECU extras) are read every 10 s so the live data can
  be polled quickly.
* Connects over Modbus **TCP** (Ethernet port, DSE855, gateway) or
  **RTU** (RS485/RS232).
* Entities are created for the registers your controller actually implements.
  A fitted sensor with no usable value right now (sender fault, ECU switched off
  while stopped, out of range) still gets an entity, which shows *unavailable*
  until a value returns. Registers the controller reports as "unimplemented" are
  not created (you can add them by hand, see below). For pressure and level
  senders the controller's "under measurable range" reading is shown as 0.

## Installation

1. HACS → Integrations → ⋮ → *Custom repositories* → add this repository as an
   **Integration**.
2. Install **DSE GenComm**, restart Home Assistant.
3. Settings → Devices & services → *Add integration* → **DSE GenComm**.

On the controller, enable Modbus in DSE Configuration Suite (TCP port 502 or the
serial settings, and the Modbus slave ID) and make sure the Modbus master is
allowed to connect.

## What you get

| Platform | Entities |
|---|---|
| Sensors | Control mode (when control is not enabled; otherwise it is the mode select); engine speed, oil pressure, coolant/oil temperature, fuel level, battery & charge-alternator voltage; generator and mains frequency, L-N / L-L voltages, per-phase current and power, earth current; total/apparent/reactive power, power factor, load %; engine run time, starts, kWh, fuel used, time to maintenance; ECU/CAN extras (disabled by default); auxiliary senders 1-4; active alarm count (names in attributes) |
| Binary sensors | **Engine running** (derived: engine speed ≥ 500 rpm, or generator frequency ≥ 20 Hz if there is no speed input); shutdown / electrical trip / warning / controlled shutdown alarms, control-unit failure, panel-lock states, **~80 named alarms** from page 154 (emergency stop, low oil pressure, fail to start, over-speed, …) with `condition` attribute (warning / shutdown / electrical_trip / …), virtual outputs 1-18 (disabled by default; e.g. "generator available" if you map it) |
| Select | **Operating mode**: stop, auto, manual, test on load, auto with manual restore, off (attribute `reported_mode` also shows modes that cannot be selected remotely) |
| Buttons | Start engine, mute alarm, reset alarms, transfer to generator / mains, lamp test, reset mains failure, clear telemetry alarm, reset maintenance alarms 1-3 |
| Switches | Lock user controls, telemetry start in auto, remote control outputs 1-10 (page 193, disabled by default) |

### No duplicate entities

Each thing appears once: with control enabled the operating mode is the select
(not also a sensor) and lock / telemetry-start state are switches; with control
disabled they are read-only sensors / binary sensors instead.

### Entities that were not added

Entities are not created for registers the controller reports as "unimplemented".
If something you need is missing, open **Settings → Devices & services → DSE
GenComm → ⋮ → Reconfigure** (or **Configure**), turn on **Manually create
entities**, and choose from the list of everything that was not added. Chosen
entities are created (and enabled) even if they are normally disabled by default,
and show *unavailable* until the controller returns a value. Reconfigure can also
change the host / serial settings and slave ID.

### Update rate

*Settings → Devices & services → DSE GenComm → Configure → Delay between reads.*
Lower values update faster but load the controller and the bus more (RS485 at low
baud rates may not keep up with very small delays) and write more states.

### Control is opt-in

Everything that *writes* to the controller (select, buttons, switches) is only
created if you tick **Create control entities** in the setup form or options.
Starting an engine or operating a load transfer from software can be dangerous
and may affect other equipment — make sure it is safe and that you understand
your controller's configuration first. Controls are sent exactly as DSE
document 056-051 specifies: the control key and its one's-complement are written
to registers `0x1008`/`0x1009` in a **single** Modbus function 16 write. The
controller may reject functions it does not support or when its controls are
locked; the error is surfaced in Home Assistant.

### Remote control outputs

Switches "Remote control 1-10" write 0/1 to registers `0xC100`–`0xC109`. They
only do something if an output, LED or PLC element in the controller's
configuration uses the matching *Remote control source*.

## Mimic card

The integration ships a front-panel style card that is loaded automatically
(refresh the browser after updating). Add it with *Add card -> DSE controller mimic*
or in YAML:

```yaml
type: custom:dse-controller-card
# optional
device_id: <device id>        # only if you have several controllers
model: 7420 MKII
confirm: false                # set true to ask before start / stop / transfer
entities:                     # optional overrides (entity key -> entity_id)
  generator_on_load: binary_sensor.my_generator_breaker
  mains_on_load: binary_sensor.my_mains_breaker
```

Left / right on the D-pad change LCD page, up / down scroll, the tick returns to the
status page. Mode and button presses need *Allow control* enabled; otherwise those
buttons are dimmed. The on-load LEDs stay off unless you map them with `entities:`
because breaker state is not polled by the integration. The layout follows the DSE7420 MKII front panel; the Mute and Lamp test soft keys
are this card's own mapping.

## Protocol notes

* All DSE registers are holding registers (function 3 read, function 16 write);
  addresses are zero based: `address = page × 256 + offset`.
* 32-bit values are two registers, high register first; signed values are two's
  complement; scaling is applied as documented.
* Sentinels `0xFFF8–0xFFFF` / `0x7FF8–0x7FFF` (16-bit) and the 32-bit
  equivalents are decoded as "unavailable".
* Pages polled: 3 (status), 4 (basic), 5 (ECU/aux), 6 (derived power), 7
  (accumulated), 154 (named alarms), 191 (virtual outputs), 193 (remote
  control). Blocks the controller rejects at start-up are skipped.

## Limitations / not implemented

* Named alarms use the **72xx/73xx/61xx/74xx MKII** page-154 layout. Other
  families use a different alarm order.
* **Unnamed (user-configured) alarms and inputs** (pages 153/160/170/200+) are not
  exposed yet; they need the string pages to get their names.
* Entities are created from what the controller reports at integration load;
  reload the integration after changing controller configuration.
* Tested against a simulated Modbus server and unit tests, **not yet against real
  hardware** — please open an issue with your findings.

## Development

```
pip install pytest
pytest
```

`custom_components/dse_gencomm/gencomm.py` is the pure protocol layer (register
tables, decoding, control keys) and has no Home Assistant dependency.
