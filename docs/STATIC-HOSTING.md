# Static website hosting — English guide

> **Experimental:** These instructions summarize the current repository. The detailed [German static-hosting documentation](../webhosting/README.md) remains the authoritative source for configuration nuances and migration precautions. Test on your own Home Assistant OS machine.

## Purpose and boundaries

Simple Web Hosting serves **prebuilt static files** from GitHub on AMD64 Home Assistant OS. It does not execute server-side code. The add-on does not request host networking or Home Assistant/Supervisor API access. Keep **Protection mode enabled**. These settings alone are not complete network isolation.

For executable applications, see the separate [Node Runtime guide](NODE-RUNTIME.md); do not expect PHP, Python or Node.js processes to run inside the static hosting add-on.

## Installation

1. Add `https://github.com/Ostflut/simple-web-hosting` as a custom repository in the Home Assistant Add-on Store.
2. Install **Simple Web Hosting**.
3. Configure the Git repository, branch, folder and domain for each site.
4. Save, start the add-on and inspect its logs.
5. Connect an explicitly selected public hostname through a properly configured Cloudflare Tunnel. Confirm the internal address on your own system.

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

The folder must include a built `index.html`. Use `.` for the repository root. Sites are polled sequentially. The add-on publishes selected static file types using `git archive`. It does not offer a single-page-app routing fallback or support Git LFS in the described beta.

**Private GitHub repositories:** Use a fine-grained token scoped to that repository with **Contents: Read-only** permission. Never commit tokens to Git or embed them in published content. Even when the repository is private, **published files are public**; allowed HTML, JavaScript and JSON may contain secrets the file filter cannot detect.

## Tunnel modes

- **Separate cloudflared connector:** Routes an individual hostname to `http://ADDON_HOSTNAME:8080` in the add-on network. The add-on does not trust forwarded visitor-IP headers as authentication.
- **Integrated cloudflared connector:** Uses `cloudflared_token` for a **remote-managed** Cloudflare Tunnel. Public hostname targets use `http://127.0.0.1:8080` in this mode. Header trust and listener behavior differ.

These are alternative configurations, **not interchangeable instructions**. Read the [detailed mTLS and integrated tunnel setup and migration guide](../webhosting/README.md) before switching. Back up affected add-ons, understand certificate requirements, stop the old connector before switching the same tunnel, and validate changes on HAOS. Never route a public hostname to Home Assistant, port 8123, the Supervisor or a wildcard backend.

## Storage monitoring is not a quota

`total_limit_gb`, `reserve_gb` and optional per-site `limit_gb` use **GiB** (1 GiB = 1024³ bytes). Defaults are 40 GiB monitored total and 50 GiB reserved. `total_limit_gb: 0` uses free-space-based automatic calculation; `limit_gb: 0` means no additional per-site cap. A 256 MiB extra safety margin is included.

**This is not a hard filesystem quota.** Git can write between measurements and other services may consume space concurrently. Neither configured limit nor reserve is guaranteed. Updates may temporarily consume space for existing, new and temporary Git/release data. Removed domain entries retain stored data unless cleaned up separately. Do not use this feature as guaranteed protection for production HAOS.

## Current testing status and troubleshooting

Basic static-site behavior has been tested on real HAOS, but the latest restore permission repair, integrated tunnel, mTLS and full target-device migration still require verification. A reported restore-access failure was confirmed on HAOS, but the repair must be revalidated.

Run the portable unit tests with `python3 -m unittest discover -s tests -v`. Check the add-on logs, source repository permissions, branch, build folder and hostname when diagnosing a site. Unknown hostnames receive HTTP 404. See [the complete German reference](../webhosting/README.md) for precise caveats and certificate rotation.
