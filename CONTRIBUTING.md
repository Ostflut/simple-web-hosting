# Contributing to Simple Web Hosting

Thank you for considering a contribution. The project is experimental, especially the Node runtime and networking/security integrations.

## Before opening a pull request

1. Check existing issues and read the relevant component documentation.
2. Open an issue for significant functionality changes so the scope can be discussed.
3. Keep changes small and focused; include documentation and regression tests where practical.
4. Explain what you changed, why it is necessary, how to reproduce the original behavior and how you tested it.
5. Distinguish automated tests, container tests and **real Home Assistant OS hardware** validation. Do not claim hardware validation without having performed it.

## Local checks

```bash
python3 -m unittest discover -s tests -v
```

Please do not commit GitHub access tokens, Cloudflare tunnel tokens, private keys, TLS bundles, backups or other secret configuration values. Replace secrets and identifying values in logs before posting.

## Security-sensitive changes

See [SECURITY.md](SECURITY.md). Do not publish working exploit details or credentials in a public issue. Changes affecting proxy headers, network isolation, disk limits, mTLS, backup restoration or executable builds require particularly careful review and real-device validation.

By submitting a contribution, you confirm that you have the right to submit it under the repository's MIT license. Third-party code must retain its required notices and license terms.
