"""
What a wait that ran out says about the processes it waited on: a
stopped one, a sleeping one and a working one read differently.
Lillecarl/pyterm#1019.
"""

from __future__ import annotations

import os
import signal
import subprocess
import time

import pytest

from pyterm_pytest.seats import what_the_tree_does


@pytest.fixture
def child():
    process = subprocess.Popen(["sleep", "30"])
    yield process
    process.kill()
    process.wait()


def state_of(pid: int) -> str:
    with open("/proc/%d/stat" % pid) as stat:
        return stat.read().rsplit(") ", 1)[1].split()[0]


def test_a_sleeping_process_reads_as_asleep(child):
    deadline = time.monotonic() + 5
    while state_of(child.pid) != "S":
        assert time.monotonic() < deadline, "sleep never slept"
        time.sleep(0.01)
    line = what_the_tree_does([child.pid])
    assert "sleep S," in line, line


def test_a_stopped_process_reads_as_stopped(child):
    os.kill(child.pid, signal.SIGSTOP)
    deadline = time.monotonic() + 5
    while state_of(child.pid) != "T":
        assert time.monotonic() < deadline, "the stop never landed"
        time.sleep(0.01)
    line = what_the_tree_does([child.pid])
    assert "sleep T," in line, line


def test_a_tree_with_nothing_left_says_so():
    assert what_the_tree_does([]) == "  no process is left"
