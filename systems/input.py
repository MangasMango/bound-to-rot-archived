# Copyright (C) 2026 MangasMango (Stamatis Valis).
# All rights reserved. Proprietary and confidential — see LICENSE.
# Unauthorized copying, distribution or use is strictly prohibited.

"""Per-tick, per-consumer input edges for the 30 Hz fixed timestep.

raylib's ``is_key_pressed`` / ``is_mouse_button_pressed`` flags are true for
exactly one RENDER frame.  With uncapped rendering (and a fast draw) most
render frames run zero simulation ticks, so sampling those raw flags once per
tick silently drops most presses.  This module instead derives edges from the
persistent ``is_*_down`` state at the next simulation tick.

State is keyed by ``(consumer, key_or_button)``.  Each consumer therefore
observes one rising/falling edge for its own physical transition, while repeated
queries by that consumer during the same physical state remain quiet.  The
consumer argument is required so competing gameplay/UI systems cannot consume
one another's input.

When the window loses focus all previous state is discarded.  On the first
focused query after regaining focus, current down-state is resynchronized, so
controls held while the application was in the background do not create phantom
presses or releases.  Raw raylib edge flags remain appropriate for draw-phase
code that runs exactly once per render frame.
"""

import pyray as rl

_key_prev: dict[tuple[object, int], bool] = {}
_mouse_prev: dict[tuple[object, int], bool] = {}
_mouse_release_prev: dict[tuple[object, int], bool] = {}
_focus_was = True

# ── keyboard-layout handling ─────────────────────────────────────────
# Raylib constants are named after US QWERTY positions, so KEY_Q is
# "the key that sits where Q sits on an English board". Players on other
# Latin layouts (AZERTY, Dvorak, Colemak, ...) type a different letter
# at that position, and hotkeys must follow the letter, not the board
# position. We ask GLFW for the printed glyph of every candidate key and
# build a typed-letter -> physical-key table (cached: GLFW names only
# change when the process regains a keyboard after a layout switch, and
# a focus-regain invalidates the cache).

_CANDIDATE_KEYS = frozenset(
    list(range(rl.KEY_A, rl.KEY_Z + 1))
    + list(range(rl.KEY_ZERO, rl.KEY_NINE + 1))
    + [rl.KEY_APOSTROPHE, rl.KEY_COMMA, rl.KEY_MINUS, rl.KEY_PERIOD,
       rl.KEY_SLASH, rl.KEY_SEMICOLON, rl.KEY_EQUAL,
       rl.KEY_LEFT_BRACKET, rl.KEY_RIGHT_BRACKET, rl.KEY_BACKSLASH,
       rl.KEY_GRAVE])

_layout_table: dict[str, int] = {}   # typed letter -> physical key
_layout_valid = False                # the table matches the current focus


def _focus_lost_or_resync() -> bool:
    """Return whether input should be suppressed while unfocused.

    On focus loss, discard stale state.  On focus regain, seed every previously
    tracked key/button with its current state before the caller samples one.
    """
    global _focus_was, _layout_valid

    focused = rl.is_window_focused()
    if not focused:
        if _focus_was:
            for state_key in tuple(_key_prev):
                _key_prev[state_key] = False
            for state_key in tuple(_mouse_prev):
                _mouse_prev[state_key] = False
            for state_key in tuple(_mouse_release_prev):
                _mouse_release_prev[state_key] = False
        _focus_was = False
        return True

    if not _focus_was:
        for (consumer, key), _ in tuple(_key_prev.items()):
            _key_prev[(consumer, key)] = rl.is_key_down(key)
        for (consumer, button), _ in tuple(_mouse_prev.items()):
            _mouse_prev[(consumer, button)] = rl.is_mouse_button_down(button)
        for (consumer, button), _ in tuple(_mouse_release_prev.items()):
            _mouse_release_prev[(consumer, button)] = rl.is_mouse_button_down(button)
        # the OS layout may have been switched while we were unfocused
        _layout_valid = False
    _focus_was = True
    return False


def _glyph_of(key: int) -> str:
    """Lowercase printed glyph of ``key`` on the active layout, '' when
    GLFW has none (or the query fails)."""
    try:
        name = rl.glfw_get_key_name(key, 0)
    except Exception:
        return ''
    return str(name).lower() if name else ''


def _refresh_layout_table() -> None:
    """Rebuild the typed-letter -> physical-key table from GLFW."""
    global _layout_table, _layout_valid
    table: dict[str, int] = {}
    for key in _CANDIDATE_KEYS:
        glyph = _glyph_of(key)
        if glyph and glyph not in table:
            table.setdefault(glyph, key)
        elif glyph:
            # first key wins for a duplicate glyph - keep the lowest
            # physical key so the mapping is stable across rebuilds
            if key < table[glyph]:
                table[glyph] = key
    _layout_table = table
    _layout_valid = True


def letter_key(wanted: int) -> int:
    """Physical key that TYPES ``wanted``'s letter on the active layout.

    ``wanted`` is a US-QWERTY-position constant (KEY_Q..KEY_Z are ASCII,
    so chr() gives the letter). Returns ``wanted`` itself when the layout
    types no such Latin letter (Cyrillic, Greek, ... keep the US position
    - it is the legend those boards still print) or when GLFW cannot name
    keys. Cached; the cache resets on window focus changes (a layout
    switch requires refocusing the app to take effect on the keyboard).
    """
    if wanted < rl.KEY_A or wanted > rl.KEY_Z:
        return wanted
    if not _layout_valid:
        _refresh_layout_table()
    return _layout_table.get(chr(wanted).lower(), wanted)


def key_pressed(consumer: object, key: int) -> bool:
    """Return one rising edge for ``consumer`` and ``key``."""
    if _focus_lost_or_resync():
        return False

    state_key = (consumer, key)
    down = rl.is_key_down(key)
    prev = _key_prev.get(state_key, False)
    _key_prev[state_key] = down
    return down and not prev


def mouse_pressed(consumer: object, button: int) -> bool:
    """Return one rising edge for ``consumer`` and ``button``."""
    if _focus_lost_or_resync():
        return False

    state_key = (consumer, button)
    down = rl.is_mouse_button_down(button)
    prev = _mouse_prev.get(state_key, False)
    _mouse_prev[state_key] = down
    _mouse_release_prev[state_key] = down
    return down and not prev


def mouse_released(consumer: object, button: int) -> bool:
    """Return one falling edge for ``consumer`` and ``button``.

    A release is reported only if that consumer previously observed the button
    down, so a button already up on the consumer's first query is not spurious.
    """
    if _focus_lost_or_resync():
        return False

    state_key = (consumer, button)
    down = rl.is_mouse_button_down(button)
    prev = _mouse_release_prev.get(state_key, False)
    _mouse_release_prev[state_key] = down
    return (not down) and prev
