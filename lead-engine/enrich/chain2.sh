#!/bin/bash
cd /srv/projects/lead-engine; export LE_HOME=$PWD
while pgrep -f "enrich/chain.sh" >/dev/null; do sleep 10; done
python3 engine/enrich.py fix
python3 engine/enrich.py clean
python3 engine/enrich.py push
(cd /srv/projects/radix && python3 bake.py radix-mockup radix-review)
