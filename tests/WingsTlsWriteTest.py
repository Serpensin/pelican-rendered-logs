#!/usr/bin/env python3
"""Exercise the real PHP writer with a certificate-verified TLS receiver."""
import argparse
import hashlib
import os
from pathlib import Path
import socket
import ssl
import subprocess
import tempfile
import threading

ROOT = Path(__file__).resolve().parent.parent
EXPECTED = bytes(range(256)) * 512


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, default=ROOT / 'src/Services/WingsWebsocketLogFetcher.php')
    args = parser.parse_args()
    php = os.environ.get('PHP_BIN', 'php')
    base = Path('/tmp/Yoshi-Temp')
    base.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix='rendered-logs-tls-', dir=base))
    certificate, key = directory / 'certificate.pem', directory / 'key.pem'
    subprocess.run([
        'openssl', 'req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-days', '1',
        '-subj', '/CN=localhost', '-addext', 'subjectAltName=DNS:localhost',
        '-keyout', str(key), '-out', str(certificate),
    ], check=True, capture_output=True, timeout=15)
    key.chmod(0o600)
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(certificate, key)
    errors = []
    received = []
    with socket.socket() as listener:
        listener.settimeout(10)
        listener.bind(('127.0.0.1', 0))
        listener.listen(1)
        port = listener.getsockname()[1]

        def receive() -> None:
            try:
                raw, _ = listener.accept()
                raw.settimeout(5)
                with context.wrap_socket(raw, server_side=True) as peer:
                    data = bytearray()
                    while len(data) < len(EXPECTED):
                        chunk = peer.recv(min(16384, len(EXPECTED) - len(data)))
                        if not chunk:
                            raise AssertionError(f'TLS receiver got only {len(data)} bytes')
                        data.extend(chunk)
                    assert data == EXPECTED, 'TLS payload was modified'
                    received.append(len(data))
                    peer.sendall(hashlib.sha256(data).hexdigest().encode() + b'\n')
            except BaseException as error:
                errors.append(error)

        worker = threading.Thread(target=receive, daemon=True)
        worker.start()
        try:
            client = subprocess.run([
                php, str(ROOT / 'tests/WingsTlsWriteTest.php'), str(args.source.resolve()),
                f'127.0.0.1:{port}', str(certificate),
            ], capture_output=True, text=True, timeout=15)
        finally:
            worker.join(timeout=11)
        if worker.is_alive():
            raise AssertionError('TLS receiver did not finish within its deadline')
        if client.returncode != 0 or errors or received != [len(EXPECTED)]:
            raise AssertionError(f'TLS test failed: client exit={client.returncode}\n'
                                 f'{client.stdout}{client.stderr}\nreceiver={errors!r}')
        print(client.stdout.strip())
    # Do not delete temporary files; the system owns cleanup of this tree.


if __name__ == '__main__':
    main()
