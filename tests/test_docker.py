"""Mirror in a container: who may ask, and whose clock it uses."""
import http.client, json, os, subprocess, sys, tempfile, threading, time, unittest
from pathlib import Path
from unittest.mock import patch
import config, server
from store import Writer
from topics import topics


class Docker(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory(ignore_cleanup_errors=True); self.addCleanup(self.dir.cleanup); path = Path(self.dir.name) / "mirror.db"; Writer(path, topics).finish()
        for what in (patch.object(server, "DOCKER", True), patch.object(config, "DOCKER", True), patch.object(config, "LOCAL", Path(self.dir.name) / "local"), patch.object(time, "tzset", lambda: None, create=True), patch.dict(os.environ)): what.start(); self.addCleanup(what.stop)
        os.environ.pop("TZ", None); s = server.make(path, 0); threading.Thread(target=s.serve_forever, daemon=True).start(); self.addCleanup(s.server_close); self.addCleanup(s.shutdown); self.port = s.server_address[1]

    def ask(self, path, host, body=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port); c.request("GET" if body is None else "POST", path, body and json.dumps(body), {"Host": host, "Origin": f"http://{host}"}); r = c.getresponse(); b = r.read(); c.close(); return r.status, b

    def test_any_port_but_only_this_computer(self):
        for host, code in (("localhost:9000", 200), ("127.0.0.1:80", 200), ("example.com:9000", 403), ("localhost.example.com:9000", 403), ("localhost", 403), ("192.168.1.5:8738", 403)): self.assertEqual(self.ask("/api/services", host)[0], code, host)

    def test_no_folder_to_choose(self):
        for path in ("/api/open", "/api/folder"): self.assertEqual(self.ask(path, "localhost:9000", {"folder": self.dir.name})[0], 409)

    @unittest.skipUnless(subprocess.run([sys.executable, "-c", "import zoneinfo;raise SystemExit('Asia/Tokyo' not in zoneinfo.available_timezones())"]).returncode == 0, "this computer has no list of time zones")
    def test_the_first_known_zone_stays(self):
        zones = [json.loads(self.ask("/api/zone", "localhost:9000", {"zone": z})[1])["zone"] for z in ("../../etc/passwd", "Asia/Tokyo", "Europe/Paris")]
        self.assertEqual(zones, [None, "Asia/Tokyo", "Asia/Tokyo"]); self.assertEqual(config.local("settings.json"), {"zone": "Asia/Tokyo"})


if __name__ == "__main__": unittest.main()
