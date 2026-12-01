"""Coordinator polling logic, with a fake client (needs homeassistant installed)."""

from __future__ import annotations

import asyncio

import pytest

pytest.importorskip("homeassistant")

from homeassistant.helpers.update_coordinator import UpdateFailed  # noqa: E402

from custom_components.dse_gencomm import gencomm as gc  # noqa: E402
from custom_components.dse_gencomm.client import (  # noqa: E402
    DseConnectionError,
    DseExceptionResponse,
)
from custom_components.dse_gencomm.coordinator import DseCoordinator  # noqa: E402


class FakeClient:
    def __init__(self) -> None:
        self.regs = {
            gc.address(4, 5): 126,
            gc.address(7, 16): 0,
            gc.address(7, 17): 42,
        }
        self.reads: list[int] = []
        self.unsupported: set[int] = set()
        self.down = False

    async def read(self, addr: int, count: int) -> list[int]:
        self.reads.append(addr)
        if self.down:
            raise DseConnectionError("down")
        if addr in self.unsupported:
            raise DseExceptionResponse(2)
        return [self.regs.get(addr + i, 0xFFFF) for i in range(count)]


def make(client: FakeClient) -> DseCoordinator:
    coord = DseCoordinator.__new__(DseCoordinator)
    coord.client = client
    coord._unsupported = set()
    coord._discovered = False
    coord._regs = {}
    coord._slow_due = 0.0
    return coord


def run(coro):
    return asyncio.run(coro)


def slow_addrs() -> set[int]:
    return {b.address for b in gc.BLOCKS if b.slow}


def test_first_poll_reads_every_block():
    client = FakeClient()
    coord = make(client)
    data = run(coord._async_update_data())
    assert sorted(client.reads) == sorted(b.address for b in gc.BLOCKS)
    assert data["battery_voltage"] == 12.6
    assert data["engine_starts"] == 42


def test_slow_blocks_skipped_but_cached_on_next_poll():
    client = FakeClient()
    coord = make(client)
    run(coord._async_update_data())
    client.reads.clear()
    client.regs[gc.address(4, 5)] = 130
    data = run(coord._async_update_data())
    assert not (set(client.reads) & slow_addrs()), "slow blocks should not be re-read yet"
    assert len(client.reads) == len(gc.BLOCKS) - len(slow_addrs())
    assert data["battery_voltage"] == 13.0  # live value updated
    assert data["engine_starts"] == 42  # slow value kept from cache


def test_slow_blocks_read_again_when_due():
    client = FakeClient()
    coord = make(client)
    run(coord._async_update_data())
    client.reads.clear()
    client.regs[gc.address(7, 17)] = 43
    coord._slow_due = 0.0
    data = run(coord._async_update_data())
    assert slow_addrs() <= set(client.reads)
    assert data["engine_starts"] == 43


def test_unsupported_block_dropped_after_discovery():
    client = FakeClient()
    mains = gc.address(193, 0)
    client.unsupported.add(mains)
    coord = make(client)
    run(coord._async_update_data())
    client.reads.clear()
    run(coord._async_update_data())
    assert mains not in client.reads


def test_connection_error_raises_and_forces_full_reread():
    client = FakeClient()
    coord = make(client)
    run(coord._async_update_data())
    client.down = True
    with pytest.raises(UpdateFailed):
        run(coord._async_update_data())
    assert coord._slow_due == 0.0
    client.down = False
    client.reads.clear()
    run(coord._async_update_data())
    assert slow_addrs() <= set(client.reads)


def test_block_rejecting_later_drops_its_values():
    client = FakeClient()
    coord = make(client)
    run(coord._async_update_data())
    client.unsupported.add(gc.address(4, 0))
    data = run(coord._async_update_data())
    assert data["battery_voltage"] is None
