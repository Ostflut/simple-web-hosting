# Home Assistant OS security model — English summary

**Scope:** This summarizes the repository's existing [German security investigation](../SICHERHEIT-HAOS.md), which examined Home Assistant Supervisor commit `0097bc7b2f85e953202f4274b3e033706cc08f64`. It is **not** a new audit of your current HAOS/Supervisor version. Host routing, container controls and backup behavior must be verified on the actual device.

## Network and permissions

The add-ons specify `host_network: false`, disabling host-network mode, and do not request Home Assistant or Supervisor API access. Protection mode should stay enabled. Nevertheless, ordinary add-ons may share the Supervisor-managed `hassio` network and, subject to routing, reach Home Assistant, other add-ons or the LAN (including IPv6). Do not treat a separate add-on as a security boundary against malicious application code.

Keep Docker socket access, host mounts and privileged capabilities unavailable. Limit the credentials given to applications. An independent host/VM with explicit firewall and VLAN rules is needed for stronger network separation; assess IPv6 too. An authenticated public reverse proxy does not prevent local direct access if backend ports can be reached from elsewhere.

## Resource limits

The reviewed Supervisor add-on configuration did not expose reliable per-add-on cgroup limits for total CPU consumption, memory, processes or persistent disk use. The existing `nofile` limit concerns file descriptors per process; common `RLIMIT_*` mechanisms do not provide equivalent comprehensive quotas.

A runaway build or application can consume RAM, CPU, disk, temporary storage and networking enough to degrade Home Assistant. The static site's disk monitoring is not a hard quota and is not a resource quota for the Node runtimes. Strong limits require host-enforced cgroups and disk quotas or constrained filesystems on an independently managed system.

## Updates, data and secrets

Git branch updates execute code from the selected repository, including npm install/build scripts. Restrict write access to trusted branches; dependency scripts and network access introduce supply-chain risk. The `build_environment` option can reduce which application environment variables reach a build; it does not transform an untrusted build into a sandbox.

Keep fine-grained GitHub tokens, Cloudflare tunnel tokens, mTLS keys, certificates and sensitive runtime environment values out of Git and logs. They may also appear in add-on configuration and backups. If any secret is exposed, **revoke/rotate it immediately**; deleting a commit does not invalidate a compromised credential.

The original security document mentions a historical Gitleaks 8.28.0 scan of two local histories with no detected hits at that time. That statement is **not** proof that every current branch, object, GitHub secret or external system has been scanned or is safe.

## Further validation required

Validate current Supervisor networking, destination firewall behavior, mTLS and tunnel header trust, certificate rotation, resource pressure, cold backups, restored file permissions and actual HAOS installation. See [SECURITY.md](../SECURITY.md) for private vulnerability reporting.

*This page is a summary, not a penetration test or a claim that the system is safe for untrusted workloads.*
