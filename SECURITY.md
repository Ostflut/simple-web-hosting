# Security policy

## Supported status

This project is experimental. The documentation includes known, significant limitations; there is no guarantee of production security or response-time SLA. Security fixes may be developed for the current main branch, but older snapshots are not guaranteed to receive backports.

## Reporting vulnerabilities

**Do not publish vulnerabilities, credentials, private keys, tokens or proof-of-concept attacks in public GitHub issues.**

If the repository's **Security → Advisories → Report a vulnerability** option is available, use it for private coordinated disclosure. If it is unavailable, contact the maintainer privately using a contact method they have explicitly published on their GitHub profile. Do not assume GitHub issues are private.

Include affected component/version, impact, prerequisites, and steps to reproduce without exposing real credentials. Please allow time for investigation before making details public. No guaranteed response deadline is offered.

## Known security boundaries

- Storage monitoring is **not** a filesystem quota and cannot guarantee free space for Home Assistant.
- An add-on is not a complete network sandbox; trusted Node apps can potentially reach local services.
- Node runtime slots have no verified hard CPU, RAM, process or total disk caps.
- Publicly served files can expose secrets even if fetched from a private repository.
- Tunnel destinations, forwarded headers, mTLS, backups and certificate rotation require careful configuration and testing on the actual HAOS installation.
- Keep Home Assistant Protection mode enabled. Never expose the Supervisor or Home Assistant port 8123 as a shortcut.

Read the detailed [HAOS threat analysis](SICHERHEIT-HAOS.md), [static hosting guide](webhosting/README.md) and [Node runtime guide](node_runtime/README.md).
