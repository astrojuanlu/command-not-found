#!/usr/bin/python3

import fnmatch
import logging
import os
import sqlite3
import sys


import apt_pkg
apt_pkg.init()

# TODO:
# - add apt.conf.d snippet for download handling
# - add apt::update::post-invoke-success handler

component_priorities = {
    'main': 120,
    'universe': 100,
    'contrib': 80,
    'restricted': 60,
    'non-free': 40,
    'multiverse': 20,
}

# pkgnames in here are blacklisted


create_db_sql="""
           CREATE TABLE IF NOT EXISTS "commands" 
           (
            [cmdID] INTEGER PRIMARY KEY AUTOINCREMENT NOT NULL,
            [pkgID] INTEGER NOT NULL,
            [command] TEXT,
            FOREIGN KEY ([pkgID]) REFERENCES "pkgs" ([pkgID])
           );
           CREATE TABLE IF NOT EXISTS "packages"
           (
            [pkgID] INTEGER PRIMARY KEY AUTOINCREMENT NOT NULL,
            [name] TEXT,
            [version] TEXT,
            [component] TEXT,
            [priority] INTEGER
           );
           CREATE INDEX IF NOT EXISTS idx_commands_command ON commands (command);
"""

# FIXME:
# - add support for foreign arch in DB (add foreign commands if there
#   is not native command)
# - addd support for -backports: pkgname must be appended with /backports
#   and only be shown if there is no other command available
# - do not re-create the DB everytime, only if sources.list changed
# - add "last-mtime" into the DB, then we can skip all packages files
#   where the mtime is older and we only need to update the DB

class AptListsCollector:
    def __init__(self, rootdir):
        self.rootdir = rootdir
        self.primary_arch = apt_pkg.get_architectures()[0]
        self.total = 0
    def create(self, dbname):
        tmpdb = dbname+".tmp"
        with sqlite3.connect(tmpdb) as con:
            con.executescript(create_db_sql)
            self._fill_commands(con)
        # put in place
        os.rename(tmpdb, dbname)
    def _fill_commands(self, con):
        for root, _, files in os.walk(self.rootdir):
            for name in fnmatch.filter(files, "*Commands-*"):
                self._parse_single_commands_file(con, os.path.join(root, name))
        logging.info("processed %i packages" % self.total)
    def _parse_single_commands_file(self, con, name):
        with open(name) as fp:
            tagf = apt_pkg.TagFile(fp)
            # file empty
            if not tagf.step():
                return
            # read header
            suite=tagf.section["suite"]
            # FIXME: support backports
            if suite.endswith("-backports"):
                return
            component=tagf.section["component"]
            arch=tagf.section["arch"]
            # FIXME: add code for secondary arch handling!
            if arch != "all" and arch != self.primary_arch:
                return
            # step over the pkgs
            while tagf.step():
                self.total += 1
                pkgname=tagf.section["name"]
                # allow 
                if tagf.section.get("cnf-pkgname"):
                    pkgname = tagf.section["cnf-pkgname"]
                version=tagf.section.get("version", "")
                for command in tagf.section["commands"].split(","):
                    # see if we have the command already
                    already_in_db=con.execute(
                        """
                        SELECT packages.pkgID, name, version 
                        FROM commands 
                        INNER JOIN packages on packages.pkgID = commands.pkgID
                        WHERE commands.command=? AND packages.name=?;
                        """, (command, pkgname)).fetchone()
                    if already_in_db:
                        # we found a version that is higher what we have
                        # in the DB -> remove current, insert higher
                        if apt_pkg.version_compare(version, already_in_db[2]) > 0:
                            logging.debug("replacing exiting %s in DB (higher version)" % command)
                            con.execute(
                                """
                                DELETE FROM packages WHERE pkgID=?
                                """, (already_in_db[0],))
                            con.execute(
                                """
                                DELETE FROM commands WHERE pkgID=?
                                """, (already_in_db[0],))
                        else:
                            logging.debug("skipping %s from %s (lower/same version)" % (command, suite))
                            continue
                    logging.debug("adding %s from %s/%s (%s)" % (
                        command, pkgname, version, suite))
                    # insert new data
                    have_pkg = con.execute(
                        """
                        SELECT pkgID from packages WHERE name=?
                        """, (pkgname,)).fetchone()
                    if have_pkg:
                        pkg_id = have_pkg[0]
                    else:
                        priority = component_priorities[component]
                        priority += int(tagf.section.get("cnf-priority-bonus", "0"))
                        cur=con.execute(
                            """
                            INSERT INTO packages (name, version, component, priority) VALUES (?, ?, ?, ?);
                            """, (pkgname, version, component, priority))
                        pkg_id = cur.lastrowid
                    cur=con.execute(
                        """
                        INSERT INTO commands (command, pkgID) VALUES (?, ?);
                        """, (command, pkg_id))
        

if __name__ == "__main__":
    #logging.basicConfig(level=logging.DEBUG)
    if len(sys.argv) < 3:
        print("usage: %s <rootdir> <output-db-path>", sys.argv[0])
        print(" e.g.: %s ./dists commands.db", sys.argv[0])
        print(" e.g.: %s /var/lib/apt/lists/ /var/lib/command-not-found/commands.db", sys.argv[0])
        os.exit(1)
    col = AptListsCollector(sys.argv[1])
    col.create(sys.argv[2])
