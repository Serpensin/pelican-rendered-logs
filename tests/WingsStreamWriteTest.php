<?php

require dirname(__DIR__) . '/src/Services/WingsWebsocketLogFetcher.php';

use Serpensin\RenderedLogs\Services\WingsWebsocketLogFetcher;

// Force short writes and write failures without network scheduling assumptions.
class ShortWriteDestination
{
    public $context;
    public static string $received = '';
    public static int $capacity = 1000;

    public function stream_open(string $path, string $mode, int $options, ?string &$openedPath): bool
    {
        return true;
    }

    public function stream_write(string $bytes): int
    {
        $count = min(3, strlen($bytes), max(0, self::$capacity - strlen(self::$received)));
        self::$received .= substr($bytes, 0, $count);
        return $count;
    }

    public function stream_set_option(int $option, int $arg1, ?int $arg2): bool
    {
        return true;
    }
}

stream_wrapper_register('shortwrite', ShortWriteDestination::class);
$fetcher = (new ReflectionClass(WingsWebsocketLogFetcher::class))->newInstanceWithoutConstructor();
$writer = new ReflectionMethod(WingsWebsocketLogFetcher::class, 'writeAll');
$payload = "\x00\xff100%\r\n+data";
foreach ([strlen($payload), 4, 0] as $capacity) {
    ShortWriteDestination::$capacity = $capacity;
    ShortWriteDestination::$received = '';
    $destination = fopen('shortwrite://sink', 'wb');
    $failed = false;
    try {
        $writer->invoke($fetcher, $destination, $payload);
    } catch (RuntimeException $exception) {
        $failed = true;
    } finally {
        fclose($destination);
    }
    if (ShortWriteDestination::$received !== substr($payload, 0, $capacity)) {
        throw new RuntimeException('Short writer changed or duplicated bytes.');
    }
    if ($failed !== ($capacity < strlen($payload))) {
        throw new RuntimeException('Writer did not reject an incomplete transfer.');
    }
}
print "stream write assertions passed: partial writes, stalled and failed destinations\n";
