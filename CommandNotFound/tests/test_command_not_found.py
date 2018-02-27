#!/usr/bin/python

import os
import shutil
import tempfile
import unittest

from CommandNotFound.CommandNotFound import SqliteDatabase
from AptListsCollector.collector import AptListsCollector


class RegressionTestCase(unittest.TestCase):

    def test_lp1130444(self):
        tmpdir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmpdir)
        
        col = AptListsCollector(tmpdir)
        col.create(os.path.join(tmpdir, "test.db"))
        db = SqliteDatabase(os.path.join(tmpdir, "test.db"))
        self.assertEqual(db.lookup("foo\udcb6"), [])
