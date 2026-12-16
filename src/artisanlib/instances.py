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


def next_free_instance(app_guid:str) -> str|None:
    """First slot with no running window, or None if all are taken.

    app_guid is the single-instance key of the primary window. Starting a second
    process on a taken slot would open ArtisanViewer instead of a full window.
    """
    for slot in INSTANCE_SLOTS:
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


def launch_command() -> list[str]:
    if getattr(sys, 'frozen', False):
        return [sys.executable]
    return [sys.executable, sys.argv[0]]


def start_window(slot:str) -> None:
    subprocess.Popen(launch_command(), env=child_environment(slot), start_new_session=True) # pylint: disable=consider-using-with
