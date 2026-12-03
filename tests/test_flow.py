"""Settings / manual entity picker steps and manual_keys (needs homeassistant)."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace

import pytest

pytest.importorskip("homeassistant")

from custom_components.dse_gencomm import manual_keys  # noqa: E402
from custom_components.dse_gencomm.config_flow import (  # noqa: E402
    _entity_options,
    _SettingsSteps,
)
from custom_components.dse_gencomm.const import (  # noqa: E402
    CONF_ALLOW_CONTROL,
    CONF_MANUAL_CREATE,
    CONF_MANUAL_ENTITIES,
    CONF_SCAN_INTERVAL,
)
from custom_components.dse_gencomm import gencomm as gc  # noqa: E402


def entry(data=None, options=None, polled=None):
    runtime = SimpleNamespace(data=polled) if polled is not None else None
    return SimpleNamespace(data=data or {}, options=options or {}, runtime_data=runtime)


def test_manual_keys_only_when_switch_on():
    chosen = ["oil_pressure", "alarm_1"]
    assert manual_keys(entry(options={CONF_MANUAL_ENTITIES: chosen})) == set()
    assert manual_keys(
        entry(options={CONF_MANUAL_CREATE: True, CONF_MANUAL_ENTITIES: chosen})
    ) == set(chosen)


def test_entity_options_list_only_missing():
    polled = gc.decode_all({gc.address(4, 5): 126})  # only battery voltage present
    opts = _entity_options(entry(polled=polled), False, set())
    values = {o["value"] for o in opts}
    assert "battery_voltage" not in values
    assert "oil_pressure" in values
    assert "alarm_1" in values
    assert any(o["label"] == "Alarm: Low oil pressure" for o in opts)


def test_entity_options_when_not_loaded_lists_everything():
    opts = _entity_options(entry(), False, set())
    assert len(opts) == len(gc.catalog(False))


class Stub(_SettingsSteps):
    def __init__(self, e):
        self._e = e
        self.finished = None
        self.form = None

    def _entry(self):
        return self._e

    async def _async_finish(self, settings):
        self.finished = settings
        return "finished"

    def async_show_form(self, **kw):
        self.form = kw
        return "form"


def test_switch_off_skips_picker():
    flow = Stub(entry(polled={}))
    result = asyncio.run(
        flow.async_step_settings(
            {CONF_SCAN_INTERVAL: 0.5, CONF_ALLOW_CONTROL: False, CONF_MANUAL_CREATE: False}
        )
    )
    assert result == "finished"
    assert flow.finished[CONF_SCAN_INTERVAL] == 0.5


def test_switch_on_shows_picker_then_saves_choice():
    flow = Stub(entry(polled=gc.decode_all({})))
    result = asyncio.run(
        flow.async_step_settings(
            {CONF_SCAN_INTERVAL: 1.0, CONF_ALLOW_CONTROL: False, CONF_MANUAL_CREATE: True}
        )
    )
    assert result == "form" and flow.form["step_id"] == "entities"
    assert int(flow.form["description_placeholders"]["count"]) > 100
    result = asyncio.run(flow.async_step_entities({CONF_MANUAL_ENTITIES: ["oil_pressure"]}))
    assert result == "finished"
    assert flow.finished[CONF_MANUAL_ENTITIES] == ["oil_pressure"]
    assert flow.finished[CONF_MANUAL_CREATE] is True


def test_picker_with_nothing_missing_still_submits():
    full = {"implemented": {i.key for i in gc.catalog(False)}}
    flow = Stub(entry(polled=full))
    asyncio.run(
        flow.async_step_settings(
            {CONF_SCAN_INTERVAL: 1.0, CONF_ALLOW_CONTROL: False, CONF_MANUAL_CREATE: True}
        )
    )
    assert flow.form["description_placeholders"]["count"] == "0"
    assert asyncio.run(flow.async_step_entities({})) == "finished"
    assert flow.finished[CONF_MANUAL_ENTITIES] == []
