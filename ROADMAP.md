# Roadmap and validation status

This is a planning document, **not** a feature guarantee or release commitment.

## Existing work described in the repository

- Static GitHub website synchronization and multiple hostnames.
- Storage monitoring with explicitly documented limitations (not a hard quota).
- Optional Cloudflare Tunnel configurations and mTLS-related proxy changes.
- Four independent Node Web Runtime add-on slots for trusted apps, plus Python tests and example fixtures.

Some changes above have not been fully validated on the target Home Assistant OS installation. Read the component docs before enabling them.

## Priorities before recommending production use

- [ ] End-to-end test the latest static-hosting build and both tunnel configurations on the target HAOS system.
- [ ] Validate mTLS, browser requests, client IP handling, WebSocket paths and certificate rotation.
- [ ] Validate the Node runtime slots on HAOS, including Next.js, upgrades and health-check behavior.
- [ ] Test Home Assistant backups and restoration with the latest filesystem permission repair paths.
- [ ] Document operational limits and recovery procedures based on observed tests.
- [ ] Expand automated regression coverage for failures and unsafe inputs.

## Possible later improvements

- [ ] Assess Git LFS and an optional separate local media folder (previously proposed for 1.1).
- [ ] Investigate stronger per-app isolation and resource accounting; current add-on configuration does not provide hard per-slot quotas.
- [ ] Publish verified examples and screenshots of real installations.
- [ ] Improve English translations of the deeper technical documentation.

Issues and pull requests with reproducible evidence are welcome. Scope and priorities may change.
