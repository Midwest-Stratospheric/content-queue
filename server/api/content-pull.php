<?php
declare(strict_types=1);

/**
 * Aerostratospheric Zero-Secrets Content Pull Endpoint
 *
 * Fetches ONLY from raw.githubusercontent.com/Midwest-Stratospheric/content-queue/<verified_sha>/dist/
 * after verifying the latest main commit SHA directly against the GitHub API.
 * Enforces strict path allowlist, SHA-256 verification, atomic writes, idempotency,
 * rate limiting, safe sitemap/search-index merging, and audit logging.
 */

header('X-Content-Type-Options: nosniff');
header('Cache-Control: no-store, no-cache, must-revalidate');

$REPO = 'Midwest-Stratospheric/content-queue';
$WEB_ROOT = realpath(__DIR__ . '/..');
$DATA_DIR = $WEB_ROOT . '/data';
$STATE_FILE = $DATA_DIR . '/content-queue-state.json';
$LOCK_FILE = $DATA_DIR . '/content-pull.lock';
$LOG_FILE = $DATA_DIR . '/content-pull.log';
$SITE_BASE = 'https://www.aerostratospheric.com';

if (!is_dir($DATA_DIR)) {
    @mkdir($DATA_DIR, 0755, true);
}

$isBeacon = isset($_GET['beacon']) && $_GET['beacon'] === '1';

function respond(int $code, array $payload, bool $isBeacon = false): void {
    http_response_code($code);
    if ($isBeacon) {
        http_response_code(204);
        exit;
    }
    header('Content-Type: application/json; charset=utf-8');
    echo json_encode($payload, JSON_UNESCAPED_SLASHES | JSON_PRETTY_PRINT);
    exit;
}

function log_line(string $logFile, string $msg): void {
    $line = gmdate('Y-m-d\TH:i:s\Z') . ' ' . $msg . "\n";
    @file_put_contents($logFile, $line, FILE_APPEND | LOCK_EX);
}

function http_get(string $url, int $timeout = 20): ?string {
    $ch = curl_init($url);
    curl_setopt_array($ch, [
        CURLOPT_RETURNTRANSFER => true,
        CURLOPT_FOLLOWLOCATION => false,
        CURLOPT_TIMEOUT => $timeout,
        CURLOPT_CONNECTTIMEOUT => 10,
        CURLOPT_USERAGENT => 'Aerostratospheric-ContentPull/1.0',
        CURLOPT_HTTPHEADER => ['Accept: application/vnd.github+json, */*'],
    ]);
    $body = curl_exec($ch);
    $status = (int)curl_getinfo($ch, CURLINFO_HTTP_CODE);
    curl_close($ch);
    if ($body === false || $status !== 200) {
        return null;
    }
    return (string)$body;
}

function is_allowed_path(string $rel): bool {
    if ($rel === '' || str_contains($rel, '..') || str_contains($rel, '\\') || str_contains($rel, "\0") || str_starts_with($rel, '/')) {
        return false;
    }
    if (preg_match('/^[a-z0-9][a-z0-9-]{2,120}\.html$/', $rel)) {
        return true;
    }
    if (preg_match('/^images\/og\/[a-z0-9][a-z0-9-]{2,120}\.jpg$/', $rel)) {
        return true;
    }
    if (preg_match('/^(feed|atom)\.xml$/', $rel)) {
        return true;
    }
    if (preg_match('/^feeds\/(space|stratosphere|data|biologics|stem|kb)\.xml$/', $rel)) {
        return true;
    }
    return false;
}

// Acquire non-blocking lock
$lockFp = @fopen($LOCK_FILE, 'c');
if (!$lockFp || !flock($lockFp, LOCK_EX | LOCK_NB)) {
    respond(429, ['ok' => false, 'status' => 'busy'], $isBeacon);
}

$state = file_exists($STATE_FILE) ? (json_decode((string)@file_get_contents($STATE_FILE), true) ?: []) : [];
$lastRun = (int)($state['last_run_epoch'] ?? 0);
$lastSha = (string)($state['last_sha'] ?? '');
$now = time();

// Fast path for visitor fallback beacon: skip if pulled within 12 hours
if ($isBeacon && ($now - $lastRun) < 43200) {
    flock($lockFp, LOCK_UN);
    fclose($lockFp);
    respond(204, ['ok' => true, 'status' => 'fresh'], true);
}

// Rate limit non-beacon requests: at most once per 60 seconds, or 10 min if same SHA
$requestedSha = isset($_GET['sha']) && preg_match('/^[0-9a-f]{40}$/', (string)$_GET['sha']) ? (string)$_GET['sha'] : '';
if (!$isBeacon && ($now - $lastRun) < 60) {
    flock($lockFp, LOCK_UN);
    fclose($lockFp);
    respond(429, ['ok' => false, 'status' => 'rate_limited', 'retry_after_sec' => 60 - ($now - $lastRun)]);
}
if (!$isBeacon && $requestedSha !== '' && $requestedSha === $lastSha && ($now - $lastRun) < 600) {
    flock($lockFp, LOCK_UN);
    fclose($lockFp);
    respond(200, ['ok' => true, 'status' => 'already_synced', 'sha' => $lastSha]);
}

