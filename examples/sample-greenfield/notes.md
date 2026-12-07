**Illustrative sample.** This is a hypothetical new app (an orders API with a small web frontend); the file paths and line numbers are made up to show the format. Nothing is deployed yet, so this is greenfield mode.

**Inputs:** 20 RPS expected at launch (about 200 concurrent users), 20x growth over 12 months, no data yet and about 100,000 new rows a month, a team of one, a $300 monthly budget, GDPR, users in Western Europe. Traffic shape (spiky), workload (read heavy) and headroom (50%) are the skill's defaults and should be confirmed with the user. Operations capacity was given as low. Postgres is the database engine. Instance counts and DB connections are unverified because RPS per instance was never measured.

**Not assessed:** pricing (the plan lists cost drivers only; check current provider pricing against the budget), and whether each named service is currently offered; the reviewer must confirm that before presenting a plan.
