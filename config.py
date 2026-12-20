# Copyright (C) 2026 MangasMango (Stamatis Valis).
# All rights reserved. Proprietary and confidential — see LICENSE.
# Unauthorized copying, distribution or use is strictly prohibited.

"""Single source of truth for project-root-relative paths."""
import os

PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(PROJECT_ROOT, 'assets')

# Boot resolution - the window opens at this size and can be resized freely;
# the game renders at the current window size (no fixed virtual canvas).
SCREEN_W = 1280
SCREEN_H = 720
