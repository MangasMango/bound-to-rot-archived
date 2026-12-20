# Copyright (C) 2026 MangasMango (Stamatis Valis).
# All rights reserved. Proprietary and confidential — see LICENSE.
# Unauthorized copying, distribution or use is strictly prohibited.

"""Regression tests for item/depth progression and incompatible save handling."""

import json
from pathlib import Path
from unittest import mock

from core.anima_gen import effective_level
from entities.progression import Character, CharacterManager
from entities.zombies import enemy_evasion
from systems.combat import skeleton_accuracy


def test_new_save_starts_at_level_1_with_empty_xp():
    """Leveling returned with issue #31: a fresh character is level 1, 0 XP."""
    data = Character('fresh', 'Fresh', 'knight').to_dict()
    assert data['level'] == 1
    assert data['xp'] == 0


def test_old_format_save_starts_fresh_without_crashing(tmp_path):
    old_path = tmp_path / 'characters.json'
    old_path.write_text(json.dumps({
        'characters': [{'id': 'old', 'name': 'Old', 'looks': 'knight', 'xp': 999}],
    }))
    with mock.patch('entities.progression.CHARS_PATH', str(old_path)):
        manager = CharacterManager()
    assert manager.characters == []
    assert manager.active is None


def test_monster_difficulty_and_item_level_are_driven_by_depth():
    shallow, deep = effective_level(1), effective_level(30)
    assert deep > shallow
    assert enemy_evasion('skeleton', deep) > enemy_evasion('skeleton', shallow)
    assert skeleton_accuracy(deep) > skeleton_accuracy(shallow)
