import asyncio
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from websockets.exceptions import ConnectionClosedError

from routesift.storage import Store
from routesift.traffic import collector as collector_module
from routesift.traffic.collector import Collector


class FakeSocket:
    """Yield queued snapshots, then raise the provided exception."""

    def __init__(self, messages, error):
        self.messages = list(messages)
        self.error = error
        self.entered = False

    async def recv(self):
        if self.messages:
            return self.messages.pop(0)
        raise self.error

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc_info):
        return False


class CollectorReconnectTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.store = Store(Path(directory.name) / "traffic.db")
        self.store.initialize()
        self.collector = Collector(self.store, "ws://127.0.0.1:9097/connections", "secret")

    async def run_briefly(self, connect_result, expected_errors):
        counter = {"connects": 0}
        reached = asyncio.Event()
        expected = expected_errors + 1

        def fake_connect(*args, **kwargs):
            counter["connects"] += 1
            counter["kwargs"] = kwargs
            if counter["connects"] >= expected:
                reached.set()
            return connect_result

        async def fake_sleep(_delay, *_args, **_kwargs):
            # Never really wait; let the loop continue immediately.
            await _REAL_SLEEP(0)

        with patch.object(collector_module, "connect", fake_connect), \
                patch.object(collector_module.asyncio, "sleep", fake_sleep):
            task = asyncio.create_task(self.collector.run())
            try:
                try:
                    await asyncio.wait_for(reached.wait(), timeout=5)
                except TimeoutError:
                    pass
            finally:
                task.cancel()
                with self._suppress_cancelled():
                    await task
        return counter

    def _suppress_cancelled(self):
        import contextlib
        return contextlib.suppress(asyncio.CancelledError)

    async def test_ping_disabled(self):
        # Mihomo never answers Pings; leaving the library default on would make
        # the client close itself every ~40s (see docs section 8).
        socket = FakeSocket([], ConnectionClosedError(None, None))
        counter = await self.run_briefly(socket, expected_errors=1)
        self.assertIsNone(counter["kwargs"]["ping_interval"])

    async def test_reconnects_after_connection_closed(self):
        socket = FakeSocket([], ConnectionClosedError(None, None))
        counter = await self.run_briefly(socket, expected_errors=2)
        self.assertGreaterEqual(counter["connects"], 2)
        self.assertIs(False, self.collector.connected)
        self.assertIn("ConnectionClosedError", self.collector.error or "")

    async def test_flushes_pending_aggregates_before_backoff(self):
        snapshot = {
            "connections": [{
                "id": "c1",
                "start": "2026-11-30T08:00:00Z",
                "upload": 1024,
                "download": 2048,
                "rule": "Match",
                "rulePayload": "",
                "chains": ["Final"],
                "metadata": {"host": "example.com", "destinationIP": "1.2.3.4", "process": "/usr/bin/node"},
            }],
        }
        socket = FakeSocket([collector_module.json.dumps(snapshot)], ConnectionClosedError(None, None))
        flushed = {"calls": 0}
        original_flush = Collector.flush

        async def counting_flush(self_):
            flushed["calls"] += 1
            await original_flush(self_)

        with patch.object(Collector, "flush", counting_flush):
            await self.run_briefly(socket, expected_errors=1)
        self.assertGreaterEqual(flushed["calls"], 1)

    async def test_timeout_is_reported(self):
        socket = FakeSocket([], TimeoutError())
        counter = await self.run_briefly(socket, expected_errors=2)
        self.assertGreaterEqual(counter["connects"], 2)
        self.assertEqual("控制器未在预期时间内发送连接快照", self.collector.error)


_REAL_SLEEP = asyncio.sleep


if __name__ == "__main__":
    unittest.main()