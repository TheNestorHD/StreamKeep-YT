import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from engine import normalize_channel,channel_folder,write_json,read_json,video_args,chat_args,final_media,chat_file

class EngineTests(unittest.TestCase):
    def test_normalize(self):
        self.assertEqual(normalize_channel("@Eskrotos"),"https://www.youtube.com/@Eskrotos")
        self.assertEqual(normalize_channel("https://youtube.com/@Eskrotos/live"),"https://www.youtube.com/@Eskrotos")
        for invalid in ("https://youtube.com.evil.test/@abc","https://youtube.com/watch?v=123","https://youtube.com/@a/../../b","file:///abc"):
            with self.assertRaises(ValueError):
                normalize_channel(invalid)
    def test_folder(self):
        self.assertNotEqual(channel_folder("https://www.youtube.com/@foo"),channel_folder("https://www.youtube.com/channel/foo"))
        self.assertNotIn("/",channel_folder("https://www.youtube.com/@foo"))
    def test_json(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"sub"/"state.json"
            write_json(p,{"title":"á"})
            self.assertEqual(read_json(p,{}),{"title":"á"})
            self.assertFalse(p.with_suffix(".json.tmp").exists())
    @patch("engine.base_args",return_value=["yt-dlp"])
    def test_args(self,_):
        v=video_args("https://www.youtube.com/watch?v=AAAAAAAAAAA",Path("recordings"),"720")
        self.assertIn("--live-from-start",v)
        self.assertIn("--continue",v)
        self.assertIn("--part",v)
        self.assertNotIn("--no-part",v)
        self.assertTrue(any("[height<=720]" in x for x in v))
        c=chat_args("https://www.youtube.com/watch?v=AAAAAAAAAAA",Path("recordings"))
        self.assertIn("--skip-download",c)
        self.assertIn("live_chat",c)
    def test_partial(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            (p/"recording.f137.mp4").write_bytes(b"fragment")
            (p/"recording.mp4.part").write_bytes(b"partial")
            (p/"recording.live_chat.json.part").write_bytes(b"partial")
            self.assertIsNone(final_media(p))
            self.assertIsNone(chat_file(p))
            (p/"recording.mp4").write_bytes(b"video")
            (p/"recording.live_chat.json").write_bytes(b"chat")
            self.assertEqual(final_media(p).name,"recording.mp4")
            self.assertEqual(chat_file(p).name,"recording.live_chat.json")

if __name__=="__main__":
    unittest.main()
