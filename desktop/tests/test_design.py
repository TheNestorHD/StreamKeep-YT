import unittest
from design_tokens import (
    BG, PANEL, CARD, INPUT, TEXT, MUTED, ACCENT, ON_ACCENT, ACCENT_HOVER,
    CONTROL_STROKE, SUCCESS, WARNING, DANGER, PAGES, contrast_ratio,
    navigation_layout,
)
from update_session import WindowSnapshot


class DesignTests(unittest.TestCase):
    def test_text_contrast(self):
        for surface in (BG,PANEL,CARD,INPUT):
            for color in (TEXT,MUTED,ACCENT,SUCCESS,WARNING,DANGER):
                with self.subTest(surface=surface,color=color):
                    self.assertGreaterEqual(contrast_ratio(color,surface),4.5)
        for surface in (ACCENT,ACCENT_HOVER):
            self.assertGreaterEqual(contrast_ratio(ON_ACCENT,surface),4.5)

    def test_input_boundary(self):
        self.assertGreaterEqual(contrast_ratio(CONTROL_STROKE,INPUT),3)
        self.assertGreaterEqual(contrast_ratio(CONTROL_STROKE,CARD),3)

    def test_responsive_navigation(self):
        self.assertEqual(navigation_layout(767),"compact")
        self.assertEqual(navigation_layout(768),"sidebar")
        self.assertEqual(navigation_layout(1060),"sidebar")

    def test_restore_page_contract(self):
        for page in PAGES:
            snapshot=WindowSnapshot.parse(dict(mode="tray",monitoring=True,tab=page,geometry="1000x720+30+30"))
            self.assertEqual(snapshot.tab,page)
