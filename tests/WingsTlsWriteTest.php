<?php

// Client for the Python-owned TLS fixture. No PHP process or file mutations.
require $argv[1] ?? dirname(__DIR__) . '/src/Services/WingsWebsocketLogFetcher.php';

use Serpensin\RenderedLogs\Services\WingsWebsocketLogFetcher;

if (!isset($argv[2], $argv[3])) {
    throw new RuntimeException('Run this client through tests/WingsTlsWriteTest.py.');
}
set_error_handler(static function (int $severity, string $message): never {
    throw new ErrorException($message, 0, $severity);
});
$context = stream_context_create(['ssl' => [
    'verify_peer' => true,
    'verify_peer_name' => true,
    'peer_name' => 'localhost',
    'cafile' => $argv[3],
]]);
$socket = stream_socket_client('tls://' . $argv[2], $errno, $error, 5, STREAM_CLIENT_CONNECT, $context);
if ($socket === false) {
    throw new RuntimeException('Verified TLS connection failed.');
}
try {
    stream_set_timeout($socket, 5);
    $payload = str_repeat(implode('', array_map(chr(...), range(0, 255))), 512);
    $fetcher = (new ReflectionClass(WingsWebsocketLogFetcher::class))->newInstanceWithoutConstructor();
    (new ReflectionMethod(WingsWebsocketLogFetcher::class, 'writeAll'))->invoke($fetcher, $socket, $payload);
    $acknowledgement = fgets($socket);
    if ($acknowledgement !== hash('sha256', $payload) . "\n") {
        throw new RuntimeException('TLS receiver did not acknowledge the complete binary payload.');
    }
    print "verified TLS write: 131072 binary bytes delivered intact\n";
} finally {
    fclose($socket);
}
