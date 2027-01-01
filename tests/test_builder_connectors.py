import asyncio
import importlib.util
from pathlib import Path
import os
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import AsyncMock, patch

TOOLS = Path(__file__).resolve().parents[1] / "tools"
spec = importlib.util.spec_from_file_location("connector_test_runtime", TOOLS / "connectors.py")
runtime = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runtime)


class Connectors(unittest.TestCase):
    def test_generated_profile_limits_services_and_reports_all_missing(self):
        with TemporaryDirectory() as tmp:
            path = Path(subprocess.check_output([
                sys.executable, TOOLS / "builder.py", "build", "--name", "Probe", "--role", "support",
                "--goal", "Status", "--out", tmp, "--connector", "grafana", "--connector", "airtable"
            ], text=True).strip())
            for command in ([path / "connectors.py", "check"], [TOOLS / "builder.py", "setup", path]):
                result = subprocess.run([sys.executable, *command], env={}, capture_output=True, text=True)
                self.assertNotEqual(result.returncode, 0)
                for key in ["AIRTABLE_TOKEN", "GRAFANA_URL"]:
                    self.assertIn(key, result.stdout)
            denied = subprocess.run([sys.executable, path / "connectors.py", "read", "livekit"],
                                    capture_output=True)
            self.assertEqual(denied.returncode, 2)
            self.assertFalse((path / "requirements-connectors.txt").exists())

    def test_http_adapters(self):
        env = dict(AIRTABLE_TOKEN="example", AIRTABLE_BASE_ID="appA", AIRTABLE_TABLE_ID="tblT",
                   GRAFANA_URL="https://grafana.example", GRAFANA_TOKEN="example")
        with patch.dict(os.environ, env), patch.object(runtime, "request_json") as fetch:
            fetch.return_value = {"records": [{"id": "rec1", "fields": {"private": 1}}]}
            self.assertEqual(runtime.read("airtable"), ["rec1"])
            self.assertEqual(fetch.call_args.args[0], "https://api.airtable.com/v0/appA/tblT?pageSize=20")
            fetch.return_value = [{"uid": "1", "title": "Calls"}]
            self.assertEqual(runtime.read("grafana"), fetch.return_value)
            self.assertIn("/api/search?", fetch.call_args.args[0])

    def test_livekit_sdk_request(self):
        from livekit import api
        env = dict(LIVEKIT_URL="wss://example.invalid", LIVEKIT_API_KEY="key", LIVEKIT_API_SECRET="secret")
        with patch.dict(os.environ, env), patch.object(api, "LiveKitAPI") as sdk:
            client = sdk.return_value.__aenter__.return_value
            client.room.list_rooms = AsyncMock(return_value=api.ListRoomsResponse(rooms=[api.Room(name="probe")]))
            self.assertEqual(asyncio.run(runtime.rooms()), ["probe"])
            self.assertIsInstance(client.room.list_rooms.await_args.args[0], api.ListRoomsRequest)
