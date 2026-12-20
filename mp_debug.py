# Copyright (C) 2026 MangasMango (Stamatis Valis).
# All rights reserved. Proprietary and confidential — see LICENSE.
# Unauthorized copying, distribution or use is strictly prohibited.

"""Multiplayer flow debugger (issue #114 follow-up plan, Phase A).

A tiny in-process event log for the MP menu/game state machine. Enabled
with the `/mpdebug` console command (dev tool - never a cheat, never
gated). Every interesting transition calls `mp_debug.log(...)`, so when a
flow goes wrong the exact sequence is visible instead of guessed at:

    /mpdebug on
    ...reproduce the bug...
    /mpdebug dump       -> prints the last 200 events + transport
                           diagnostics (sent/recv/dropped counters,
                           room, pid, peers, ping)

Snapshots include: game state, menu state, MP role/connected/started,
pending role, signal emission/consumption, relay frames, full_sync and
delta arrivals. Values are trimmed to short ASCII - no relay URLs or
player names leak into logs.
"""

import time

CAP = 200
_events: list = []
_enabled = False


def enable(on=True):
    global _enabled
    _enabled = bool(on)
    if _enabled:
        _events.clear()
        log('debug', 'enabled')


def is_enabled():
    return _enabled


def log(kind: str, detail: str = '', **fields):
    """Append one event. Always safe - disabled logging is a no-op."""
    if not _enabled:
        return
    row = f'{time.perf_counter():9.3f} [{kind:<12}] {str(detail)[:60]}'
    if fields:
        row += '  ' + ' '.join(
            f'{k}={str(v)[:24]}' for k, v in fields.items())
    _events.append(row)
    if len(_events) > CAP:
        del _events[:len(_events) - CAP]
    _write_file(row)


# ── session file sink (AI-debug workflow) ────────────────────────────────
# Every MP session appends its full event stream + periodic world
# snapshots + crashes/teardowns to a per-client file, so a playtest
# produces evidence instead of a verbal bug report.

_file = None
_file_path = None


def start_file(role: str, log_dir=None) -> str:
    """Open this session's log file (~/.BTR/mplogs/<ts>-<role>.log) and
    switch the sink on. Returns the path. Keeps the newest 20 files."""
    global _file, _file_path, _enabled
    import os
    import time as _t
    base = log_dir or os.path.join(
        os.environ.get('APPDATA', os.path.expanduser('~')), 'BTR', 'mplogs')
    os.makedirs(base, exist_ok=True)
    _prune_old_logs(base)
    _file_path = os.path.join(
        base, f"{_t.strftime('%Y%m%d-%H%M%S')}-{role}.log")
    _file = open(_file_path, 'a', encoding='utf-8', buffering=1)
    _enabled = True
    _file.write(f'# session start {time.ctime()} role={role}\n')
    return _file_path


def _prune_old_logs(base: str, keep: int = 20):
    import os
    try:
        files = sorted(
            os.path.join(base, f) for f in os.listdir(base)
            if f.endswith('.log'))
        for path in files[:-keep]:
            os.remove(path)
    except OSError:
        pass


def _write_file(row: str):
    if _file is None:
        return
    try:
        _file.write(row + '\n')
    except OSError:
        pass


def raw(text: str):
    """Write an unstructured line (tracebacks, banners) into the file."""
    if _file is not None:
        try:
            _file.write(text.rstrip('\n') + '\n')
        except OSError:
            pass


def stop_file():
    """Close the session file (called on teardown)."""
    global _file, _file_path
    if _file is not None:
        try:
            _file.write(f'# session end {time.ctime()}\n')
            _file.close()
        except OSError:
            pass
    _file = None
    _file_path = None


def file_path() -> str | None:
    return _file_path


def dump(limit=60) -> list:
    """Return the most recent events (also printed by the console)."""
    return list(_events[-limit:])


def clear():
    _events.clear()
