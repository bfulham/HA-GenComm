"""DSE GenComm protocol layer.

Pure Python: no Home Assistant or pymodbus imports, so it can be unit tested on
its own.  Register definitions come from the DSE "GenComm standard" (pages 3, 4,
5, 6, 7, 16, 24, 154, 191 and 193) and the DSE training documents 056-051,
056-076, 056-078, 056-079 and 056-080.

Conventions (from the standard):
* All registers are holding registers, read with function 3 and written with
  function 16.  Addresses are zero based: address = page * 256 + offset.
* 32 bit values use two registers, most significant register first.
* Bits within a register are numbered from 1 in the documents ("16/16" is the
  MSB); here ``bit`` is the 0 based shift.
* Sentinel values mean "not implemented / out of range / sensor fault".
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

PAGE_SIZE = 256


def address(page: int, offset: int) -> int:
    """Return the Modbus address of a GenComm page/offset."""
    return page * PAGE_SIZE + offset


# --------------------------------------------------------------------------- #
# Value decoding
# --------------------------------------------------------------------------- #


def decode_value(
    regs: dict[int, int],
    addr: int,
    size: int = 1,
    signed: bool = False,
    scale: float = 1,
    under_range_zero: bool = False,
) -> int | float | None:
    """Decode a 16 or 32 bit register value.

    Returns ``None`` when a register is missing or holds a sentinel value
    (unimplemented, over/under range, transducer fault, bad data, ...).
    With ``under_range_zero`` the "under measurable range" sentinel decodes as 0
    (a pressure sender reads just below zero when the engine is stopped).
    """
    if size == 1:
        raw = regs.get(addr)
        if raw is None:
            return None
        if under_range_zero and raw == (0x7FFD if signed else 0xFFFD):
            return 0
        if signed:
            if 0x7FF8 <= raw <= 0x7FFF:
                return None
            value = raw - 0x10000 if raw & 0x8000 else raw
        else:
            if raw >= 0xFFF8:
                return None
            value = raw
    elif size == 2:
        hi = regs.get(addr)
        lo = regs.get(addr + 1)
        if hi is None or lo is None:
            return None
        raw = (hi << 16) | lo
        if under_range_zero and raw == (0x7FFFFFFD if signed else 0xFFFFFFFD):
            return 0
        if signed:
            if 0x7FFFFFF8 <= raw <= 0x7FFFFFFF:
                return None
            value = raw - 0x100000000 if raw & 0x80000000 else raw
        else:
            if raw >= 0xFFFFFFF8:
                return None
            value = raw
    else:
        raise ValueError(f"unsupported register size {size}")

    if scale == 1:
        return value
    return round(value * scale, 6)


def is_implemented(
    regs: dict[int, int], addr: int, size: int = 1, signed: bool = False
) -> bool:
    """True if the register exists and is not the "unimplemented" sentinel.

    A register holding another sentinel (under/over range, transducer fault, bad
    data) IS implemented: the sensor is fitted but has no usable value right now,
    e.g. a CAN ECU that is switched off while the engine is stopped.
    """
    if size == 1:
        raw = regs.get(addr)
        return raw is not None and raw != (0x7FFF if signed else 0xFFFF)
    hi, lo = regs.get(addr), regs.get(addr + 1)
    if hi is None or lo is None:
        return False
    return ((hi << 16) | lo) != (0x7FFFFFFF if signed else 0xFFFFFFFF)


def decode_flag(regs: dict[int, int], addr: int, bit: int) -> bool | None:
    """Return a single bit (0 based shift) of a register, None if unimplemented."""
    raw = regs.get(addr)
    if raw is None or raw == 0xFFFF:
        return None
    return bool((raw >> bit) & 1)


def decode_nibble(regs: dict[int, int], addr: int, shift: int) -> int | None:
    """Return a 4 bit alarm condition code at ``shift``."""
    raw = regs.get(addr)
    if raw is None:
        return None
    return (raw >> shift) & 0xF


def decode_string(values: list[int]) -> str:
    """Decode a GenComm string (one UNICODE character per register)."""
    chars = [chr(v) for v in values if 32 <= v < 0xFFF0]
    return "".join(chars).strip()


# --------------------------------------------------------------------------- #
# Control keys (page 16, DSE 056-051)
# --------------------------------------------------------------------------- #

CONTROL_KEY_ADDRESS = address(16, 8)  # 0x1008, followed by the complement at 0x1009
CONTROL_KEY_BASE = 35700

# function codes
FN_STOP = 0
FN_AUTO = 1
FN_MANUAL = 2
FN_TEST_ON_LOAD = 3
FN_AUTO_MANUAL_RESTORE = 4
FN_START_ENGINE = 5
FN_MUTE_ALARM = 6
FN_RESET_ALARMS_BUTTON = 7
FN_TRANSFER_TO_GENERATOR = 8
FN_TRANSFER_TO_MAINS = 9
FN_RESET_MAINS_FAILURE = 10
FN_TELEMETRY_START = 32
FN_CANCEL_TELEMETRY_START = 33
FN_RESET_ALARMS = 34
FN_CLEAR_TELEMETRY_ALARM = 35
FN_LOCK_CONTROLS = 36
FN_UNLOCK_CONTROLS = 37
FN_RESET_MAINTENANCE_1 = 38
FN_RESET_MAINTENANCE_2 = 41
FN_RESET_MAINTENANCE_3 = 42
FN_OFF_MODE = 76
FN_LAMP_TEST = 80


def control_payload(function: int) -> list[int]:
    """Return ``[key, complement]`` to write to the control key registers.

    Both values MUST be sent in one function 16 write.
    """
    if function < 0 or function > 0xFFFF - CONTROL_KEY_BASE:
        raise ValueError(f"invalid control function {function}")
    key = CONTROL_KEY_BASE + function
    return [key, 0xFFFF - key]


# Selectable operating modes -> control function
MODE_FUNCTIONS: dict[str, int] = {
    "stop": FN_STOP,
    "auto": FN_AUTO,
    "manual": FN_MANUAL,
    "test_on_load": FN_TEST_ON_LOAD,
    "auto_manual_restore": FN_AUTO_MANUAL_RESTORE,
    "off": FN_OFF_MODE,
}

# Page 3 register 4 control mode values
CONTROL_MODES: dict[int, str] = {
    0: "stop",
    1: "auto",
    2: "manual",
    3: "test_on_load",
    4: "auto_manual_restore",
    5: "user_configuration",
    6: "test_off_load",
    7: "off",
}

PHASE_ROTATION: dict[int, str] = {
    0: "indeterminate",
    1: "l1_l2_l3",
    2: "l3_l2_l1",
    3: "phase_error",
}

# Remote control sources (page 193): write 0/1 to 0xC100 + n
REMOTE_CONTROL_COUNT = 10
REMOTE_CONTROL_ADDRESS = address(193, 0)  # 0xC100

# --------------------------------------------------------------------------- #
# Register blocks read on each poll
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class Block:
    """A contiguous run of registers read with one function 3 request."""

    name: str
    page: int
    offset: int
    count: int
    # Slow blocks hold values that change rarely (counters, ECU extras); they
    # are read every SLOW_REFRESH seconds instead of on every cycle so the live
    # blocks can be polled as fast as the link allows.
    slow: bool = False

    @property
    def address(self) -> int:
        return address(self.page, self.offset)


SLOW_REFRESH = 10.0  # seconds between reads of slow blocks

BLOCKS: tuple[Block, ...] = (
    Block("status", 3, 0, 7),
    Block("panel_lock", 3, 38, 1),
    Block("basic", 4, 0, 66),
    Block("ecu", 5, 0, 16, slow=True),
    Block("aux_senders", 5, 48, 8, slow=True),
    Block("derived", 6, 0, 48),
    Block("accumulated", 7, 0, 36, slow=True),
    Block("alarms", 154, 0, 21),
    Block("virtual_outputs", 191, 0, 18),
    Block("remote_control", 193, 0, REMOTE_CONTROL_COUNT),
)

IDENTITY_ADDRESS = address(24, 0)
IDENTITY_LENGTH = 32

# --------------------------------------------------------------------------- #
# Sensor definitions
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class SensorDef:
    """Definition of a numeric / enum sensor backed by GenComm register(s)."""

    key: str
    name: str
    page: int
    offset: int
    size: int = 1
    signed: bool = False
    scale: float = 1
    unit: str | None = None
    device_class: str | None = None
    state_class: str | None = "measurement"
    precision: int | None = None
    enabled: bool = True
    options: dict[int, str] | None = None
    diagnostic: bool = False
    # "under measurable range" means ~0 for pressure senders (engine stopped)
    under_range_zero: bool = False

    @property
    def address(self) -> int:
        return address(self.page, self.offset)


def _s(key: str, name: str, page: int, offset: int, **kw: Any) -> SensorDef:
    return SensorDef(key, name, page, offset, **kw)


def _three_phase(
    prefix: str,
    label: str,
    page: int,
    offset: int,
    *,
    unit: str,
    device_class: str | None,
    scale: float = 0.1,
    signed: bool = False,
    precision: int | None = 1,
    names: tuple[str, str, str] = ("L1", "L2", "L3"),
    enabled: bool = True,
) -> list[SensorDef]:
    """Three consecutive 32 bit registers (one per phase)."""
    return [
        _s(
            f"{prefix}_{i + 1}",
            f"{label} {names[i]}",
            page,
            offset + 2 * i,
            size=2,
            signed=signed,
            scale=scale,
            unit=unit,
            device_class=device_class,
            precision=precision,
            enabled=enabled,
        )
        for i in range(3)
    ]


_LN = ("L1-N", "L2-N", "L3-N")
_LL = ("L1-L2", "L2-L3", "L3-L1")


def _build_sensors() -> tuple[SensorDef, ...]:
    out: list[SensorDef] = []

    # ---- Page 3: status ---------------------------------------------------
    out.append(
        _s(
            "control_mode",
            "Control mode",
            3,
            4,
            state_class=None,
            device_class="enum",
            options=CONTROL_MODES,
        )
    )

    # ---- Page 4: basic instrumentation -----------------------------------
    out += [
        _s("oil_pressure", "Oil pressure", 4, 0, unit="kPa", device_class="pressure", precision=0, under_range_zero=True),
        _s("coolant_temperature", "Coolant temperature", 4, 1, signed=True, unit="°C", device_class="temperature", precision=0),
        _s("oil_temperature", "Oil temperature", 4, 2, signed=True, unit="°C", device_class="temperature", precision=0),
        _s("fuel_level", "Fuel level", 4, 3, unit="%", precision=0, under_range_zero=True),
        _s("charge_alternator_voltage", "Charge alternator voltage", 4, 4, scale=0.1, unit="V", device_class="voltage", precision=1),
        _s("battery_voltage", "Engine battery voltage", 4, 5, scale=0.1, unit="V", device_class="voltage", precision=1),
        _s("engine_speed", "Engine speed", 4, 6, unit="rpm", precision=0),
        _s("generator_frequency", "Generator frequency", 4, 7, scale=0.1, unit="Hz", device_class="frequency", precision=1),
    ]
    out += _three_phase("generator_voltage_ln", "Generator voltage", 4, 8, unit="V", device_class="voltage", names=_LN)
    out += _three_phase("generator_voltage_ll", "Generator voltage", 4, 14, unit="V", device_class="voltage", names=_LL)
    out += _three_phase("generator_current", "Generator current", 4, 20, unit="A", device_class="current")
    out.append(_s("generator_earth_current", "Generator earth current", 4, 26, size=2, scale=0.1, unit="A", device_class="current", precision=1, enabled=False))
    out += _three_phase("generator_watts", "Generator power", 4, 28, unit="W", device_class="power", scale=1, signed=True, precision=0)
    out.append(_s("generator_phase_rotation", "Generator phase rotation", 4, 49, state_class=None, device_class="enum", options=PHASE_ROTATION, enabled=False, diagnostic=True))

    out.append(_s("mains_frequency", "Mains frequency", 4, 35, scale=0.1, unit="Hz", device_class="frequency", precision=1))
    out += _three_phase("mains_voltage_ln", "Mains voltage", 4, 36, unit="V", device_class="voltage", names=_LN)
    out += _three_phase("mains_voltage_ll", "Mains voltage", 4, 42, unit="V", device_class="voltage", names=_LL)
    out.append(_s("mains_phase_rotation", "Mains phase rotation", 4, 50, state_class=None, device_class="enum", options=PHASE_ROTATION, enabled=False, diagnostic=True))
    out += _three_phase("mains_current", "Mains current", 4, 52, unit="A", device_class="current")
    out.append(_s("mains_earth_current", "Mains earth current", 4, 58, size=2, scale=0.1, unit="A", device_class="current", precision=1, enabled=False))
    out += _three_phase("mains_watts", "Mains power", 4, 60, unit="W", device_class="power", scale=1, signed=True, precision=0)

    # ---- Page 5: extended instrumentation (ECU / CAN) --------------------
    out += [
        _s("coolant_pressure", "Coolant pressure", 5, 0, unit="kPa", device_class="pressure", precision=0, enabled=False, under_range_zero=True),
        _s("fuel_pressure", "Fuel pressure", 5, 2, unit="kPa", device_class="pressure", precision=0, enabled=False, under_range_zero=True),
        _s("turbo_pressure", "Turbo pressure", 5, 4, unit="kPa", device_class="pressure", precision=0, enabled=False, under_range_zero=True),
        _s("inlet_manifold_temperature", "Inlet manifold temperature", 5, 6, signed=True, unit="°C", device_class="temperature", precision=0, enabled=False),
        _s("exhaust_temperature", "Exhaust temperature", 5, 8, signed=True, unit="°C", device_class="temperature", precision=0, enabled=False),
        _s("fuel_consumption", "Fuel consumption", 5, 10, size=2, scale=0.01, unit="L/h", precision=2),
        _s("atmospheric_pressure", "Atmospheric pressure", 5, 14, unit="kPa", device_class="pressure", precision=0, enabled=False, under_range_zero=True),
        _s("fuel_temperature", "Fuel temperature", 5, 15, signed=True, unit="°C", device_class="temperature", precision=0, enabled=False),
    ]

    # ---- Page 6: derived instrumentation ---------------------------------
    out += [
        _s("generator_total_watts", "Generator total power", 6, 0, size=2, signed=True, unit="W", device_class="power", precision=0),
    ]
    out += _three_phase("generator_va", "Generator apparent power", 6, 2, unit="VA", device_class="apparent_power", scale=1, precision=0, enabled=False)
    out += [
        _s("generator_total_va", "Generator total apparent power", 6, 8, size=2, unit="VA", device_class="apparent_power", precision=0),
    ]
    out += _three_phase("generator_var", "Generator reactive power", 6, 10, unit="var", device_class="reactive_power", scale=1, signed=True, precision=0, enabled=False)
    out += [
        _s("generator_total_var", "Generator total reactive power", 6, 16, size=2, signed=True, unit="var", device_class="reactive_power", precision=0),
        _s("generator_pf_1", "Generator power factor L1", 6, 18, signed=True, scale=0.01, device_class="power_factor", precision=2, enabled=False),
        _s("generator_pf_2", "Generator power factor L2", 6, 19, signed=True, scale=0.01, device_class="power_factor", precision=2, enabled=False),
        _s("generator_pf_3", "Generator power factor L3", 6, 20, signed=True, scale=0.01, device_class="power_factor", precision=2, enabled=False),
        _s("generator_pf", "Generator power factor", 6, 21, signed=True, scale=0.01, device_class="power_factor", precision=2),
        _s("generator_load_percent", "Generator load", 6, 22, signed=True, scale=0.1, unit="%", precision=1),
        _s("generator_var_percent", "Generator reactive load", 6, 23, signed=True, scale=0.1, unit="%", precision=1, enabled=False),
        _s("mains_total_watts", "Mains total power", 6, 24, size=2, signed=True, unit="W", device_class="power", precision=0),
    ]
    out += _three_phase("mains_va", "Mains apparent power", 6, 26, unit="VA", device_class="apparent_power", scale=1, precision=0, enabled=False)
    out += [
        _s("mains_total_va", "Mains total apparent power", 6, 32, size=2, unit="VA", device_class="apparent_power", precision=0),
    ]
    out += _three_phase("mains_var", "Mains reactive power", 6, 34, unit="var", device_class="reactive_power", scale=1, signed=True, precision=0, enabled=False)
    out += [
        _s("mains_total_var", "Mains total reactive power", 6, 40, size=2, signed=True, unit="var", device_class="reactive_power", precision=0),
        _s("mains_pf", "Mains power factor", 6, 45, signed=True, scale=0.01, device_class="power_factor", precision=2),
    ]

    # ---- Page 7: accumulated instrumentation -----------------------------
    out += [
        _s("time_to_maintenance", "Time to next maintenance", 7, 2, size=2, signed=True, scale=1 / 3600, unit="h", device_class="duration", precision=1),
        _s("engine_run_time", "Engine run time", 7, 6, size=2, scale=1 / 3600, unit="h", device_class="duration", state_class="total_increasing", precision=1),
        _s("generator_energy", "Generator energy", 7, 8, size=2, scale=0.1, unit="kWh", device_class="energy", state_class="total_increasing", precision=1),
        _s("generator_energy_negative", "Generator energy (negative)", 7, 10, size=2, scale=0.1, unit="kWh", device_class="energy", state_class="total_increasing", precision=1, enabled=False),
        _s("generator_kvah", "Generator apparent energy", 7, 12, size=2, scale=0.1, unit="kVAh", state_class="total_increasing", precision=1, enabled=False),
        _s("generator_kvarh", "Generator reactive energy", 7, 14, size=2, scale=0.1, unit="kvarh", state_class="total_increasing", precision=1, enabled=False),
        _s("engine_starts", "Engine starts", 7, 16, size=2, state_class="total_increasing", precision=0),
        _s("mains_energy", "Mains energy", 7, 18, size=2, scale=0.1, unit="kWh", device_class="energy", state_class="total_increasing", precision=1),
        _s("mains_energy_negative", "Mains energy (negative)", 7, 20, size=2, scale=0.1, unit="kWh", device_class="energy", state_class="total_increasing", precision=1, enabled=False),
        _s("fuel_used", "Fuel used", 7, 34, size=2, unit="L", device_class="volume", state_class="total_increasing", precision=0),
    ]
    return tuple(out)


SENSORS: tuple[SensorDef, ...] = _build_sensors()

# Auxiliary senders (page 5): category register then signed value register
AUX_SENDER_COUNT = 4
AUX_ZERO_CATEGORIES = frozenset({1, 3})  # pressure, level: "under range" means ~0
AUX_CATEGORIES: dict[int, tuple[str, str | None]] = {
    1: ("kPa", "pressure"),
    2: ("°C", "temperature"),
    3: ("%", None),
}

# --------------------------------------------------------------------------- #
# Flags (binary sensors)
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class FlagDef:
    key: str
    name: str
    page: int
    offset: int
    bit: int  # 0 based shift
    device_class: str | None = None
    enabled: bool = True
    diagnostic: bool = False

    @property
    def address(self) -> int:
        return address(self.page, self.offset)


# Page 3 register 6 (bits are documented as n/16, so shift = n - 1)
FLAGS: tuple[FlagDef, ...] = (
    FlagDef("shutdown_alarm", "Shutdown alarm", 3, 6, 12, "problem"),
    FlagDef("electrical_trip_alarm", "Electrical trip alarm", 3, 6, 11, "problem"),
    FlagDef("warning_alarm", "Warning alarm", 3, 6, 10, "problem"),
    FlagDef("controlled_shutdown_alarm", "Controlled shutdown alarm", 3, 6, 6, "problem"),
    FlagDef("control_unit_failure", "Control unit failure", 3, 6, 13, "problem", diagnostic=True),
    FlagDef("control_unit_not_configured", "Control unit not configured", 3, 6, 15, "problem", diagnostic=True),
    FlagDef("telemetry_alarm", "Telemetry alarm", 3, 6, 9, "problem", enabled=False, diagnostic=True),
    # Page 3 register 38
    FlagDef("panel_locked_external", "External panel lock", 3, 38, 15, None, enabled=False, diagnostic=True),
    FlagDef("panel_locked_stop", "Stop and panel lock", 3, 38, 14, None, enabled=False, diagnostic=True),
    FlagDef("panel_locked_telemetry", "Telemetry panel lock", 3, 38, 12, None, enabled=False, diagnostic=True),
)

# Flags used by switches
FLAG_USER_CONTROLS_LOCKED = FlagDef("user_controls_locked", "User controls locked", 3, 38, 13, enabled=False, diagnostic=True)
FLAG_TELEMETRY_START = FlagDef("telemetry_start", "Telemetry start in auto", 3, 38, 11, enabled=False, diagnostic=True)

# Key of the control mode sensor (replaced by the select entity when control is enabled)
MODE_SENSOR_KEY = "control_mode"

# --------------------------------------------------------------------------- #
# Named alarms (page 154, 72xx/73xx/74xx MKII family table)
# --------------------------------------------------------------------------- #

ALARMS_PAGE = 154
ALARM_NAMES: tuple[str, ...] = (
    # reg 1
    "Emergency stop", "Low oil pressure", "High coolant temperature", "Low coolant temperature",
    # reg 2
    "Under speed", "Over speed", "Generator under frequency", "Generator over frequency",
    # reg 3
    "Generator low voltage", "Generator high voltage", "Battery low voltage", "Battery high voltage",
    # reg 4
    "Charge alternator failure", "Fail to start", "Fail to stop", "Generator fail to close",
    # reg 5
    "Mains fail to close", "Oil pressure sender fault", "Loss of magnetic pick up", "Magnetic pick up open circuit",
    # reg 6
    "Generator high current", "Calibration lost", "Low fuel level", "CAN ECU warning",
    # reg 7
    "CAN ECU shutdown", "CAN ECU data fail", "Low oil level switch", "High temperature switch",
    # reg 8
    "Low fuel level switch", "Expansion unit watchdog", "kW overload", "Negative phase sequence current",
    # reg 9
    "Earth fault trip", "Generator phase rotation", "Auto voltage sense fail", "Maintenance alarm",
    # reg 10
    "Loading frequency", "Loading voltage", "Fuel usage running", "Fuel usage stopped",
    # reg 11
    "Protections disabled", "Protections blocked", "Generator short circuit", "Mains high current",
    # reg 12
    "Mains earth fault", "Mains short circuit", "ECU protect", "ECU malfunction",
    # reg 13
    "ECU information", "ECU shutdown", "ECU warning", "ECU electrical trip",
    # reg 14
    "ECU after treatment", "ECU water in fuel", "Generator reverse power", "Generator positive VAr",
    # reg 15
    "Generator negative VAr", "LCD heater low voltage", "LCD heater high voltage", "DEF level low",
    # reg 16
    "SCR inducement", "MSC old version", "MSC ID alarm", "MSC failure",
    # reg 17
    "MSC priority error", "Fuel sender open circuit", "Over speed runaway", "Over frequency runaway",
    # reg 18
    "Coolant sensor open circuit", "Remote display link lost", "Fuel tank bund level", "Charge air temperature",
    # reg 19
    "Fuel level high", "Generator breaker failed to open", "Mains breaker failed to open", "Fail to synchronise",
    # reg 20
    "AVR data fail", "AVR DM1 red stop lamp", "Escape mode", "Coolant high temperature electrical trip",
)

ALARM_CONDITIONS: dict[int, str] = {
    0: "disabled",
    1: "not_active",
    2: "warning",
    3: "shutdown",
    4: "electrical_trip",
    5: "controlled_shutdown",
    8: "inactive",
    9: "inactive",
    10: "active",
}
# Condition codes that mean "alarm is raised"
ALARM_ACTIVE_CODES = frozenset({2, 3, 4, 5, 10})
ALARM_UNIMPLEMENTED = 15


def alarm_location(index: int) -> tuple[int, int]:
    """Return (register address, nibble shift) of named alarm ``index`` (0 based)."""
    return address(ALARMS_PAGE, 1 + index // 4), 12 - 4 * (index % 4)


def decode_alarm(regs: dict[int, int], index: int) -> int | None:
    """Alarm condition code of named alarm ``index``; None if unimplemented."""
    count = regs.get(address(ALARMS_PAGE, 0))
    if count is not None and index >= count:
        return None
    addr, shift = alarm_location(index)
    cond = decode_nibble(regs, addr, shift)
    if cond is None or cond == ALARM_UNIMPLEMENTED:
        return None
    return cond


# --------------------------------------------------------------------------- #
# Virtual outputs (page 191)
# --------------------------------------------------------------------------- #

VIRTUAL_OUTPUT_COUNT = 18
VIRTUAL_OUTPUT_ADDRESS = address(191, 0)

# --------------------------------------------------------------------------- #
# Engine running (derived)
# --------------------------------------------------------------------------- #

# No dedicated "running" register exists for this module family, so it is
# derived: engine speed above the cranking range, or, if the speed input is
# unavailable, generator frequency.
RUNNING_MIN_RPM = 500
RUNNING_MIN_HZ = 20.0


def decode_running(speed: float | None, frequency: float | None) -> bool | None:
    """True when the engine is running, None if neither input is available."""
    if speed is not None:
        return speed >= RUNNING_MIN_RPM
    if frequency is not None:
        return frequency >= RUNNING_MIN_HZ
    return None


# --------------------------------------------------------------------------- #
# Whole-poll decoding
# --------------------------------------------------------------------------- #


def decode_all(regs: dict[int, int]) -> dict[str, Any]:
    """Decode every known value from the registers read in one poll."""
    data: dict[str, Any] = {}
    # Keys of entities the controller implements (even if they have no usable
    # value right now). Platforms create entities from this, not from the value.
    implemented: set[str] = set()

    data["manufacturer_code"] = decode_value(regs, address(3, 0))
    data["model_number"] = decode_value(regs, address(3, 1))
    data["serial_number"] = decode_value(regs, address(3, 2), size=2)

    for sensor in SENSORS:
        data[sensor.key] = decode_value(
            regs,
            sensor.address,
            sensor.size,
            sensor.signed,
            sensor.scale,
            sensor.under_range_zero,
        )
        if is_implemented(regs, sensor.address, sensor.size, sensor.signed):
            implemented.add(sensor.key)

    data["engine_running"] = decode_running(
        data.get("engine_speed"), data.get("generator_frequency")
    )

    for flag in (*FLAGS, FLAG_USER_CONTROLS_LOCKED, FLAG_TELEMETRY_START):
        data[flag.key] = decode_flag(regs, flag.address, flag.bit)

    for i in range(AUX_SENDER_COUNT):
        base = address(5, 48 + 2 * i)
        category = decode_value(regs, base)
        data[f"aux_sender_{i + 1}_category"] = category
        data[f"aux_sender_{i + 1}"] = decode_value(
            regs, base + 1, signed=True, under_range_zero=category in AUX_ZERO_CATEGORIES
        )
        if is_implemented(regs, base + 1, signed=True):
            implemented.add(f"aux_sender_{i + 1}")

    active: list[str] = []
    for index, name in enumerate(ALARM_NAMES):
        cond = decode_alarm(regs, index)
        data[f"alarm_{index}"] = cond
        if cond in ALARM_ACTIVE_CODES:
            active.append(name)
    data["active_alarms"] = active
    data["active_alarm_count"] = len(active)

    for n in range(VIRTUAL_OUTPUT_COUNT):
        raw = regs.get(VIRTUAL_OUTPUT_ADDRESS + n)
        data[f"virtual_output_{n + 1}"] = None if raw is None or raw > 1 else bool(raw)

    for n in range(REMOTE_CONTROL_COUNT):
        raw = regs.get(REMOTE_CONTROL_ADDRESS + n)
        data[f"remote_control_{n + 1}"] = None if raw is None or raw > 1 else bool(raw)

    for key, value in list(data.items()):
        if value is not None and key.startswith(
            ("alarm_", "virtual_output_", "remote_control_")
        ):
            implemented.add(key)
    for flag in (*FLAGS, FLAG_USER_CONTROLS_LOCKED, FLAG_TELEMETRY_START):
        if data[flag.key] is not None:
            implemented.add(flag.key)
    data["implemented"] = implemented
    return data


# --------------------------------------------------------------------------- #
# Entity catalog (used by the reconfigure flow)
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class CatalogItem:
    """An entity that can be created on demand."""

    key: str
    name: str
    group: str


def catalog(control_enabled: bool) -> list[CatalogItem]:
    """Every optional entity the integration can create.

    ``key`` is the key in the decoded data, which is also what the platforms
    check when deciding whether to create an entity.  With control enabled the
    mode, lock and telemetry-start state are a select / switches instead of
    sensors, so they are listed under those groups.
    """
    items: list[CatalogItem] = []
    for sensor in SENSORS:
        if sensor.key == MODE_SENSOR_KEY and control_enabled:
            items.append(CatalogItem(sensor.key, "Operating mode", "Select"))
        else:
            items.append(CatalogItem(sensor.key, sensor.name, "Sensor"))
    for i in range(1, AUX_SENDER_COUNT + 1):
        items.append(CatalogItem(f"aux_sender_{i}", f"Auxiliary sender {i}", "Sensor"))

    for flag in FLAGS:
        items.append(CatalogItem(flag.key, flag.name, "Status flag"))
    if control_enabled:
        items.append(CatalogItem(FLAG_USER_CONTROLS_LOCKED.key, "Lock user controls", "Switch"))
        items.append(CatalogItem(FLAG_TELEMETRY_START.key, "Telemetry start in auto", "Switch"))
        for n in range(1, REMOTE_CONTROL_COUNT + 1):
            items.append(CatalogItem(f"remote_control_{n}", f"Remote control {n}", "Switch"))
    else:
        items.append(CatalogItem(FLAG_USER_CONTROLS_LOCKED.key, FLAG_USER_CONTROLS_LOCKED.name, "Status flag"))
        items.append(CatalogItem(FLAG_TELEMETRY_START.key, FLAG_TELEMETRY_START.name, "Status flag"))

    for index, name in enumerate(ALARM_NAMES):
        items.append(CatalogItem(f"alarm_{index}", name, "Alarm"))
    for n in range(1, VIRTUAL_OUTPUT_COUNT + 1):
        items.append(CatalogItem(f"virtual_output_{n}", f"Virtual output {n}", "Virtual output"))
    return items


def missing_items(
    data: dict[str, Any], selected: set[str], control_enabled: bool
) -> list[CatalogItem]:
    """Entities with no value from the controller (so not created), plus any
    already chosen for manual creation so they can be un-chosen."""
    implemented = data.get("implemented", set())
    return [
        item
        for item in catalog(control_enabled)
        if item.key in selected or item.key not in implemented
    ]
