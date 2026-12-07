# Security Policy

This repository is a security-hardened fork of
[puterboy/HAOS-kiosk](https://github.com/puterboy/HAOS-kiosk). See
"About this fork" in the [README](README.md) for what was changed and why.

## Supported versions

Only the latest version on the `main` branch receives security fixes.

## Reporting a vulnerability

Please **do not** report security problems in public issues, discussions or
pull requests.

Report them privately through GitHub instead:

1. Go to the **Security** tab of this repository
2. Click **Advisories** → **Report a vulnerability**
3. Describe the problem, how to reproduce it, and which version you use

You will get an answer as soon as possible, normally within a week. Fixes are
released as a new add-on version and described in `haoskiosk/CHANGELOG.md`.

If the problem is also in the original add-on, please report it to the
original author as well.

## Scope

Examples of what counts as a security problem:

- Running commands that the command whitelist should block
- Calling the REST API from a web page or from the network without the bearer
  token, where the README says this is blocked
- Reading the Home Assistant password, the REST bearer token or other secrets
- The kiosk browser showing pages outside Home Assistant and *Allowed Domains*

Settings that are documented as risky (for example a command whitelist of
`.*`, or a REST IP reachable from the network without a bearer token) are not
security problems in the add-on.
