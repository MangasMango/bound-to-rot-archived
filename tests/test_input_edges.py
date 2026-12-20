# Copyright (C) 2026 MangasMango (Stamatis Valis).
# All rights reserved. Proprietary and confidential — see LICENSE.
# Unauthorized copying, distribution or use is strictly prohibited.

"""Per-tick input edge latches (systems/input.py) - regression guards.

The 30 Hz fixed timestep makes game.update run zero ticks on most render
frames, so raw rl.is_key_pressed scans dropped most presses (the "hub input
is dead" bug). The latches in systems/input re-derive edges from persistent
down-state; these tests pin the edge semantics that keep hub/raid/menus
input alive.
"""

import unittest
from unittest.mock import patch

import pyray as rl

from systems import input as tick_input

MOUSE_L = rl.MOUSE_BUTTON_LEFT


def down(key, is_down):
    return patch.object(rl, 'is_key_down', lambda k: is_down if k == key else False)


def btn_down(button, is_down):
    return patch.object(rl, 'is_mouse_button_down',
                        lambda b: is_down if b == button else False)


class KeyEdgeTests(unittest.TestCase):
    def setUp(self):
        tick_input._key_prev.clear()
        tick_input._mouse_prev.clear()
        tick_input._mouse_release_prev.clear()
        tick_input._focus_was = True
        self._focus_patch = patch.object(rl, 'is_window_focused', return_value=True)
        self._focus_patch.start()

    def tearDown(self):
        self._focus_patch.stop()

    def test_press_seen_even_after_zero_tick_frames(self):
        """A key pressed and held across zero-tick frames still yields an edge
        on the first tick that queries it."""
        with down(rl.KEY_ESCAPE, True):
            self.assertTrue(tick_input.key_pressed('test', rl.KEY_ESCAPE))
            for _ in range(10):                     # further ticks in same press
                self.assertFalse(tick_input.key_pressed('test', rl.KEY_ESCAPE))

    def test_release_then_repress_gives_second_edge(self):
        with down(rl.KEY_ESCAPE, True):
            tick_input.key_pressed('test', rl.KEY_ESCAPE)
        with down(rl.KEY_ESCAPE, False):
            self.assertFalse(tick_input.key_pressed('test', rl.KEY_ESCAPE))
        with down(rl.KEY_ESCAPE, True):
            self.assertTrue(tick_input.key_pressed('test', rl.KEY_ESCAPE))

    def test_edge_consumed_once_across_consumers(self):
        """Two consumers in the same tick: first gets the edge, second does
        not (prevents the double-fire raw flags caused on multi-tick frames)."""
        with down(rl.KEY_I, True):
            self.assertTrue(tick_input.key_pressed('test', rl.KEY_I))
            self.assertFalse(tick_input.key_pressed('test', rl.KEY_I))

    def test_first_query_while_already_held_fires_once(self):
        """Matches the legacy _KeyEdge behavior: a key held at the very first
        query registers one edge, then stays quiet until re-pressed."""
        with down(rl.KEY_C, True):
            self.assertTrue(tick_input.key_pressed('test', rl.KEY_C))
            self.assertFalse(tick_input.key_pressed('test', rl.KEY_C))

    def test_unrelated_keys_do_not_interfere(self):
        with down(rl.KEY_S, True):
            self.assertTrue(tick_input.key_pressed('test', rl.KEY_S))
            self.assertFalse(tick_input.key_pressed('test', rl.KEY_C))


