#!/usr/bin/env python3
"""Fail closed on known PelicanHub repository restrictions, including test PHP.

Policy evidence: Hub rejections documented in PelicanSimplify PRs 15 and 17,
https://github.com/jerajerajerajera/PelicanSimplify/pull/17 and its current
 tests/hub-check.py (retrieved 2026-11-14). This conservative local gate is
not an official remote Hub scan or publication receipt.
"""
import argparse
import json
from pathlib import Path
import re
import subprocess
import sys

BANNED = (
    'file_put_contents', 'exec', 'unlink', 'fwrite', 'copy', 'rename', 'mkdir',
    'rmdir', 'link', 'symlink', 'chmod', 'chown', 'chgrp', 'lchown', 'lchgrp',
    'touch', 'fputs', 'ftruncate', 'move_uploaded_file', 'shell_exec', 'system',
    'passthru', 'proc_open', 'popen', 'pcntl_exec',
)
CALL = re.compile(r'(?<![\w$])(?:' + '|'.join(BANNED) + r')\s*\(', re.I)
ROOT = Path(__file__).resolve().parent.parent


def findings(root: Path) -> tuple[list[str], int]:
    listed = subprocess.run(
        ['git', 'ls-files', '-z', '--cached', '--others', '--exclude-standard'],
        cwd=root, check=True, capture_output=True,
    ).stdout.decode().split('\0')
    failures = []
    count = 0
    for name in sorted(set(listed)):
        path = root / name
        if not name.endswith('.php') or not path.is_file():
            continue
        count += 1
        text = path.read_text(encoding='utf-8')
        for match in CALL.finditer(text):
            line = text.count('\n', 0, match.start()) + 1
            failures.append(f'{name}:{line}: prohibited call-shaped name {match.group().strip()}')
    if count == 0:
        failures.append('No PHP sources found.')
    manifest = json.loads((root / 'plugin.json').read_text())
    for field in ('id', 'name', 'author', 'category', 'namespace', 'class'):
        if not manifest.get(field):
            failures.append(f'plugin.json: required field {field} is missing.')
    if 'meta' in manifest:
        failures.append('plugin.json: internal meta block must not be published.')
    expected = f'https://hub.pelican.dev/plugins/{manifest.get("id")}/update.json'
    if manifest.get('update_url') != expected:
        failures.append('plugin.json: update_url must point to the Hub.')
    if manifest.get('api_version') != 1:
        failures.append('plugin.json: explicitly declare supported api_version 1.')
    return failures, count


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--self-test', action='store_true')
    args = parser.parse_args()
    if args.self_test:
        for name in BANNED:
            assert CALL.search(name + ' (')
            assert CALL.search(name.upper() + '\n(')
            assert CALL.search('->' + name + '(')
        assert not CALL.search('stream_copy_to_stream($source, $socket)')
        assert not CALL.search('fprintf($source, "%s", $payload)')
        print('Hub-rule detector self-test passed.')
    failures, count = findings(ROOT)
    if failures:
        print('FAILED: PelicanHub rule gate', file=sys.stderr)
        for failure in failures:
            print('  ' + failure, file=sys.stderr)
        return 1
    print(f'Known PelicanHub rule gate passed: {count} PHP files, manifest and Hub update URL.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
