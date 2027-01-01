# Simple Web Hosting

**Self-host static websites from GitHub on Home Assistant OS.** Simple Web Hosting is an open-source Home Assistant add-on for serving static sites on existing hardware. A companion set of Node Web Runtime add-ons aims to support trusted Node.js and Next.js applications.

[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE) [![Python tests](https://github.com/Ostflut/simple-web-hosting/actions/workflows/tests.yml/badge.svg)](https://github.com/Ostflut/simple-web-hosting/actions/workflows/tests.yml) ![Platform: Home Assistant OS](https://img.shields.io/badge/platform-Home%20Assistant%20OS-blue) ![Status: Beta](https://img.shields.io/badge/status-beta-orange)

**Documentation:** [Deutsch](README.de.md) · [Static hosting guide (EN)](docs/STATIC-HOSTING.md) · [Node runtime guide (EN)](docs/NODE-RUNTIME.md) · [Security model (EN)](docs/SECURITY-MODEL.md) · [Detailed static hosting reference (DE)](webhosting/README.md) · [Detailed runtime reference (DE)](node_runtime/README.md) · [Roadmap](ROADMAP.md)

> **Beta / experimental:** This project is not yet a production-ready hosting platform. Some core static-hosting functionality has been exercised on real HAOS hardware, but the latest tunnel, mTLS, backup/restore and Node runtime changes still require end-to-end testing on the target system. Add-ons advertise version 1.0.0, but that version number does **not** imply production readiness.

## Why this project?

Home Assistant installations often run on hardware that could also serve small websites. Simple Web Hosting explores a way to publish prebuilt static assets from GitHub without running a separate web server or deployment service. The goal is to make self-hosting more approachable for makers and small projects while documenting the security trade-offs.

There are **no verified public download, installation, or dependency statistics** in this repository; no adoption claims are made here.

## Capabilities

| Component | Capabilities | Current limitations |
| --- | --- | --- |
| **Simple Web Hosting** | GitHub-based static site synchronization, multiple hostnames, periodic polling, configurable storage monitoring, optional external or integrated Cloudflare Tunnel | AMD64 only; static files only; storage monitoring is **not** a hard quota; cloudflared and updated networking require target-device tests |
| **Node Web Runtime** (four independent add-on slots) | Runs a trusted Node.js application from GitHub; optional build, health check, separate persistent data directory, proxy integration using mTLS | Not fully validated on HAOS; **not** an untrusted-code sandbox; no hard per-slot CPU, RAM, process, or disk limits |

The static-hosting add-on does not require host networking, Home Assistant API access or Supervisor API access. Keep **Protection mode enabled**. These options do not guarantee isolation from other services on the local network.

## Architecture

```mermaid
flowchart TD
  G[GitHub repositories] -->|Periodic Git synchronization| S[Static hosting add-on]
  G -->|npm install and build: trusted apps only| N[Node runtime add-ons: four slots]
  subgraph H[Home Assistant OS - AMD64]
    S -->|Optional mTLS reverse proxy| N
  end
  V[Website visitors] --> T[Configured Cloudflare Tunnel]
  T -->|Selected hostname| S
```

The diagram is conceptual. The external connector and integrated connector have different listener and header trust configurations; see the [detailed setup guide](webhosting/README.md). Nothing should be routed to the Home Assistant interface or Supervisor.

## Quick start: static website

[![Add this repository to Home Assistant](https://my.home-assistant.io/badges/hassio_repository.svg)](https://my.home-assistant.io/redirect/hassio_repository/?repository=https%3A%2F%2Fgithub.com%2FOstflut%2Fsimple-web-hosting)

The button opens Home Assistant's repository-add flow; it does not install or validate the add-ons automatically.

1. In Home Assistant, open **Settings → Add-ons → Add-on Store → ⋮ → Repositories**, and add `https://github.com/Ostflut/simple-web-hosting`.
2. Install **Simple Web Hosting**, configure at least one site, save, and start the add-on. Read its log for errors.
3. Put your built website (including an `index.html`) in a GitHub repository. Set the correct branch and folder in the configuration.
4. Configure a *specific* hostname and your chosen tunnel according to [the hosting guide](webhosting/README.md); verify the add-on's reachable internal address on your own HAOS installation. Do **not** expose Home Assistant port 8123 or the Supervisor.
5. Verify the website, TLS/tunnel configuration, and that no secrets are present in the published files.

Example add-on configuration:

```yaml
interval: 120
total_limit_gb: 40
reserve_gb: 50
download_timeout: 3600
sites:
  - domain: example.org
    repository: https://github.com/USER/REPO.git
    branch: main
    folder: dist
    limit_gb: 25
```

For a public GitHub repository omit `token`. For a private repository use a fine-grained GitHub token limited to **Contents: Read-only** on that repository; store it only in the protected add-on configuration, not in Git or a website. **Everything exported as website content becomes public, even when the source repository is private.** Never commit or publish credentials.

### Cloudflare Tunnel options

The hosting component documents two arrangements, which must not be mixed without following the migration instructions:

- **Separate cloudflared connector:** forwards a chosen hostname to the add-on's port 8080 on the add-on network. Internal DNS/forwarding must be confirmed on HAOS.
- **Integrated cloudflared connector:** uses a remote-managed Cloudflare Tunnel token and listens on `127.0.0.1:8080`. It changes how visitor IP headers are trusted. See [the detailed mTLS and tunnel migration steps](webhosting/README.md) before switching.

**Never** forward a tunnel hostname to Home Assistant, port 8123, the Supervisor, or an unrestricted wildcard target. A tunnel rule in another service can still expose Home Assistant, regardless of this add-on's settings.

## Storage and deployment safety

`total_limit_gb`, `reserve_gb` and optional per-site `limit_gb` track estimated persistent usage in **GiB**. They **do not enforce a filesystem quota**. A Git operation can write between measurements, and other processes can use disk simultaneously. A 256 MiB additional headroom is included, but neither configured limits nor reserved space are guaranteed. Do not rely on this as protection for a production HAOS installation.

Repositories are periodically checked in sequence. Old site releases are replaced after successful updates; deleted domain entries do not automatically remove their stored files. Large updates can temporarily require multiple copies. Git LFS is not supported in the described beta; LFS pointer detection can abort publication. There is no single-page-app fallback. Only allowed static file types are exported, and filters cannot detect secrets embedded in permitted HTML/JS/JSON files.

## Node.js and Next.js applications (experimental)

The separate Node Web Runtime add-ons are designed for **your own trusted application code**, not arbitrary third-party apps. Each slot has a distinct private `/data` directory. Applications need `package.json`, `package-lock.json`, `npm start`, and should listen on `127.0.0.1` using `process.env.PORT`. Runtime data belongs in `process.env.DATA_DIR`. The current proxy path requires mTLS certificates and configuration.

Node.js builds and application processes may access local networks and consume host resources. They have **no verified hard CPU/RAM/process/disk isolation**. Do not run untrusted repositories. Consult [runtime requirements](node_runtime/README.md), [proxy setup](webhosting/README.md) and [the HAOS threat analysis](SICHERHEIT-HAOS.md) before experimentation.

## Development and testing

[GitHub Actions](.github/workflows/tests.yml) runs the existing portable Python unit tests on pull requests and pushes to `main`. The CI job does **not** run the HAOS-specific container/Next.js integration scripts or verify the deployed tunnel, backups or hardware behavior.

The repository includes Python tests for synchronization, runtime behavior, fixtures, proxy certificates and restore handling.

```bash
python3 -m unittest discover -s tests -v
```

Tests do not replace real HAOS hardware validation. If reporting a bug, include the component, HAOS/Supervisor version, add-on version, configuration **with all credentials removed**, relevant redacted logs and reproducible steps.

## Contributing and security

Feedback, reproducible bug reports, documentation improvements and focused pull requests are welcome. Read [CONTRIBUTING.md](CONTRIBUTING.md) first. For security-sensitive issues, use the private reporting guidance in [SECURITY.md](SECURITY.md), **not** a public issue.

See [ROADMAP.md](ROADMAP.md) for pending validation and proposed improvements. Roadmap items are plans, not shipped or tested functionality.

## License

Project license: [MIT](LICENSE). Contributors should ensure they have the rights to license their contributions. Third-party dependencies and bundled tools retain their own licenses.