class MouseEdgeTests(unittest.TestCase):
    def setUp(self):
        tick_input._key_prev.clear()
        tick_input._mouse_prev.clear()
        tick_input._mouse_release_prev.clear()
        tick_input._focus_was = True
        self._focus_patch = patch.object(rl, 'is_window_focused', return_value=True)
        self._focus_patch.start()

    def tearDown(self):
        self._focus_patch.stop()

    def test_press_edge(self):
        with btn_down(MOUSE_L, True):
            self.assertTrue(tick_input.mouse_pressed('test', MOUSE_L))
            self.assertFalse(tick_input.mouse_pressed('test', MOUSE_L))

    def test_released_only_after_press_was_seen(self):
        """No spurious release for a button that was never pressed."""
        with btn_down(MOUSE_L, False):
            self.assertFalse(tick_input.mouse_released('test', MOUSE_L))
        with btn_down(MOUSE_L, True):
            self.assertTrue(tick_input.mouse_pressed('test', MOUSE_L))
        with btn_down(MOUSE_L, False):
            self.assertTrue(tick_input.mouse_released('test', MOUSE_L))
            self.assertFalse(tick_input.mouse_released('test', MOUSE_L))

    def test_pressed_and_released_in_same_tick(self):
        with btn_down(MOUSE_L, True):
            self.assertTrue(tick_input.mouse_pressed('test', MOUSE_L))
        with btn_down(MOUSE_L, False):
            self.assertTrue(tick_input.mouse_released('test', MOUSE_L))
            self.assertFalse(tick_input.mouse_pressed('test', MOUSE_L))

    def test_press_hold_release_pattern(self):
        """Press and release may land several ticks apart on different
        render frames; each edge fires exactly once."""
        with btn_down(MOUSE_L, True):
            self.assertTrue(tick_input.mouse_pressed('test', MOUSE_L))
            self.assertFalse(tick_input.mouse_released('test', MOUSE_L))
        with btn_down(MOUSE_L, False):
            self.assertTrue(tick_input.mouse_released('test', MOUSE_L))
    def test_independent_consumers_both_see_press_and_release(self):
        with btn_down(MOUSE_L, True):
            self.assertTrue(tick_input.mouse_pressed('a', MOUSE_L))
            self.assertTrue(tick_input.mouse_pressed('b', MOUSE_L))
        with btn_down(MOUSE_L, False):
            self.assertTrue(tick_input.mouse_released('a', MOUSE_L))
            self.assertTrue(tick_input.mouse_released('b', MOUSE_L))

    def test_focus_loss_resyncs_held_button_without_phantom_edge(self):
        with btn_down(MOUSE_L, True):
            self.assertTrue(tick_input.mouse_pressed('chart', MOUSE_L))
        with patch.object(rl, 'is_window_focused', return_value=False):
            self.assertFalse(tick_input.mouse_released('chart', MOUSE_L))
        with patch.object(rl, 'is_window_focused', return_value=True):
            self.assertFalse(tick_input.mouse_pressed('chart', MOUSE_L))


class TypedLetterKeyTests(unittest.TestCase):
    """Hotkeys follow the LETTER the player types, not the US board
    position: on AZERTY the key that prints q casts the Q skill."""

    def setUp(self):
        # my implementation caches the letter table - every test starts
        # from a cold cache with its own GLFW name fixture
        patch.object(rl, 'is_window_focused', return_value=True).start()
        cold = patch.object(tick_input, '_layout_valid', False)
        cold.start()
        self.addCleanup(patch.stopall)

    def _keyboard(self, glyphs):
        """GLFW name fixture: physical key constant -> printed glyph."""
        return patch.object(rl, 'glfw_get_key_name',
                            lambda key, sc: glyphs.get(key, ''))

    def test_us_board_maps_every_skill_letter_to_itself(self):
        glyphs = {rl.KEY_Q: 'q', rl.KEY_W: 'w', rl.KEY_E: 'e',
                  rl.KEY_R: 'r', rl.KEY_T: 't'}
        with self._keyboard(glyphs):
            for key in (rl.KEY_Q, rl.KEY_W, rl.KEY_E, rl.KEY_R, rl.KEY_T):
                self.assertEqual(tick_input.letter_key(key), key)

    def test_windows_reports_capitals_and_they_still_match(self):
        with self._keyboard({rl.KEY_A: 'Q', rl.KEY_Q: 'A'}):
            self.assertEqual(tick_input.letter_key(rl.KEY_Q), rl.KEY_A)

    def test_azerty_letters_travel(self):
        # AZERTY: A prints q, Z prints w, Q prints a, W prints z
        with self._keyboard({rl.KEY_A: 'q', rl.KEY_Z: 'w', rl.KEY_Q: 'a',
                             rl.KEY_W: 'z', rl.KEY_E: 'e'}):
            self.assertEqual(tick_input.letter_key(rl.KEY_Q), rl.KEY_A)
            self.assertEqual(tick_input.letter_key(rl.KEY_W), rl.KEY_Z)
            self.assertEqual(tick_input.letter_key(rl.KEY_A), rl.KEY_Q)
            self.assertEqual(tick_input.letter_key(rl.KEY_Z), rl.KEY_W)
            self.assertEqual(tick_input.letter_key(rl.KEY_E), rl.KEY_E)

    def test_dvorak_w_lives_on_the_comma(self):
        with self._keyboard({rl.KEY_X: 'q', rl.KEY_COMMA: 'w'}):
            self.assertEqual(tick_input.letter_key(rl.KEY_Q), rl.KEY_X)
            self.assertEqual(tick_input.letter_key(rl.KEY_W), rl.KEY_COMMA)

    def test_script_layouts_keep_the_us_position(self):
        # a Cyrillic board types no Latin letter - the printed US legend
        # is the only sensible target
        with self._keyboard({rl.KEY_Q: 'й', rl.KEY_W: 'ц', rl.KEY_E: 'у'}):
            self.assertEqual(tick_input.letter_key(rl.KEY_Q), rl.KEY_Q)
            self.assertEqual(tick_input.letter_key(rl.KEY_W), rl.KEY_W)
            self.assertEqual(tick_input.letter_key(rl.KEY_E), rl.KEY_E)

    def test_nameless_keys_fall_back_to_the_us_position(self):
        with self._keyboard({}):
            self.assertEqual(tick_input.letter_key(rl.KEY_T), rl.KEY_T)

    def test_non_letter_keys_never_move(self):
        with self._keyboard({rl.KEY_ESCAPE: 'q'}):
            self.assertEqual(tick_input.letter_key(rl.KEY_ESCAPE), rl.KEY_ESCAPE)
            self.assertEqual(tick_input.letter_key(rl.KEY_ENTER), rl.KEY_ENTER)

    def test_glfw_failure_falls_back_to_the_us_position(self):
        def broken(key, sc):
            raise RuntimeError('glfw exploded')
        with patch.object(rl, 'glfw_get_key_name', broken):
            self.assertEqual(tick_input.letter_key(rl.KEY_Q), rl.KEY_Q)


