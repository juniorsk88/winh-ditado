"""Windows input regressions. Never inject keystrokes into the user's desktop."""
import logging
import sys
import unittest
from unittest.mock import patch

if sys.platform == "win32":
    from winh import platform_win as platform


@unittest.skipUnless(sys.platform == "win32", "Windows input")
class WindowsInputTests(unittest.TestCase):
    def setUp(self):
        self.hotkey = platform.Hotkey("win+h", lambda: None, logging.getLogger("test"))
        self.keys = set()
        self.key_state = patch.object(platform.user32, "GetAsyncKeyState",
                                      side_effect=lambda key: -32768 if key in self.keys else 0)
        self.key_state.start()
        self.addCleanup(self.key_state.stop)

    def test_both_win_keys_repeat_and_release_order(self):
        for win in (0x5B, 0x5C):
            self.keys = {win}
            self.assertEqual(self.hotkey._filter_win_h(0x48, True), (True, True))
            self.assertEqual(self.hotkey._filter_win_h(0x48, True), (True, False))
            self.keys.clear()  # Release Win first; H-up must still be swallowed.
            self.assertEqual(self.hotkey._filter_win_h(0x48, False), (True, False))
            self.assertEqual(self.hotkey._filter_win_h(0x48, True), (False, False))

    def test_ordinary_keys_other_shortcuts_and_injected_text_pass_through(self):
        self.assertEqual(self.hotkey._filter_win_h(0x48, True), (False, False))
        self.keys = {0x5B}
        self.assertEqual(self.hotkey._filter_win_h(0x41, True), (False, False))
        self.assertEqual(self.hotkey._filter_win_h(0x48, True, True), (False, False))
        for modifier in (0x10, 0x11, 0x12):
            self.keys = {0x5B, modifier}
            self.assertEqual(self.hotkey._filter_win_h(0x48, True), (False, False))

    def test_unicode_surrogates_and_newlines(self):
        batches = []
        with patch.object(platform, "send_inputs", side_effect=lambda items: batches.append(items)):
            platform.type_text("á😀\r\n", 0)
        self.assertEqual(len(batches), 4)
        self.assertEqual([batch[0].ki.wScan for batch in batches[:3]], [0xE1, 0xD83D, 0xDE00])
        self.assertEqual(batches[3][0].ki.wVk, 0x0D)

    def test_native_hook_starts_and_stops(self):
        self.assertTrue(self.hotkey.start(), self.hotkey.error)
        self.hotkey.stop()
        self.hotkey._thread.join(3)
        self.assertFalse(self.hotkey._thread.is_alive(), "hook thread leaked")


if __name__ == "__main__":
    unittest.main()
