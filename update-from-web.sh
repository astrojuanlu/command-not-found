#!/bin/sh

set -e

cd AptListsCollector

# the commands-not-found data is currently extracted here
scp -r nusakan.canonical.com:~mvo/cnf-extractor/command-not-found-extractor/dists/ .
find dists/ -name "*.xz" -o -name "*.gz" | xargs rm -f

# strip off version information - this will be outdated anyway
# (this entire thing goes away once Commands-* is stored on the
#  archive server)
find dists/ -name "Commands-*" -exec sed -i '/^version:/d' {} \;

./collector.py commands.db ./dists/*/*/*/Commands-*
