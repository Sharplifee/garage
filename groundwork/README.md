# Groundwork (business teardown)

Give it a business website, or a plain company name, and it maps what runs that business online: member portal, booking, point of sale, payments, website platform and plugins, email and domain setup, outside systems it links to, social profiles, forms, contacts, and broken or exposed pages.

- Lives and runs on the Corpus HQ database as two functions: `teardown` (the scan and its page) and `resolve` (company name to website). Built Nov 27, 2026.
- `resolve` uses a free search lookup that is blocked from the database's network, so name lookup is unreliable. Website input works.
- Saving runs needs a table named `teardown_runs`. As of Nov 27, 2026 that table had not been created.
- To read the code, open those two functions in the Corpus HQ database project. They are not copied here because the only way to copy them today is by hand, and a hand copy of running code can carry mistakes.