// Step 1: Verify latest main commit SHA directly against GitHub API
$commitJson = http_get("https://api.github.com/repos/{$REPO}/commits/main", 15);
if ($commitJson === null) {
    log_line($LOG_FILE, 'ERROR failed to query GitHub commits/main');
    flock($lockFp, LOCK_UN);
    fclose($lockFp);
    respond(502, ['ok' => false, 'error' => 'github_api_unreachable'], $isBeacon);
}
$commitData = json_decode($commitJson, true);
$verifiedSha = (string)($commitData['sha'] ?? '');
if (!preg_match('/^[0-9a-f]{40}$/', $verifiedSha)) {
    log_line($LOG_FILE, 'ERROR invalid commit SHA from GitHub API');
    flock($lockFp, LOCK_UN);
    fclose($lockFp);
    respond(502, ['ok' => false, 'error' => 'invalid_github_sha'], $isBeacon);
}

if ($verifiedSha === $lastSha) {
    $state['last_run_epoch'] = $now;
    @file_put_contents($STATE_FILE, json_encode($state, JSON_PRETTY_PRINT | JSON_UNESCAPED_SLASHES));
    flock($lockFp, LOCK_UN);
    fclose($lockFp);
    respond(200, ['ok' => true, 'status' => 'up_to_date', 'sha' => $verifiedSha], $isBeacon);
}

// Step 2: Fetch manifest.json pinned to verified commit SHA
$rawBase = "https://raw.githubusercontent.com/{$REPO}/{$verifiedSha}/dist";
$manifestRaw = http_get("{$rawBase}/manifest.json", 20);
if ($manifestRaw === null) {
    log_line($LOG_FILE, "ERROR failed to fetch manifest.json at {$verifiedSha}");
    flock($lockFp, LOCK_UN);
    fclose($lockFp);
    respond(502, ['ok' => false, 'error' => 'manifest_fetch_failed'], $isBeacon);
}
$manifest = json_decode($manifestRaw, true);
if (!is_array($manifest) || !isset($manifest['files']) || !is_array($manifest['files'])) {
    log_line($LOG_FILE, "ERROR malformed manifest.json at {$verifiedSha}");
    flock($lockFp, LOCK_UN);
    fclose($lockFp);
    respond(422, ['ok' => false, 'error' => 'invalid_manifest'], $isBeacon);
}

$ownedSlugs = $state['owned_slugs'] ?? [];
$written = [];
$skipped = [];
$errors = [];

// Step 3: Validate allowlist, verify SHA-256, and write files atomically
foreach ($manifest['files'] as $entry) {
    $rel = (string)($entry['path'] ?? '');
    $expectedSha = (string)($entry['sha256'] ?? '');
    $type = (string)($entry['type'] ?? '');

    if (!is_allowed_path($rel) || !preg_match('/^[0-9a-f]{64}$/', $expectedSha)) {
        $errors[] = "rejected_path:{$rel}";
        continue;
    }

    $dest = $WEB_ROOT . '/' . $rel;

    // Never overwrite a pre-existing HTML page that is not owned by the content queue
    if ($type === 'article' && file_exists($dest) && !isset($ownedSlugs[$rel])) {
        $skipped[] = "protected_existing:{$rel}";
        continue;
    }

    // Idempotent skip if destination already matches expected SHA-256
    if (file_exists($dest) && hash_file('sha256', $dest) === $expectedSha) {
        $skipped[] = $rel;
        if ($type === 'article') {
            $ownedSlugs[$rel] = true;
        }
        continue;
    }

    $bytes = http_get("{$rawBase}/{$rel}", 25);
    if ($bytes === null) {
        $errors[] = "download_failed:{$rel}";
        continue;
    }
    if (hash('sha256', $bytes) !== $expectedSha) {
        $errors[] = "sha_mismatch:{$rel}";
        continue;
    }

    $dir = dirname($dest);
    if (!is_dir($dir)) {
        @mkdir($dir, 0755, true);
    }
    $tmp = $dest . '.tmp.' . getmypid();
    if (@file_put_contents($tmp, $bytes) === false || !@rename($tmp, $dest)) {
        @unlink($tmp);
        $errors[] = "write_failed:{$rel}";
        continue;
    }
    if ($type === 'article') {
        $ownedSlugs[$rel] = true;
    }
    $written[] = $rel;
}

