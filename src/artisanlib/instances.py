#
# ABOUT
# Additional full Artisan windows (File > New Window). Each window is its own
# process with its own settings, selected by ARTISAN_INSTANCE (see util.py).
#
# LICENSE
# This program or module is free software: you can redistribute it and/or modify
# it under the terms of the GNU Affero General Public License as
# published by the Free Software Foundation, either version 3 of the
# License, or (at your option) any later version.

import os
import subprocess
import sys
from typing import Final

from PyQt6.QtNetwork import QLocalSocket

# '' is the primary window; a window keeps its settings from one launch to the next
INSTANCE_SLOTS: Final[tuple[str, ...]] = ('', '2', '3', '4')


# windows started by this process, by slot: a child is not listening until it has finished starting
_started:dict[str, 'subprocess.Popen[bytes]'] = {}


def next_free_instance(app_guid:str) -> str|None:
    """First slot with no running window, or None if all are taken.

    app_guid is the single-instance key of the primary window. Starting a second
    process on a taken slot would open ArtisanViewer instead of a full window.
    """
    for slot in INSTANCE_SLOTS:
        child = _started.get(slot)
        if child is not None and child.poll() is None:
            continue
        socket = QLocalSocket()
        socket.connectToServer(app_guid + slot)
        running = socket.waitForConnected(500)
        socket.abort()
        if not running:
            return slot
    return None


def child_environment(slot:str) -> dict[str, str]:
    env = dict(os.environ)
    env.pop('ARTISAN_INSTANCE', None)
    if slot:
        env['ARTISAN_INSTANCE'] = slot
    # a frozen app starting itself must not inherit the parent's unpack state
    env['PYINSTALLER_RESET_ENVIRONMENT'] = '1'
    return env


def window_filename(filename:str, suffix:str) -> str:
    """Autosave name of an additional window: windows share folder, prefix and batch counter."""
    if not suffix:
        return filename
    root, extension = os.path.splitext(filename)
    return f'{root}_w{suffix}{extension}'


def launch_command() -> list[str]:
    if getattr(sys, 'frozen', False):
        return [sys.executable]
    return [sys.executable, sys.argv[0]]


def start_window(slot:str) -> None:
    _started[slot] = subprocess.Popen(launch_command(), env=child_environment(slot), start_new_session=True) # pylint: disable=consider-using-with
