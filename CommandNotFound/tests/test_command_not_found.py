#!/usr/bin/python

import json
#import logging
#logging.basicConfig(level=logging.DEBUG)
import os
import shutil
import tempfile
import unittest

import CommandNotFound.CommandNotFound as CommandNotFound_Module
from CommandNotFound.CommandNotFound import (
    CommandNotFound,
    SqliteDatabase,
)
from CommandNotFound.db.creator import DbCreator

test_specs = [
"""
test: single snap advise
snaps: spotify/1.0:x-spotify
with: x-spotify
Command 'x-spotify' not found, but can be installed with:
sudo snap install spotify
""",
"""
test: mixed advise, single snap
debs: aws/1.0:x-aws,other-cmd
snaps: aws-cli/2.0:x-aws
with: x-aws
Command 'x-aws' not found, but can be installed with:
sudo snap install aws-cli  # version 2.0, or
sudo apt  install aws      # version 1.0
See 'snap info aws-cli' for additional versions.
""",
"""
test: mixed advise, multi-snap
debs: aws/1.0:x-aws,other-cmd
snaps: aws-cli/2.0:x-aws;aws-cli-compat/0.1:x-aws
with: x-aws
Command 'x-aws' not found, but can be installed with:
sudo snap install aws-cli         # version 2.0, or
sudo snap install aws-cli-compat  # version 0.1
sudo apt  install aws             # version 1.0
See 'snap info <snapname>' for additional versions.
""",
"""
test: single advise deb
debs: pylint/1.0:x-pylint
with: x-pylint
Command 'x-pylint' not found, but can be installed with:
sudo apt install pylint
""",
"""
test: multi advise debs
debs: vim/1.0:x-vi;neovim/2.0:x-vi
with: x-vi
Command 'x-vi' not found, but can be installed with:
sudo apt install vim     # version 1.0, or
sudo apt install neovim  # version 2.0
""",
"""
test: fuzzy advise debs only
debs: vim/1.0:x-vi;neovim/2.0:x-vi
with: x-via
Command 'x-via' not found, did you mean:
  command 'x-vi' from deb vim (1.0)
  command 'x-vi' from deb neovim (2.0)
Try: sudo apt install <deb name>
""",
"""
test: single advise snaps
snaps: spotify/1.0:x-spotify
with: x-spotify
Command 'x-spotify' not found, but can be installed with:
sudo snap install spotify
""",
"""
test: multi advise snaps
snaps: foo1/1.0:x-foo;foo2/2.0:x-foo
with: x-foo
Command 'x-foo' not found, but can be installed with:
sudo snap install foo1  # version 1.0, or
sudo snap install foo2  # version 2.0
See 'snap info <snapname>' for additional versions.
""",
"""
test: mixed fuzzy advise
debs: aws/1.0:x-aws,other-cmd
snaps: aws-cli/2.0:x-aws
with: x-awsX
Command 'x-awsX' not found, did you mean:
  command 'x-aws' from snap aws-cli (2.0)
  command 'x-aws' from deb aws (1.0)
See 'snap info <snapname>' for additional versions.
""",
"""
test: many mispellings just prints a summary
debs: lsa/1.0:lsa;lsb/1.0:lsb;lsc/1.0:lsc;lsd/1.0:lsd;lsd/1.0:lsd;lse/1.0:lse;lsf/1.0:lsf;lsg/1.0:lsg;lse/1.0:lsh;lse/1.0:lsh;lsi/1.0:lsi;lsj/1.0:lsj;lsk/1.0:lsk;lsl/1.0:lsl;lsm/1.0:lsm;lsn/1.0:lsn;lso/1.0:lso
with: lsx
Command 'lsx' not found, but there are 17 similar ones.
""",
"""
test: single classic snap advise
snaps: go/1.26:x-go
confinement: go=classic
with: x-go
Command 'x-go' not found, but can be installed with:
sudo snap install go --classic
""",
"""
test: multi snap advise, mixed confinement
snaps: snap-a/1.0:x-cmd;snap-b/2.0:x-cmd
confinement: snap-a=classic;snap-b=strict
with: x-cmd
Command 'x-cmd' not found, but can be installed with:
sudo snap install snap-a --classic  # version 1.0, or
sudo snap install snap-b  # version 2.0
See 'snap info <snapname>' for additional versions.
""",
"""
test: mixed deb and classic snap advise
debs: aws/1.0:x-aws,other-cmd
snaps: go/1.26:x-aws
confinement: go=classic
with: x-aws
Command 'x-aws' not found, but can be installed with:
sudo snap install go  --classic  # version 1.26, or
sudo apt  install aws  # version 1.0
See 'snap info go' for additional versions.
""",
"""
test: snap with strict alternative channel
snaps: microk8s/1.36:x-microk8s
confinement: microk8s=classic
channels: microk8s=1.36-strict/stable|strict,1.35-strict/stable|strict
with: x-microk8s
Command 'x-microk8s' not found, but can be installed with:
sudo snap install microk8s --channel=1.36-strict/stable
See 'snap info microk8s' for additional versions.
""",
"""
test: classic snap without confinement field, backward compat
snaps: go/1.26:x-go
with: x-go
Command 'x-go' not found, but can be installed with:
sudo snap install go
""",
]
        

