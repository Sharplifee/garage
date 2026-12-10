# Lead engine: where this copy came from

Copied on Dec 9, 2026 from the running copy on the cloud computer at `/srv/projects/lead-engine`. Code only. Lead data, screenshots, logs and the key files stay out (see `.gitignore`).

Changed since the Nov 23, 2026 version in `Sharplifee/lead-engine`:

- `engine/judge_gem.py`, `engine/nightly.sh`, `engine/sync.py` were edited.
- `engine/enrich.py` is new: for every lead it reads the business's own site for emails, profile links, owner names and start year.
- `engine/deep.py` is new: a web-search model looks each business up across the open web for owner, open or closed, profiles and real website.
- `enrich/chain.sh` and `enrich/chain2.sh` are new: they run the steps above in order.

The nightly order is in `engine/nightly.sh`. Keys are fetched at run time by `engine/keys.py`.

The running copy on the cloud computer still points at the old `Sharplifee/lead-engine` project and its Dec 9 changes were never saved there. Save future changes here.
