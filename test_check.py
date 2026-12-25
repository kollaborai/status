"""python3 test_check.py: an outage begins, is seen a second time, and ends."""

import http.server
import json
import pathlib
import tempfile
import threading
import unittest
from unittest import mock

import check


class Server(http.server.BaseHTTPRequestHandler):
    answers: dict = {}

    def do_GET(self):
        status, body = self.answers[self.path]
        self.send_response(status)
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


GOOD = {"/relay": (200, b'{"ready": true}'), "/site": (200, b"<html>")}


class CheckTest(unittest.TestCase):
    def setUp(self):
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Server)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.history = pathlib.Path(tempfile.mkdtemp()) / "history.json"
        self.write(outages=[])
        base = f"http://127.0.0.1:{server.server_port}"
        self.said, self.slept = [], []
        for name, value in {
            "ADDRESSES": {"relay": f"{base}/relay", "site": f"{base}/site"},
            "HISTORY": self.history,
            "publish": self.said.append,
        }.items():
            self.start(mock.patch.object(check, name, value))
        self.start(mock.patch.object(check.time, "sleep", self.sleep))
        Server.answers = dict(GOOD)
        self.then = []  # what the servers answer after each further wait

    def start(self, patch):
        patch.start()
        self.addCleanup(patch.stop)

    def sleep(self, seconds):
        self.slept.append(seconds)
        if self.then:
            Server.answers = {**GOOD, **self.then.pop(0)}

    def write(self, outages, written=None):
        now = written or check.datetime.now(check.UTC).isoformat()
        self.history.write_text(json.dumps({"since": now, "written": now, "outages": outages}))

    def outages(self):
        return json.loads(self.history.read_text())["outages"]

    def test_all_well_writes_nothing(self):
        check.main()
        self.assertEqual((self.said, self.slept), ([], []))

    def test_an_outage_begins_and_ends(self):
        broken = {"/relay": (502, b"")}
        Server.answers = {**GOOD, **broken}
        self.then = [broken, broken, broken, {}]  # asked twice, a 30-second wait, asked twice, a wait, back
        check.main()
        (outage,) = self.outages()
        self.assertEqual(outage["what"], "relay")
        self.assertLessEqual(outage["from"], outage["to"])
        self.assertEqual(self.said, ["Does not answer: relay", "Everything works"])

    def test_one_missing_answer_is_no_outage(self):
        Server.answers = {**GOOD, "/site": (500, b"")}
        self.then = [{}]
        check.main()
        self.assertEqual((self.outages(), self.said), ([], []))

    def test_a_relay_that_is_not_ready_is_down(self):
        for body in (b'{"ready": false}', b"not json", b"[]", b"{}"):
            Server.answers = {**GOOD, "/relay": (200, body)}
            self.assertFalse(check.works("relay"), body)

    def test_an_outage_from_an_earlier_run_ends(self):
        self.write([{"what": "site", "from": "2026-12-25T00:00:00+00:00"}])
        check.main()
        self.assertIn("to", self.outages()[0])

    def test_it_writes_once_a_week(self):
        self.write([], written="2026-12-01T00:00:00+00:00")
        check.main()
        self.assertEqual(self.said, ["Everything works"])


if __name__ == "__main__":
    unittest.main()
