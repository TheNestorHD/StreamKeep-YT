import unittest
from unittest.mock import patch
from engine import LiveNotices
from updates import parse_release, version_tuple, check_latest
from urllib.error import HTTPError


class NoticeTests(unittest.TestCase):
    def test_no_repeat_for_same_video(self):
        notices=LiveNotices()
        self.assertTrue(notices.first("channel-a","video-a"))
        self.assertFalse(notices.first("channel-a","video-a"))
        self.assertTrue(notices.first("channel-b","video-a"))
        self.assertTrue(notices.first("channel-a","video-b"))


class ReleaseTests(unittest.TestCase):
    def release(self,tag="v0.2.0",**extra):
        return dict(tag_name=tag,draft=False,prerelease=False,assets=[],**extra)

    def test_numeric_versions(self):
        self.assertGreater(version_tuple("v0.10.0"),version_tuple("0.9.0"))
        self.assertTrue(parse_release(self.release(),"0.1.0").available)
        self.assertFalse(parse_release(self.release(),"0.2.0").available)
        self.assertFalse(parse_release(self.release(),"0.3.0").available)

    def test_exclude_previews_and_drafts(self):
        for release in (dict(self.release(),draft=True),
                        dict(self.release(),prerelease=True),
                        self.release("v0.2.0-beta.1")):
            self.assertIsNone(parse_release(release,"0.1.0"))

    def test_exact_installer_digest(self):
        asset=dict(name="StreamKeep-YT-0.2.0-Setup.exe",digest="sha256:"+"AB"*32)
        r=parse_release(dict(self.release(),assets=[asset]),"0.1.0")
        self.assertEqual(r.asset_name,asset["name"])
        self.assertEqual(r.digest,"ab"*32)
        self.assertIsNone(parse_release(dict(self.release(),assets=[dict(asset,name="other.exe")]),"0.1.0").digest)
        self.assertIsNone(parse_release(dict(self.release(),assets=[dict(asset,digest="sha256:no")]),"0.1.0").digest)
        self.assertIsNone(parse_release(dict(self.release(),assets=[asset,asset]),"0.1.0").asset_name)

    @patch("updates.urlopen",side_effect=HTTPError("https://api.github.com/",404,"Not Found",{},None))
    def test_no_release(self,_):
        self.assertIsNone(check_latest("0.1.0"))

    @patch("updates.urlopen",side_effect=HTTPError("https://api.github.com/",403,"Forbidden",{},None))
    def test_rate_limit_is_error(self,_):
        with self.assertRaises(HTTPError):
            check_latest("0.1.0")
