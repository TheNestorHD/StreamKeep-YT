"""Regression tests for saved, active and interrupted archive rows."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from engine import Monitor, archive_status, final_media, video_partial_exists


class ArchiveTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)

    def put(self,name,content=b"sample"):
        (self.root/name).write_bytes(content)

    def test_old_metadata_false_with_saved_mp4_and_chat(self):
        self.put("recording.mp4")
        self.put("recording.live_chat.json")
        self.assertEqual(archive_status(self.root,{"video_complete":False,"chat_complete":True,"state":"recording"}),
            ("Video guardado · captura sin confirmar · Chat guardado","unverified"))

    def test_completed(self):
        self.put("recording.mkv")
        self.assertEqual(archive_status(self.root,{"video_complete":True}),
            ("Finalizada · Video guardado","complete"))

    def test_finalizing_even_if_mp4_exists(self):
        self.put("recording.mp4")
        self.assertEqual(archive_status(self.root,{},"recording"),("Grabando","active"))
        self.assertEqual(archive_status(self.root,{},"finalizing"),("Finalizando","active"))

    def test_missing_finished_file(self):
        self.assertEqual(archive_status(self.root,{"video_complete":True}),
            ("Video no encontrado","warning"))

    def test_stale_recording_without_active_worker(self):
        self.put("recording.f137.mp4.part")
        self.assertTrue(video_partial_exists(self.root))
        self.assertIsNone(final_media(self.root))
        self.assertEqual(archive_status(self.root,{"state":"recording"}),
            ("Interrumpida · archivos parciales","warning"))

    def test_chat_and_metadata_are_not_video(self):
        self.put("recording.live_chat.json.part")
        self.put("recording.info.json")
        self.put("recording.webp")
        self.put("recording.mp4",b"")
        self.assertFalse(video_partial_exists(self.root))
        self.assertEqual(archive_status(self.root,{}),("Sin video guardado","warning"))

    def test_track_exact_recording_not_all_channel_history(self):
        m=Monitor({"channels":["a","b"],"output":str(self.root)},Mock())
        first=self.root/"one"
        second=self.root/"two"
        m.set_archive_activity("a",first,"recording")
        m.set_archive_activity("b",second,"finalizing")
        self.assertEqual(m.archive_activity(),{first:"recording",second:"finalizing"})
        m.clear_archive_activity("a")
        self.assertEqual(m.archive_activity(),{second:"finalizing"})

    @patch("engine.stop_owned")
    @patch("engine.video_args",return_value=["yt-dlp"])
    @patch("engine.chat_args",return_value=["yt-dlp"])
    @patch("engine.spawn")
    def test_completed_video_not_invalidated_by_stopped_chat(self,spawn,_chat,_video,_stop):
        from engine import channel_folder,read_json
        url="https://www.youtube.com/@channel"
        ident="AAAAAAAAAAA"
        cfg=dict(channels=[url],output=str(self.root),quality="1080",chat=True,min_gb=1)
        m=Monitor(cfg,Mock())
        m.space_ok=Mock(return_value=True)
        target=self.root/channel_folder(url)/ident
        video=Mock()
        video.poll.return_value=0
        video.returncode=0
        chat=Mock()
        chat.poll.return_value=None
        def make_process(*args,**kwargs):
            if not (target/"recording.mp4").exists():
                (target/"recording.mp4").write_bytes(b"saved")
                return video
            m.stop_event.set()
            return chat
        spawn.side_effect=make_process
        m.record(url,{"id":ident,"title":"Test"})
        meta=read_json(target/"capture.json",{})
        self.assertTrue(meta["video_complete"])
        self.assertFalse(meta["chat_complete"])
        self.assertEqual(archive_status(target,meta),("Finalizada · Video guardado","complete"))
