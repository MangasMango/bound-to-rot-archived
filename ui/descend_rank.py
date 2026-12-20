# Copyright (C) 2026 MangasMango (Stamatis Valis).
# All rights reserved. Proprietary and confidential — see LICENSE.
# Unauthorized copying, distribution or use is strictly prohibited.

"""Fallout-style rank words for the DESCEND attribute display (owner wording)."""

from entities.descend import ATTR_CAP

RANK_WORDS = (
    'Cowardly', 'Awful', 'Poor', 'Fair', 'Decent', 'Good',
    'Great', 'Excellent', 'Exceptional', 'Heroic', 'Godly',
)


def rank_word(value: int) -> str:
    """Word ladder for a (hard-capped) attribute value 0-10."""
    value = max(0, min(ATTR_CAP, int(value)))
    return RANK_WORDS[value]
