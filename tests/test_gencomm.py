"""Tests for the pure GenComm protocol layer (no Home Assistant needed)."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

_PATH = Path(__file__).parent.parent / "custom_components" / "dse_gencomm" / "gencomm.py"
_spec = importlib.util.spec_from_file_location("gencomm", _PATH)
gc = importlib.util.module_from_spec(_spec)
import sys

sys.modules["gencomm"] = gc  # dataclasses needs the module registered
_spec.loader.exec_module(gc)


def test_address():
    assert gc.address(4, 5) == 1029  # battery volts, from DSE 056-078
    assert gc.address(3, 0) == 768
    assert gc.address(16, 8) == 0x1008 == 4104
    assert gc.address(193, 0) == 0xC100 == 49408


def test_control_payload_matches_dse_table():
    assert gc.control_payload(0) == [35700, 29835]  # stop
    assert gc.control_payload(1) == [35701, 29834]  # auto
    assert gc.control_payload(5) == [35705, 29830]  # start engine
    assert gc.control_payload(34) == [35734, 29801]  # reset alarms
    assert gc.control_payload(80) == [35780, 29755]  # lamp test
    assert gc.control_payload(95) == [35795, 29740]
    for fn in (0, 7, 50, 95):
        key, comp = gc.control_payload(fn)
        assert key + comp == 65535


def test_mode_functions():
    assert gc.MODE_FUNCTIONS["off"] == 76
    assert gc.control_payload(gc.MODE_FUNCTIONS["off"]) == [35776, 29759]


def test_decode_16bit():
    regs = {10: 124, 11: 0xFFFF, 12: 0xFFF8, 13: 0xFFF7}
    assert gc.decode_value(regs, 10, scale=0.1) == 12.4
    assert gc.decode_value(regs, 11) is None  # unimplemented
    assert gc.decode_value(regs, 12) is None  # reserved sentinel
    assert gc.decode_value(regs, 13) == 0xFFF7
    assert gc.decode_value(regs, 99) is None  # missing


def test_decode_16bit_signed():
    regs = {0: 0xFFFF, 1: 0x7FFF, 2: 0x7FFC, 3: 65, 4: 0xFFCE}
    assert gc.decode_value(regs, 0, signed=True) == -1
    assert gc.decode_value(regs, 1, signed=True) is None
    assert gc.decode_value(regs, 2, signed=True) is None  # transducer fault
    assert gc.decode_value(regs, 3, signed=True) == 65
    assert gc.decode_value(regs, 4, signed=True) == -50


def test_decode_32bit():
    # 230.1 V stored as 2301 -> hi 0, lo 2301
    regs = {0: 0, 1: 2301, 2: 1, 3: 0, 4: 0xFFFF, 5: 0xFFFF, 6: 0xFFFF, 7: 0xFFFE}
    assert gc.decode_value(regs, 0, size=2, scale=0.1) == 230.1
    assert gc.decode_value(regs, 2, size=2) == 65536  # hi register is x65536
    assert gc.decode_value(regs, 4, size=2) is None
    assert gc.decode_value(regs, 6, size=2) is None  # over range


def test_decode_32bit_signed():
    regs = {0: 0xFFFF, 1: 0xFC18, 2: 0x7FFF, 3: 0xFFFF, 4: 0x0000, 5: 0x2710}
    assert gc.decode_value(regs, 0, size=2, signed=True) == -1000
    assert gc.decode_value(regs, 2, size=2, signed=True) is None
    assert gc.decode_value(regs, 4, size=2, signed=True) == 10000


def test_flag_bits_are_msb_first():
    # 16/16 is the MSB; 1/16 the LSB
    assert gc.decode_flag({0: 0x8000}, 0, 15) is True
    assert gc.decode_flag({0: 0x0001}, 0, 0) is True
    assert gc.decode_flag({0: 0x0001}, 0, 15) is False
    assert gc.decode_flag({0: 0xFFFF}, 0, 3) is None


def test_overall_status_flags_from_dse_alarms_presentation():
    # Page 3 reg 6: bit 13/16 shutdown, 12/16 trip, 11/16 warning
    reg = 1 << 12  # shutdown (13/16)
    regs = {gc.address(3, 6): reg}
    got = {f.key: gc.decode_flag(regs, f.address, f.bit) for f in gc.FLAGS if f.offset == 6}
    assert got["shutdown_alarm"] is True
    assert got["electrical_trip_alarm"] is False
    assert got["warning_alarm"] is False
    regs = {gc.address(3, 6): 1 << 10}
    assert gc.decode_flag(regs, gc.address(3, 6), 10) is True  # warning (11/16)


def test_alarm_nibbles_dse_example():
    # DSE 056-076 example 0001 1111 0010 0011 (nibbles from MSB)
    reg = 0b0001111100100011
    base = gc.address(154, 1)
    regs = {gc.address(154, 0): 30, base: reg}
    assert gc.decode_alarm(regs, 0) == 1  # Emergency stop: no alarm
    assert gc.decode_alarm(regs, 1) is None  # 15 -> unimplemented
    assert gc.decode_alarm(regs, 2) == 2  # warning
    assert gc.decode_alarm(regs, 3) == 3  # shutdown
    # (value >> 4) & 15 == 2 for second set from the right, as in the DSE slides
    assert (reg >> 4) & 15 == 2


def test_alarm_layout():
    assert gc.alarm_location(0) == (gc.address(154, 1), 12)
    assert gc.alarm_location(3) == (gc.address(154, 1), 0)
    assert gc.alarm_location(4) == (gc.address(154, 2), 12)
    assert len(gc.ALARM_NAMES) == 80  # registers 1..20, four alarms each
    assert gc.ALARM_NAMES[0] == "Emergency stop"
    assert gc.ALARM_NAMES[1] == "Low oil pressure"
    assert gc.ALARM_NAMES[13] == "Fail to start"


def test_alarm_count_limits_implemented_alarms():
    regs = {gc.address(154, 0): 4, gc.address(154, 1): 0x1111, gc.address(154, 2): 0x1111}
    assert gc.decode_alarm(regs, 3) == 1
    assert gc.decode_alarm(regs, 4) is None  # beyond reported count


def test_decode_all_end_to_end():
    regs: dict[int, int] = {}
    regs[gc.address(3, 0)] = 0x1234
    regs[gc.address(3, 1)] = 7420
    regs[gc.address(3, 2)] = 0
    regs[gc.address(3, 3)] = 4321
    regs[gc.address(3, 4)] = 1  # auto
    regs[gc.address(3, 6)] = (1 << 10) | (1 << 12)  # warning + shutdown
    regs[gc.address(4, 5)] = 126  # battery 12.6 V
    regs[gc.address(4, 6)] = 1500
    regs[gc.address(4, 7)] = 500  # 50.0 Hz
    regs[gc.address(4, 8)] = 0
    regs[gc.address(4, 9)] = 2305
    regs[gc.address(4, 28)] = 0xFFFF
    regs[gc.address(4, 29)] = 0xFC18  # -1000 W
    regs[gc.address(7, 6)] = 0
    regs[gc.address(7, 7)] = 7200  # 2 h
    regs[gc.address(154, 0)] = 30
    regs[gc.address(154, 1)] = 0x1321  # alarms 0..3: 1,3,2,1
    regs[gc.address(191, 0)] = 0
    regs[gc.address(191, 2)] = 1
    regs[gc.address(193, 0)] = 1
    regs[gc.address(193, 1)] = 0

    d = gc.decode_all(regs)
    assert d["model_number"] == 7420
    assert d["serial_number"] == 4321
    assert d["control_mode"] == 1
    assert d["battery_voltage"] == 12.6
    assert d["engine_speed"] == 1500
    assert d["generator_frequency"] == 50.0
    assert d["generator_voltage_ln_1"] == 230.5
    assert d["generator_watts_1"] == -1000
    assert d["engine_run_time"] == 2.0
    assert d["shutdown_alarm"] is True and d["warning_alarm"] is True
    assert d["electrical_trip_alarm"] is False
    assert d["alarm_1"] == 3 and d["alarm_2"] == 2
    assert d["active_alarms"] == ["Low oil pressure", "High coolant temperature"]
    assert d["active_alarm_count"] == 2
    assert d["virtual_output_3"] is True and d["virtual_output_1"] is False
    assert d["remote_control_1"] is True and d["remote_control_2"] is False
    assert d["remote_control_3"] is None  # not read
    assert d["mains_frequency"] is None  # not read -> unavailable


def test_decode_string():
    assert gc.decode_string([ord(c) for c in "Site 1  "] + [0x20] * 4) == "Site 1"
    assert gc.decode_string([0xFFFF] * 4) == ""


def test_sensor_definitions_sane():
    keys = [s.key for s in gc.SENSORS]
    assert len(keys) == len(set(keys)), "duplicate sensor keys"
    blocks = {b.name: b for b in gc.BLOCKS}

    def covered(addr: int, size: int) -> bool:
        return any(b.address <= addr and addr + size <= b.address + b.count for b in gc.BLOCKS)

    for s in gc.SENSORS:
        assert covered(s.address, s.size), f"{s.key} not inside any polled block"
        assert s.page == 3 or s.page in (4, 5, 6, 7)
        if s.size == 2:
            assert s.offset % 2 == 0, f"{s.key}: 32 bit register must be even aligned"
    for f in gc.FLAGS:
        assert covered(f.address, 1), f.key
    assert all(b.count <= 125 for b in blocks.values())
    assert blocks["alarms"].count >= 1 + len(gc.ALARM_NAMES) // 4


def test_slow_blocks_are_not_live_data():
    slow = {b.name for b in gc.BLOCKS if b.slow}
    assert slow == {"ecu", "aux_senders", "accumulated"}
    # alarms, status and instrumentation must be polled every cycle
    for name in ("status", "basic", "derived", "alarms"):
        assert name not in slow


def test_lock_flags_have_no_inverted_device_class():
    # HA's "lock" device class means on == unlocked, the opposite of these flags
    for f in gc.FLAGS:
        assert f.device_class != "lock"


def test_running_derivation():
    assert gc.decode_running(1500, 50.0) is True
    assert gc.decode_running(0, 0.0) is False
    assert gc.decode_running(150, 10.0) is False  # cranking, not running
    assert gc.decode_running(None, 50.0) is True  # falls back to frequency
    assert gc.decode_running(None, 0.0) is False
    assert gc.decode_running(None, None) is None


def test_running_in_decode_all():
    regs = {gc.address(4, 6): 1500}
    assert gc.decode_all(regs)["engine_running"] is True
    regs = {gc.address(4, 6): 0}
    assert gc.decode_all(regs)["engine_running"] is False
    assert gc.decode_all({})["engine_running"] is None


def test_catalog_keys_unique_and_decoded():
    for control in (False, True):
        items = gc.catalog(control)
        keys = [i.key for i in items]
        assert len(keys) == len(set(keys))
        decoded = gc.decode_all({})
        for item in items:
            assert item.key in decoded, f"{item.key} is not produced by decode_all"


def test_catalog_respects_control_mode():
    off = {i.key: i.group for i in gc.catalog(False)}
    on = {i.key: i.group for i in gc.catalog(True)}
    assert off["control_mode"] == "Sensor" and on["control_mode"] == "Select"
    assert off["user_controls_locked"] == "Status flag" and on["user_controls_locked"] == "Switch"
    assert "remote_control_1" not in off and on["remote_control_1"] == "Switch"


def test_missing_items():
    data = {"implemented": {"oil_pressure"}}
    keys = {i.key for i in gc.missing_items(data, set(), False)}
    assert "oil_pressure" not in keys  # implemented -> already added
    assert "coolant_temperature" in keys  # not implemented -> offered
    # already-chosen keys stay listed so they can be un-chosen
    assert "oil_pressure" in {i.key for i in gc.missing_items(data, {"oil_pressure"}, False)}
    # nothing decoded yet -> everything offered
    assert len(gc.missing_items({}, set(), False)) == len(gc.catalog(False))


def test_under_range_pressure_is_zero_when_enabled():
    regs = {0: 0xFFFD, 1: 0x7FFD, 2: 0xFFFF, 3: 0xFFFC, 4: 0xFFFF, 5: 0xFFFF}
    assert gc.decode_value(regs, 0) is None  # default: sentinel -> unavailable
    assert gc.decode_value(regs, 0, under_range_zero=True) == 0
    assert gc.decode_value(regs, 1, signed=True, under_range_zero=True) == 0
    # other sentinels stay unavailable
    assert gc.decode_value(regs, 2, under_range_zero=True) is None  # unimplemented
    assert gc.decode_value(regs, 3, under_range_zero=True) is None  # transducer fault
    assert gc.decode_value(regs, 4, size=2, under_range_zero=True) is None
    assert gc.decode_value({0: 0xFFFF, 1: 0xFFFD}, 0, size=2, under_range_zero=True) == 0


def test_oil_pressure_stopped_engine_is_zero_not_unavailable():
    key = gc.address(4, 0)
    assert gc.decode_all({key: 0xFFFD})["oil_pressure"] == 0
    assert gc.decode_all({key: 350})["oil_pressure"] == 350
    assert gc.decode_all({key: 0xFFFC})["oil_pressure"] is None  # sender fault stays unavailable
    # temperatures are not pressure: under range must NOT become 0
    assert gc.decode_all({gc.address(4, 1): 0x7FFD})["coolant_temperature"] is None
    flagged = {s.key for s in gc.SENSORS if s.under_range_zero}
    assert flagged == {
        "oil_pressure", "coolant_pressure", "fuel_pressure", "turbo_pressure",
        "fuel_level", "atmospheric_pressure",
    }


def test_sensor_with_fault_value_is_still_implemented():
    # Fitted but unusable at the moment (e.g. ECU off while stopped): entity must
    # still be created, it just shows unavailable.
    for sentinel in (0xFFFC, 0xFFFB, 0xFFFE):
        d = gc.decode_all({gc.address(4, 1): 0x7FFC if sentinel == 0xFFFC else 0x7FFB})
        assert d["coolant_temperature"] is None
        assert "coolant_temperature" in d["implemented"]
    d = gc.decode_all({gc.address(4, 0): 0xFFFC})
    assert d["oil_pressure"] is None and "oil_pressure" in d["implemented"]


def test_unimplemented_or_missing_is_not_implemented():
    d = gc.decode_all({gc.address(4, 0): 0xFFFF, gc.address(4, 1): 0x7FFF})
    assert "oil_pressure" not in d["implemented"]
    assert "coolant_temperature" not in d["implemented"]
    assert "mains_frequency" not in d["implemented"]  # register not read at all
    # 32 bit unimplemented
    d = gc.decode_all({gc.address(4, 8): 0xFFFF, gc.address(4, 9): 0xFFFF})
    assert "generator_voltage_ln_1" not in d["implemented"]
    d = gc.decode_all({gc.address(4, 8): 0xFFFF, gc.address(4, 9): 0xFFFC})
    assert "generator_voltage_ln_1" in d["implemented"]  # transducer fault, fitted


def test_flags_alarms_outputs_in_implemented():
    regs = {
        gc.address(3, 6): 0,
        gc.address(154, 0): 30,
        gc.address(154, 1): 0x1FFF,
        gc.address(191, 0): 1,
        gc.address(193, 0): 0,
    }
    imp = gc.decode_all(regs)["implemented"]
    assert {"shutdown_alarm", "alarm_0", "virtual_output_1", "remote_control_1"} <= imp
    assert "alarm_1" not in imp  # unimplemented alarm nibble (15)


def test_fuel_level_and_atmospheric_under_range_zero():
    assert gc.decode_all({gc.address(4, 3): 0xFFFD})["fuel_level"] == 0
    assert gc.decode_all({gc.address(5, 14): 0xFFFD})["atmospheric_pressure"] == 0


def test_aux_sender_under_range_by_category():
    # sender 1 = pressure (1), sender 2 = temperature (2), sender 3 = level (3)
    regs = {
        gc.address(5, 48): 1, gc.address(5, 49): 0x7FFD,
        gc.address(5, 50): 2, gc.address(5, 51): 0x7FFD,
        gc.address(5, 52): 3, gc.address(5, 53): 0x7FFD,
    }
    d = gc.decode_all(regs)
    assert d["aux_sender_1"] == 0  # pressure: under range ~0
    assert d["aux_sender_2"] is None  # temperature: under range is NOT zero
    assert d["aux_sender_3"] == 0  # level
    assert {"aux_sender_1", "aux_sender_2", "aux_sender_3"} <= d["implemented"]
