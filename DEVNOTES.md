# Development Notes

This document is for maintainers. Keep `README.md` limited to the functionality, security model, configuration, installation, and normal operation visible to Panel users.

## Distribution model

PelicanHub consumes the repository source directly. Do not create GitLab Releases, Generic Package uploads, committed ZIP files, or other generated release artifacts.

A published version is an immutable Git tag:

1. Bump `plugin.json.version`.
2. Set `update.json["*"].version` to the same version and set its `download_url` to that version's source archive.
3. Merge or push the change to the default branch.
4. `create-release-tag` verifies the active metadata and creates the matching `vX.Y.Z` tag.

`plugin.json.update_url` must point to `https://hub.pelican.dev/plugins/serpensin-rendered-logs/update.json`. The repository's `update.json` remains the source release data synchronized by the Hub. Each `download_url` must point to GitLab's source archive for the matching immutable tag:

```text
https://gitlab.com/Serpensin/pelican-rendered-logs/-/archive/vX.Y.Z/pelican-rendered-logs-vX.Y.Z.zip
```

## Update history

Pelican consumes the top-level `*` descriptor. Immutable Git tags retain prior published versions; never move or delete a tag after publication. The active descriptor must refer to the same version and archive URL as the current `plugin.json` version.

## CI

The default-branch pipeline runs PHP syntax checks, renderer tests, JSON validation, secret detection, and the narrow `create-release-tag` job. The tag job validates only the active manifest version.

## Development checks

```bash
find . -type f -name '*.php' -print0 | xargs -0 -n1 php -l
php tests/TerminalHtmlDocumentTest.php
python3 -m json.tool plugin.json >/dev/null
python3 -m json.tool update.json >/dev/null
python3 -m py_compile scripts/ci_create_release_tag.py
python3 scripts/ci_create_release_tag.py --dry-run
```

## WSS transport regression

`WingsWebsocketLogFetcher::writeAll()` creates a bounded memory-only PHP stream,
fills it using `fprintf` with a fixed `%s` format, then transfers it through
`stream_copy_to_stream`. The latter preserves the destination's TLS layer and
returns the actual copied byte count; any incomplete transfer fails closed.
The formatted-length return is deliberately not used as a network-write receipt.
No filesystem writes or URL-wrapper configuration are needed by this writer.
Keep peer and hostname verification enabled; raw socket sends bypass TLS.

Run both protocol and transport tests:

```bash
php tests/WingsWebsocketProtocolTest.php
php tests/WingsStreamWriteTest.php
python3 scripts/check_hub_rules.py --self-test
python3 tests/WingsTlsWriteTest.py
```

The Python transport fixture creates a private, short-lived certificate and
verifies 131072 binary bytes (all byte values, including NUL and percent signs)
over a certificate- and hostname-verified loopback TLS connection. Its PHP
client invokes the real production writer. Python owns process creation and
temporary files, leaving no prohibited process/file operations in test PHP.
The fixture requires Python 3, PHP, the OpenSSL CLI and loopback sockets.
Its files remain under `/tmp/Yoshi-Temp` for system cleanup.

The mandatory local Hub gate scans all tracked and unignored new PHP files,
including tests and Blade templates, against the known prohibited call names.
It also validates required manifest fields and the Hub update URL. Policy
evidence comes from documented Hub rejection reports in PelicanSimplify PRs
15 and 17 and that project's current checker. The list is deliberately
conservative; this is not a remote Hub submission or acceptance receipt.
Any violation fails overall acceptance even if functional tests pass. Only an
explicit user waiver can override that gate. Never hide prohibited calls.
No version, tag, or update-feed change is implied by this fix.

## Compatibility implementation

The Console action uses Pelican's public Console extension hook and the same Wings log endpoint as the upstream `mclogs-uploader` pattern:

```php
Console::registerCustomHeaderActions(HeaderActionPosition::Before, CreateRenderedLogAction::make());
Http::daemon($server->node)->get("/api/servers/{$server->uuid}/logs");
```