// Step 4: Safely merge /sitemap.xml
$articles = is_array($manifest['articles'] ?? null) ? $manifest['articles'] : [];
$sitemapPath = $WEB_ROOT . '/sitemap.xml';
$sitemapAdded = 0;
if (file_exists($sitemapPath) && count($articles) > 0) {
    $smFp = @fopen($sitemapPath, 'c+');
    if ($smFp && flock($smFp, LOCK_EX)) {
        $smText = stream_get_contents($smFp);
        $addLines = [];
        foreach ($articles as $a) {
            $slug = (string)($a['slug'] ?? '');
            $pdate = (string)($a['publish_date'] ?? gmdate('Y-m-d'));
            if (!preg_match('/^[a-z0-9][a-z0-9-]{2,120}$/', $slug)) continue;
            $loc = "{$SITE_BASE}/{$slug}.html";
            if (strpos($smText, "<loc>{$loc}</loc>") === false) {
                $addLines[] = "  <url><loc>{$loc}</loc><lastmod>{$pdate}</lastmod><changefreq>monthly</changefreq><priority>0.8</priority></url>";
            }
        }
        if (count($addLines) > 0 && strpos($smText, '</urlset>') !== false) {
            $newSm = str_replace('</urlset>', implode("\n", $addLines) . "\n</urlset>", $smText);
            rewind($smFp);
            ftruncate($smFp, 0);
            fwrite($smFp, $newSm);
            fflush($smFp);
            $sitemapAdded = count($addLines);
        }
        flock($smFp, LOCK_UN);
        fclose($smFp);
    }
}

// Step 5: Safely merge /search-index.json
$searchPath = $WEB_ROOT . '/search-index.json';
$searchAdded = 0;
if (file_exists($searchPath) && count($articles) > 0) {
    $siFp = @fopen($searchPath, 'c+');
    if ($siFp && flock($siFp, LOCK_EX)) {
        $siText = stream_get_contents($siFp);
        $siData = json_decode($siText, true);
        if (is_array($siData) && isset($siData['items']) && is_array($siData['items'])) {
            $byU = [];
            foreach ($siData['items'] as $idx => $row) {
                if (isset($row['u'])) $byU[$row['u']] = $idx;
            }
            $changed = false;
            foreach ($articles as $a) {
                $slug = (string)($a['slug'] ?? '');
                if (!preg_match('/^[a-z0-9][a-z0-9-]{2,120}$/', $slug)) continue;
                $u = "/{$slug}.html";
                $tagsStr = is_array($a['tags'] ?? null) ? implode(' ', $a['tags']) : '';
                $entry = [
                    'u' => $u,
                    't' => (string)($a['title'] ?? $slug),
                    'c' => (string)($a['search_cat'] ?? 'Guide'),
                    'd' => (string)($a['description'] ?? ''),
                    'k' => trim(((string)($a['title'] ?? '')) . ' ' . $tagsStr . ' ' . ((string)($a['description'] ?? ''))),
                ];
                if (isset($byU[$u])) {
                    $siData['items'][$byU[$u]] = $entry;
                } else {
                    $siData['items'][] = $entry;
                    $searchAdded++;
                    $changed = true;
                }
            }
            if ($changed || $searchAdded > 0) {
                $siData['n'] = count($siData['items']);
                $encoded = json_encode($siData, JSON_UNESCAPED_SLASHES | JSON_UNESCAPED_UNICODE);
                if ($encoded !== false) {
                    rewind($siFp);
                    ftruncate($siFp, 0);
                    fwrite($siFp, $encoded);
                    fflush($siFp);
                }
            }
        }
        flock($siFp, LOCK_UN);
        fclose($siFp);
    }
}

// Save state
if (count($errors) === 0) {
    $state['last_sha'] = $verifiedSha;
}
$state['last_run_epoch'] = $now;
$state['last_run_utc'] = gmdate('Y-m-d\TH:i:s\Z', $now);
$state['owned_slugs'] = $ownedSlugs;
@file_put_contents($STATE_FILE, json_encode($state, JSON_PRETTY_PRINT | JSON_UNESCAPED_SLASHES));

$summary = sprintf(
    'sha=%s written=%d skipped=%d errors=%d sitemap_added=%d search_added=%d beacon=%d',
    substr($verifiedSha, 0, 12), count($written), count($skipped), count($errors), $sitemapAdded, $searchAdded, $isBeacon ? 1 : 0
);
log_line($LOG_FILE, $summary);

flock($lockFp, LOCK_UN);
fclose($lockFp);

respond(count($errors) === 0 ? 200 : 207, [
    'ok' => count($errors) === 0,
    'sha' => $verifiedSha,
    'written' => $written,
    'skipped_count' => count($skipped),
    'errors' => $errors,
    'sitemap_added' => $sitemapAdded,
    'search_added' => $searchAdded,
], $isBeacon);
