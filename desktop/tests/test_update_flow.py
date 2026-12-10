import hashlib
import io
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from capture_gate import CaptureGate
from update_session import WindowSnapshot, UpdateResult, write_result, read_result, mark_restored, acknowledge_result
from updates import Release, stage_installer, allowed_download_url


class CaptureGateTests(unittest.TestCase):
    def test_active_and_finalization_prevent_update(self):
        stop=threading.Event()
        gate=CaptureGate(["a","b"],stop)
        self.assertFalse(gate.try_quiesce())
        self.assertTrue(gate.begin_probe("a"))
        gate.end_probe("a","live")
        self.assertTrue(gate.begin_capture("a"))
        gate.end_probe("b","offline")
        self.assertFalse(gate.try_quiesce())
        self.assertFalse(stop.is_set())
        gate.end_capture("a")
        self.assertFalse(gate.try_quiesce()) # failed capture or live retry
        gate.begin_probe("a")
        gate.end_probe("a","offline")
        self.assertTrue(gate.try_quiesce())
        self.assertTrue(stop.is_set())
        self.assertFalse(gate.begin_probe("b"))
        self.assertFalse(gate.begin_capture("b"))

    def test_probe_error_does_not_authorize_restart(self):
        stop=threading.Event()
        gate=CaptureGate(["a"],stop)
        gate.begin_probe("a")
        gate.end_probe("a","error")
        self.assertFalse(gate.ready())


class SessionTests(unittest.TestCase):
    def test_restore_and_notice_once(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"result.json"
            for mode in ("normal","maximized","minimized","tray"):
                result=UpdateResult("0.2.0",WindowSnapshot(mode,False,"1000x700+20+30","Grabaciones"))
                write_result(path,result)
                self.assertIsNone(read_result(path,"0.1.0"))
                self.assertEqual(read_result(path,"0.2.0"),result)
                mark_restored(path,result)
                self.assertTrue(read_result(path,"0.2.0").restored)
                acknowledge_result(path,result)
                self.assertIsNone(read_result(path,"0.2.0"))

    def test_bad_snapshot(self):
        with self.assertRaises(ValueError):
            WindowSnapshot.parse({"mode":"tray","monitoring":"false"})


class Response(io.BytesIO):
    def geturl(self):
        return "https://release-assets.githubusercontent.com/test"


class StagingTests(unittest.TestCase):
    def release(self,payload):
        return Release("0.2.0",True,"StreamKeep-YT-0.2.0-Setup.exe",
                       hashlib.sha256(payload).hexdigest(),"v0.2.0",len(payload))

    def test_valid_staging_and_reuse(self):
        payload=b"fake installer only"
        with tempfile.TemporaryDirectory() as d, patch("updates.build_opener") as opener:
            opener.return_value.open.return_value=Response(payload)
            path=stage_installer(self.release(payload),"0.1.0",Path(d))
            self.assertEqual(path.read_bytes(),payload)
            self.assertEqual(stage_installer(self.release(payload),"0.1.0",Path(d)),path)
            self.assertEqual(opener.return_value.open.call_count,1)

    def test_bad_hash_preserves_no_new_installer(self):
        with tempfile.TemporaryDirectory() as d, patch("updates.build_opener") as opener:
            opener.return_value.open.return_value=Response(b"bad")
            with self.assertRaises(ValueError):
                stage_installer(self.release(b"yes"),"0.1.0",Path(d))
            self.assertFalse(list(Path(d).rglob("*.exe")))
            self.assertFalse(list(Path(d).rglob("*.part")))

    def test_reject_redirect(self):
        self.assertTrue(allowed_download_url("https://release-assets.githubusercontent.com/file"))
        self.assertFalse(allowed_download_url("https://github.com.example.org/file"))
        self.assertFalse(allowed_download_url("http://github.com/file"))
