# Each check runs in a fresh interpreter: other test modules replace PyQt6 modules
# in sys.modules, and these need real local sockets and a real import of util.
import os
import subprocess
import sys
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[3]

PRELUDE = '''
import sys, uuid
from PyQt6.QtCore import QCoreApplication
from PyQt6.QtNetwork import QLocalServer
from artisanlib import instances
app = QCoreApplication(sys.argv[:1])
guid = uuid.uuid4().hex
def listen(name):
    server = QLocalServer()
    assert server.listen(name)
    return server
'''


def run(code:str, **env:str) -> str:
    environment = dict(os.environ, PYTHONPATH=str(SRC), **env)
    result = subprocess.run([sys.executable, '-c', code], cwd=SRC, env=environment,
        capture_output=True, text=True, timeout=60, check=False)
    assert result.returncode == 0, result.stderr
    return result.stdout.strip()


def test_primary_slot_is_offered_when_nothing_runs() -> None:
    run(PRELUDE + "assert instances.next_free_instance(guid) == ''")


def test_skips_running_windows() -> None:
    run(PRELUDE + '''
primary = listen(guid)
second = listen(guid + '2')
assert instances.next_free_instance(guid) == '3'
second.close()
assert instances.next_free_instance(guid) == '2'
''')


def test_returns_none_when_all_slots_are_taken() -> None:
    run(PRELUDE + '''
servers = [listen(guid + slot) for slot in instances.INSTANCE_SLOTS]
assert instances.next_free_instance(guid) is None
''')


def test_child_environment_names_the_window() -> None:
    run(PRELUDE + '''
assert instances.child_environment('3')['ARTISAN_INSTANCE'] == '3'
assert 'ARTISAN_INSTANCE' not in instances.child_environment('')
''', ARTISAN_INSTANCE='2')


def test_command_from_frozen_app_is_the_executable() -> None:
    run(PRELUDE + '''
sys.frozen = True
sys.executable = '/x/artisan.app/Contents/MacOS/artisan'
assert instances.launch_command() == ['/x/artisan.app/Contents/MacOS/artisan']
''')


def test_command_from_source_reruns_the_script() -> None:
    run(PRELUDE + '''
sys.argv = ['artisan.py', 'roast.alog']
assert instances.launch_command() == [sys.executable, 'artisan.py']
''')


@pytest.mark.parametrize(('env', 'name'), [('', 'Artisan'), ('2', 'Artisan-2'), ('../2 ', 'Artisan-2')])
def test_instance_has_its_own_application_name(env:str, name:str) -> None:
    assert run('from artisanlib import util; print(util.application_name)', ARTISAN_INSTANCE=env) == name


def test_second_click_before_the_child_listens_takes_another_slot() -> None:
    run(PRELUDE + '''
class Child:
    status = None
    def poll(self):
        return self.status
children = []
def popen(*args, **kwargs):
    children.append(Child())
    return children[-1]
instances.subprocess.Popen = popen
primary = listen(guid)
assert instances.next_free_instance(guid) == '2'
instances.start_window('2')
assert instances.next_free_instance(guid) == '3'  # window 2 is still starting
children[0].status = 0  # it has quit
assert instances.next_free_instance(guid) == '2'
''')


AUTOSAVE = '''
import sys
from unittest.mock import MagicMock
from artisanlib.main import ApplicationWindow
window = MagicMock()
window.qmc.autosaveflag = 1
window.qmc.autosavepath = sys.argv[1]
window.qmc.autosaveprefix = 'roast'
window.qmc.autosaveimage = False
window.generateFilename.return_value = 'roast_26-12-16_0900.alog'
window.getProfile.return_value = {'title': sys.argv[2]}
ApplicationWindow.automaticsave(window)
'''


def test_windows_do_not_overwrite_each_others_autosave(tmp_path:Path) -> None:
    for window in ('', '2', '3', ''):  # the last one re-saves its own roast
        environment = dict(os.environ, PYTHONPATH=str(SRC), ARTISAN_INSTANCE=window, QT_QPA_PLATFORM='offscreen')
        result = subprocess.run([sys.executable, '-c', AUTOSAVE, str(tmp_path), window or '1'], cwd=SRC,
            env=environment, capture_output=True, text=True, timeout=120, check=False)
        assert result.returncode == 0, result.stderr
    assert sorted(p.name for p in tmp_path.iterdir()) == [
        'roast_26-12-16_0900.alog', 'roast_26-12-16_0900_w2.alog', 'roast_26-12-16_0900_w3.alog']