class SkillHotkeyIntegrationTests(unittest.TestCase):
    """The edge latch fires for the key that TYPES the letter."""

    def setUp(self):
        patch.object(rl, 'is_window_focused', return_value=True).start()
        patch.object(tick_input, '_layout_valid', False).start()
        tick_input._key_prev.clear()
        self.addCleanup(patch.stopall)

    def test_azerty_a_key_casts_the_q_skill(self):
        glyphs = {rl.KEY_A: 'q', rl.KEY_Q: 'a'}
        with patch.object(rl, 'glfw_get_key_name',
                          lambda key, sc: glyphs.get(key, '')), \
                patch.object(rl, 'is_key_down',
                             lambda k: k == rl.KEY_A):
            azerty_a = tick_input.letter_key(rl.KEY_Q)
            self.assertTrue(tick_input.key_pressed('gem.q', azerty_a))
            # one edge per press, like every other latch
            self.assertFalse(tick_input.key_pressed('gem.q', azerty_a))


class ActionSampleKeyTests(unittest.TestCase):
    """Stock bindings translate to the layout; player rebinds do not."""

    def setUp(self):
        import core.game  # noqa: F401 - breaks the game/input import cycle
        from core import input as core_input
        self.core_input = core_input

    def test_stock_binding_follows_the_layout(self):
        with patch.object(self.core_input.keybinds, 'key', lambda _a: rl.KEY_Q), \
                patch.object(self.core_input.keybinds, 'DEFAULTS',
                             {'gem_1': rl.KEY_Q}), \
                patch.object(self.core_input.inp, 'letter_key',
                             lambda key: rl.KEY_A):
            self.assertEqual(self.core_input._sample_key('gem_1'), rl.KEY_A)

    def test_player_rebind_stays_exactly_as_chosen(self):
        with patch.object(self.core_input.keybinds, 'key', lambda _a: rl.KEY_B), \
                patch.object(self.core_input.keybinds, 'DEFAULTS',
                             {'gem_1': rl.KEY_Q}), \
                patch.object(self.core_input.inp, 'letter_key',
                             lambda key: rl.KEY_A):
            self.assertEqual(self.core_input._sample_key('gem_1'), rl.KEY_B)


if __name__ == '__main__':
    unittest.main(verbosity=2)
