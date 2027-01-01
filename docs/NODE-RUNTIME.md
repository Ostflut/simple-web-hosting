# Node Web Runtime — English guide

> **Experimental and unvalidated on target HAOS:** The Node Web Runtime is intended only for **code you own and trust**. It is not a sandbox for running arbitrary third-party GitHub projects. The [German runtime guide](../node_runtime/README.md) documents additional operational details.

## Design

There are four separately installable runtime add-on slots, each with a separate private `/data` directory and process. They share the HAOS host and may still reach other services over the network. **There are no verified hard per-slot CPU, RAM, process-count or total disk quotas.** Host resource exhaustion can affect Home Assistant.

No Docker socket or Home Assistant/Supervisor API permissions are requested; keep **Protection mode enabled**. This does not constitute a complete network sandbox.

Each application is fetched from a GitHub branch and built with `npm ci`, followed by `npm run build` if defined. The startup command is `npm start`. Apps should provide a fast unauthenticated health endpoint. A new process must pass its health check before the reverse proxy switches traffic; that does not prove all functionality works.

## Application contract

- Include `package.json`, `package-lock.json` and an `npm start` script.
- Listen on `127.0.0.1` using `process.env.PORT`; do not open extra ports. This is a contract, not enforced isolation against malicious code.
- Store SQLite databases, uploads and mutable data under `process.env.DATA_DIR`, not the read-only release directory.
- `X-Forwarded-For` may be trusted only if the direct peer is `127.0.0.1` **and** `X-Runtime-Proxy-Token` matches `RUNTIME_PROXY_TOKEN`; reject unparseable visitor addresses. Do not log the token.
- The build must work with the bundled Node version on AMD64 Alpine Linux. The runtime does not automatically support Dockerfile, Compose, Yarn, pnpm, Git LFS or Git submodules.

## Example add-on options

```yaml
repository: https://github.com/USER/REPO.git
branch: main
token: ''
interval: 300
health_path: /health
proxy_tls: PASTE_CONTENTS_OF_RUNTIME1_BUNDLE
environment:
  - SESSION_SECRET=REPLACE_WITH_STRONG_RANDOM_SECRET
```

A public repository needs no GitHub token. For private repositories use a fine-grained GitHub token restricted to **Contents: Read-only** for that repository. Treat the add-on configuration and backups as sensitive: they contain tokens, application environment values and mTLS bundles.

By default, application variables may also be available to `npm ci` and build scripts. The optional `build_environment` setting can explicitly select a comma-separated list of environment variable **names** for build-time exposure, or `-` for none. This behavior and the trust boundary require verification on HAOS. Only build trusted dependencies.

## Proxy and certificates

After installation, configure the hosting add-on to proxy the application's selected domain:

```yaml
proxy_sites:
  - domain: app.example.org
    addon_hostname: 12345678-node-web-runtime
    port: 8080
    tls_server_name: runtime1.internal
```

Replace `12345678` with the actual Home Assistant add-on repository identifier; confirm the internal DNS name. Each runtime requires mTLS and a slot-specific certificate bundle. Create bundles with `python3 scripts/create-proxy-certificates.py /path/to/new/private/directory` on a trusted POSIX machine with Python 3 and OpenSSL. **Never commit or log the generated keys, CA or bundles.** Enter the `hosting.bundle` content as hosting `proxy_tls`, and `runtime1.bundle` to `runtime4.bundle` into their corresponding slots; use matching `tls_server_name` values.

**Do not switch existing installations without reading the full [migration instructions](../webhosting/README.md).** The tunnel migration causes downtime. Certificates expire after 365 days and require coordinated manual renewal; backup keys and tunnel tokens securely.

## Operational risks

The proxy publishes **all paths** of the target; application authentication, CSRF defenses, cookies, database migrations, external database backups and application-specific security remain your responsibility. Uploads are limited to 32 MiB at the proxy. The health check cannot roll back changes to shared databases or data.

Home Assistant backups are expected to include selected runtime add-ons with cold backup semantics, but the actual backup scope, recovery and corrected filesystem permissions must be tested on your system. External databases need separate consistent backups; there is no atomic multi-add-on snapshot.

Check the [HAOS security model](SECURITY-MODEL.md) and [full German runtime reference](../node_runtime/README.md). End-to-end installation, mTLS, Cloudflare routing, resource behavior, Next.js runtime and restores remain unverified on the target HAOS system.
