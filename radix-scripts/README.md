# Radix scripts

Copied on Dec 9, 2026 from the cloud computer at `/srv/projects/radix`. They lean on `lead-engine/engine/keys.py` for keys.

- `find_owners_sites.py` finds the owner or decision maker from the business's own public pages. A name is kept only if it appears word for word on the page.
- `find_contacts.py` asks the Radix backend to find who to ask for, one business at a time.
- `recheck_links.py` re-checks leads marked no-website, Facebook-only or Instagram-only for a real site hiding in a bio link or link page.
- `dec14_ig_refresh.py` is a one-time run set for Dec 14, 2026 that reads Instagram bios and then re-runs the two finders.
- `bake.py` merges the latest research into the Radix app page and publishes it.
- `deploy_page.py` and `deploy_site.py` publish the page and the app to Vercel.
- `patch1.py` and `bake_patch.py` are one-time edits from Dec 9, 2026, kept for the record.

Not copied: logs, backups, and the `ios` folder (app build scripts).
