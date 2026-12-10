#!/bin/bash
cd /srv/projects/lead-engine; export LE_HOME=$PWD
while pgrep -f "engine/enrich.py crawl" >/dev/null; do sleep 5; done
python3 engine/enrich.py clean
(cd /srv/projects/radix && python3 bake.py radix-mockup radix-review)
python3 engine/enrich.py owners
python3 engine/enrich.py push
(cd /srv/projects/radix && python3 bake.py radix-mockup radix-review)