class MockAptDB:
    def __init__(self):
        self._db = {}
    def lookup(self, command):
        return self._db.get(command, [])

   
class CommandNotFoundOutputTest(unittest.TestCase):

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()
        self.mock_db()
        self.cnf = CommandNotFound()
        self.cnf.snap_cmd = os.path.join(self.tmpdir, "mock-snap-cmd-%i")
        # FIXME: add this to the test spec to test the outputs for uid=0/1000
        #        and for sudo/no-sudo
        self.cnf.euid = 1000
        self.cnf.user_can_sudo = True

    def tearDown(self):
        shutil.rmtree(self.tmpdir)

    def mock_db(self):
        """Create an empty database and point c-n-f to it."""
        self.tmpdir = tempfile.mkdtemp()
        mock_commands_file = os.path.join(self.tmpdir, "Commands-all")
        with open(mock_commands_file, "w"):
            pass
        col = DbCreator([mock_commands_file])
        col.create(os.path.join(self.tmpdir, "test.db"))
        CommandNotFound_Module.dbpath = os.path.join(self.tmpdir, "test.db")

    def set_mock_snap_cmd_json(self, json):
        with open(self.cnf.snap_cmd, "w") as fp:
            fp.write("""#!/bin/sh
set -e

echo '%s'
""" % json)
        os.chmod(self.cnf.snap_cmd, 0o755)

    def test_from_table(self):
        for i, spec in enumerate(test_specs):
            self._test_spec(spec)
        
    def _test_spec(self, spec):
        # setup
        self.cnf.db = MockAptDB()
        self.set_mock_snap_cmd_json(json.dumps([]))
        self.cnf.output_fd = open(os.path.join(self.tmpdir, "output"), "w")
        # read spec
        lines = spec.split("\n")
        test = "unkown test"
        snap_specs = []       # list of (name, ver, [cmds])
        confinement_map = {}  # snap name -> confinement string
        channels_map = {}     # snap name -> list of {"Name", "Confinement"}
        for i, line in enumerate(lines):
            if line.startswith("debs: "):
                debs = line[len("debs: "):].split(";")
                for deb in debs:
                    l = deb.split(":")
                    name, ver = l[0].split("/")
                    cmds = l[1].split(",")
                    for cmd in cmds:
                        if not cmd in self.cnf.db._db:
                            self.cnf.db._db[cmd] = []
                        self.cnf.db._db[cmd].append( (name, ver, "main") )
            if line.startswith("snaps: "):
                snaps = line[len("snaps: "):].split(";")
                for snap in snaps:
                    l = snap.split(":")
                    name, ver = l[0].split("/")
                    cmds = l[1].split(",")
                    snap_specs.append((name, ver, cmds))
            if line.startswith("confinement: "):
                for entry in line[len("confinement: "):].split(";"):
                    name, conf = entry.split("=", 1)
                    confinement_map[name] = conf
            if line.startswith("channels: "):
                rest = line[len("channels: "):]
                snap_name, channel_list = rest.split("=", 1)
                channels_map[snap_name] = []
                for ch in channel_list.split(","):
                    ch_name, ch_conf = ch.split("|", 1)
                    channels_map[snap_name].append(
                        {"Name": ch_name, "Confinement": ch_conf})
            if line.startswith("test: "):
                test = line[len("test: "):]
            if line.startswith("with: "):
                cmd = line[len("with: "):]
                break
        # build mock snap JSON from collected specs
        mock_json = []
        for name, ver, cmds in snap_specs:
            for cmd_item in cmds:
                entry = {"Snap": name, "Command": cmd_item, "Version": ver}
                if name in confinement_map:
                    entry["Confinement"] = confinement_map[name]
                if name in channels_map:
                    entry["Channels"] = channels_map[name]
                mock_json.append(entry)
        self.set_mock_snap_cmd_json(json.dumps(mock_json))
        expected_output = "\n".join(lines[i+1:])
        # run test
        self.cnf.advise(cmd)
        # validate
        with open(self.cnf.output_fd.name) as fp:
            output = fp.read()
        self.assertEqual(output, expected_output, "test '%s' broken" % test)
        # cleanup
        self.cnf.output_fd.close()
        

class RegressionTestCase(unittest.TestCase):

    def test_lp1130444(self):
        tmpdir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmpdir)

        mock_commands_file = os.path.join(tmpdir, "Commands-all")
        with open(mock_commands_file, "w"):
            pass
        col = DbCreator([mock_commands_file])
        col.create(os.path.join(tmpdir, "test.db"))
        db = SqliteDatabase(os.path.join(tmpdir, "test.db"))
        self.assertEqual(db.lookup("foo\udcb6"), [])
