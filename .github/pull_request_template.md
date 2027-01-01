## What this changes

<!-- One or two plain sentences. -->

## Checked

- [ ] No real personal details in the change, the cases or this text
- [ ] A rule change is in `src/piistrip/rules.json` only, and `node scripts/update-cases.mjs` was run in `web/`
- [ ] A new case shows it, and the case fails without the change
- [ ] `pytest --cov`, `ruff check`, `mypy`, and in `web/`: `npm test`, `npm run lint`, `npm run types`
- [ ] No AI model, no network code, no new dependency
