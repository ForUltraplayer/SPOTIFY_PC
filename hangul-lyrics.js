/** @file hangul-lyrics.js
 * @brief Display existing web-authored Hangul readings through ivLyrics' provider contract.
 */
(() => {
    'use strict';
    // Every text the Hangul-lyrics settings window, menus and notifications show. English is the default;
    // Korean when Spotify's UI is Korean.
    const STRINGS = {
        en: {
            provider_name: 'Existing Hangul pronunciation lyrics',
            provider_description: 'Gets Hangul pronunciation written on the web and matches it to the original lyrics, with no AI, API key or paid calls.',
            module_failed: "Couldn't load the YouTube feature module.",
            module_timeout: 'The YouTube feature module took too long to answer.',
            helper_version: 'The helper version is different. Quit Spotify-ex and start it again.',
            lookup_superseded: 'Switched to the pronunciation lookup for the new song.',
            readings_failed: "Couldn't get the pronunciation data.",
            helper_unreachable: "Couldn't connect to the Hangul lyrics helper. Start it from the Spotify-ex shortcut.",
            lines_mismatch: "Couldn't match the pronunciation data to the lines of the original lyrics.",
            select_song_to_copy: 'Select a song to copy first.', copy_failed: "Couldn't copy the song title.",
            update_checking: 'Checking for updates.',
            update_check_failed: "Couldn't start the update check. Start it again from the Spotify-ex shortcut.",
            checking_connection: 'Checking the connection.', connected: 'Existing Hangul pronunciation data is available.',
            invalid_source_url: 'Enter an HTTPS lyrics address on Haneum, Namu Wiki or Tistory.', select_song_first: 'Select a song first.',
            invalid_source_url_discarded: 'The address was not saved because it is not a valid HTTPS Haneum, Namu Wiki or Tistory link.',
            saved: "Saved. Reopen ivLyrics or reload the song's pronunciation.",
            saved_reloaded: 'Saved and reloaded the current lyrics.',
            reload_now: 'Reload now', reloaded_now: 'Reloaded the current lyrics.',
            reload_unavailable: 'Open ivLyrics to load the updated lyrics.',
            intro: 'Gets existing Hangul pronunciation from Haneum and Namu Wiki by matching the original Japanese. For Tistory you can give the page address.',
            lyrics_server_error: 'The original lyrics server limited requests or had a temporary error. Try again in a moment.',
            latest_source: 'Latest source: ', lyrics_page: 'Lyrics page', line_count: ' (%1/%2 lines)',
            generated_lines: 'Automatic pronunciation on this PC: %1 lines. It is a dictionary-based conversion and can differ from the actual song.',
            cover_note: "For a cover, the original song is looked up and its lyrics are matched. When the line breaks differ, the source's pronunciation sentences are shown as they are.",
            source_url_label: 'Page address for the current song (optional)', source_url_placeholder: 'Haneum, Namu Wiki or Tistory lyrics page',
            automatic_label: 'Use automatic pronunciation on this PC when there is no data',
            automatic_note: 'Automatic pronunciation runs on this PC without a paid API. Song-specific kanji readings and names can be wrong. It is off by default.',
            fast_label: 'Fast lyrics display: look up providers in order instead of waiting for character-level data',
            autosave_note: 'The address is saved when you press Enter or leave the field. The two options below are saved as soon as you change them.',
            footer_note: 'Leave the address empty to search Haneum and Namu Wiki. Existing data is used when at least 85% of the Japanese lines are matched.',
            menu_settings: 'Hangul pronunciation data', menu_copy_title: 'Copy current song title',
            menu_update: 'Spotify-ex %1 · Check for updates', copy_title: 'Copy song title',
            japanese_only: 'This provider only supports existing Hangul pronunciation for Japanese songs.',
        },
        ko: {
            provider_name: '기존 한글 발음 가사',
            provider_description: '웹에 작성된 한글 발음을 가져옵니다. AI·API 키·유료 호출 없이 원문과 대조합니다.',
            module_failed: 'YouTube 기능 모듈을 불러오지 못했습니다.',
            module_timeout: 'YouTube 기능 모듈 응답 시간이 초과됐습니다.',
            helper_version: '도우미 버전이 다릅니다. Spotify-ex를 종료한 뒤 다시 실행해 주세요.',
            lookup_superseded: '새 곡의 발음 조회로 전환했습니다.',
            readings_failed: '발음 자료를 가져오지 못했습니다.',
            helper_unreachable: '한글 발음 도우미에 연결하지 못했습니다. “Spotify-ex” 바로가기로 실행해 주세요.',
            lines_mismatch: '발음 자료와 원문 가사의 줄을 맞추지 못했습니다.',
            select_song_to_copy: '먼저 복사할 곡을 선택해 주세요.', copy_failed: '곡 제목을 복사하지 못했습니다.',
            update_checking: '업데이트를 확인하고 있습니다.',
            update_check_failed: '업데이트 확인을 시작하지 못했습니다. “Spotify-ex” 바로가기로 다시 실행해 주세요.',
            checking_connection: '연결 상태를 확인하고 있습니다.', connected: '기존 한글 발음 자료를 사용할 수 있습니다.',
            invalid_source_url: '한음, 나무위키 또는 티스토리의 HTTPS 가사 주소를 입력해 주세요.', select_song_first: '먼저 곡을 선택해 주세요.',
            invalid_source_url_discarded: '유효한 한음·나무위키·티스토리 HTTPS 주소가 아니어서 저장하지 않고 닫았습니다.',
            saved: '저장했습니다. ivLyrics를 다시 열거나 곡의 발음을 다시 불러와 주세요.',
            saved_reloaded: '저장했습니다. 현재 가사를 다시 불러왔습니다.',
            reload_now: '지금 다시 불러오기', reloaded_now: '현재 가사를 다시 불러왔습니다.',
            reload_unavailable: 'ivLyrics 화면을 열면 바뀐 설정으로 다시 불러옵니다.',
            intro: '한음과 나무위키에서 일본어 원문을 대조해 기존 한글 발음을 가져옵니다. 티스토리는 자료 주소를 지정할 수 있습니다.',
            lyrics_server_error: '원문 가사 서버의 요청 제한 또는 일시 오류가 있었습니다. 잠시 뒤 다시 조회해 주세요.',
            latest_source: '최근 출처: ', lyrics_page: '가사 문서', line_count: ' (%1/%2 줄)',
            generated_lines: '기기 내부 자동 발음: %1줄. 사전 기반 변환이라 실제 노래와 다를 수 있습니다.',
            cover_note: '커버곡은 원곡 후보를 찾아 가사를 대조합니다. 줄 구분이 다르면 출처의 발음 문장을 그대로 표시합니다.',
            source_url_label: '현재 곡의 자료 주소 (선택)', source_url_placeholder: '한음, 나무위키 또는 티스토리 가사 페이지',
            automatic_label: '자료가 없으면 기기 내부 자동 발음 사용',
            automatic_note: '자동 발음은 유료 API 없이 PC에서 처리합니다. 노래 특유의 한자 읽기나 이름은 틀릴 수 있습니다. 기본값은 꺼짐입니다.',
            fast_label: '빠른 가사 표시: 글자 단위 자료를 기다리기보다 제공자 순서대로 조회',
            autosave_note: '주소는 Enter를 누르거나 입력란을 벗어나면 저장됩니다. 아래 두 설정은 바꾸는 즉시 저장됩니다.',
            footer_note: '주소를 비우면 한음과 나무위키에서 찾습니다. 기존 자료는 일본어 줄의 85% 이상이 연결될 때 사용합니다.',
            menu_settings: '한글 발음 자료', menu_copy_title: '현재 곡 제목 복사',
            menu_update: 'Spotify-ex %1 · 업데이트 확인', copy_title: '곡 제목 복사',
            japanese_only: '이 제공자는 일본어 곡의 기존 한글 발음만 지원합니다.',
        },
    };
    // Spotify's UI language, read on each call: Korean for ko/ko-KR, English otherwise.
    const language = () => /^ko(?:[-_]|$)/i.test(String(globalThis.Spicetify?.Locale?.getLocale?.() || globalThis.navigator?.language || '')) ? 'ko' : 'en';
    const t = (key, ...args) => (STRINGS[language()]?.[key] ?? STRINGS.en[key] ?? key)
        .replace(/%(\d)/g, (mark, n) => args[n - 1] === undefined ? mark : String(args[n - 1]));
    const ID = 'web-hangul';
    const BASE = 'http://127.0.0.1:19643';
    const PREFIX = 'ivLyrics:hangul-web:';
    let lastResult = null;
    const pendingResults = new Map();
    const inflightLookups = new Map();
    const trackResults = new Map();
    const automaticEnabled = () => storage().get(PREFIX + 'automatic-fallback') === 'true';
    const activeTrackId = () => window.LyricsService?.getTranslationCacheId?.(currentKey());
    function rememberResult(trackId, metadata) {
        lastResult = { ...metadata, trackId };
        if (trackId) {
            trackResults.set(trackId, lastResult);
            if (trackResults.size > 60) trackResults.delete(trackResults.keys().next().value);
        }
    }
    const currentResult = () => trackResults.get(activeTrackId()) || null;
    function ensureLinkPlayer() {
        if (window.SpotifyHangulLinks) return Promise.resolve();
        const document = window.document;
        if (!document?.head || !document.createElement) return Promise.resolve();
        if (window.SpotifyHangulLinkLoader?.promise) return window.SpotifyHangulLinkLoader.promise;
        const loader = { attempts: 0, loaded: false, promise: null };
        window.SpotifyHangulLinkLoader = loader;
        const url = BASE + '/youtube/extension.js';
        const loadScript = () => new Promise((resolve, reject) => {
            if (window.SpotifyHangulLinks) { resolve(); return; }
            const existing = document.querySelector?.('script[src="' + url + '"]');
            if (existing?.dataset?.hangulLoaded === 'true') { resolve(); return; }
            const script = existing || document.createElement('script');
            let complete = false;
            const finish = error => {
                if (complete) return;
                complete = true; clearTimeout(timer);
                script.removeEventListener?.('load', loaded);
                script.removeEventListener?.('error', failed);
                if (!existing) { script.onload = null; script.onerror = null; }
                if (error) { if (!existing) script.remove?.(); reject(error); }
                else { if (script.dataset) script.dataset.hangulLoaded = 'true'; resolve(); }
            };
            const loaded = () => finish();
            const failed = () => finish(new Error(t('module_failed')));
            const timer = setTimeout(() => finish(new Error(t('module_timeout'))), 5000);
            if (existing) {
                script.addEventListener?.('load', loaded, { once: true });
                script.addEventListener?.('error', failed, { once: true });
            } else {
                script.src = url; script.onload = loaded; script.onerror = failed;
                document.head.append(script);
            }
        });
        loader.promise = (async () => {
            for (let attempt = 0; attempt < 4; attempt++) {
                loader.attempts++;
                try {
                    const health = await request('/health', null, { timeoutMs: 1500 });
                    const capabilities = ['youtube-links-v1', 'mixed-playlists-v1', 'playback-control-v1', 'lyric-sync-v1'];
                    if (health.app !== 'ivLyricsHangul' || health.version !== addon.version || health.protocol !== 1 || !Array.isArray(health.capabilities)
                        || !capabilities.every(value => health.capabilities?.includes(value)))
                        throw new Error(t('helper_version'));
                    await loadScript(); loader.loaded = true; return;
                } catch (error) {
                    if (attempt === 3) {
                        // A helper that starts late (first run, antivirus scan) gets one fresh cycle every
                        // 30 s, at most 10 times, so YouTube features recover without restarting Spotify.
                        const recoveries = window.SpotifyHangulLinkRecoveries || 0;
                        if (recoveries < 10) {
                            window.SpotifyHangulLinkRecoveries = recoveries + 1;
                            setTimeout(() => {
                                if (window.SpotifyHangulLinkLoader !== loader) return;
                                window.SpotifyHangulLinkLoader = null;
                                void ensureLinkPlayer().catch(failure => console.warn('[SpotifyHangul] ' + failure.message));
                            }, 30000);
                        }
                        throw error;
                    }
                    await new Promise(resolve => setTimeout(resolve, 2000));
                }
            }
        })();
        return loader.promise;
    }
    const lyricLookups = new Map();
    const mirrorCooldowns = new Map();
    const cleanLookupTitle = value => String(value || '')
        .replace(/\s*[(（[［]\s*(?:feat\.?|ft\.?|featuring)\s+[^)）\]］]+[)）\]］]/gi, '').trim();
    const identityKey = value => String(value || '').normalize('NFKC').toLowerCase().replace(/[^\p{L}\p{N}]/gu, '');
    const durationSeconds = value => {
        const parts = String(value ?? '').split(':').map(Number);
        return parts.every(Number.isFinite) ? parts.reduce((total, part) => total * 60 + part, 0) : 0;
    };
    function sameRecordingMetadata(metadata, info) {
        if (identityKey(cleanLookupTitle(metadata.title || metadata.name)) !== identityKey(cleanLookupTitle(info.title))) return false;
        const expected = identityKey(String(info.artist || '').split(',')[0]);
        const artists = String(metadata.artist || metadata.artistName || '').split(/[/,;]/)
            .map(value => identityKey(value.replace(/\s+feat\..*$/i, '')));
        if (!expected || !artists.includes(expected)) return false;
        const album = metadata.album || metadata.albumName;
        if (album && info.album && identityKey(album) !== identityKey(info.album)) return false;
        const duration = Number(info.durationMs ?? info.duration_ms ?? info.duration ?? 0);
        const expectedSeconds = duration > 10000 ? duration / 1000 : duration;
        const actual = metadata.durationMs ? Number(metadata.durationMs) / 1000 : durationSeconds(metadata.totalDuration);
        return !actual || !expectedSeconds || Math.abs(actual - expectedSeconds) <= 3;
    }
    function installLyricsPlusFallback() {
        const provider = window.LyricsAddonManager?.getAddon?.('lyricsplus');
        const parser = window.__ivLyricsPlusDebug;
        if (!provider?.getLyrics || !parser?.parseLyricsPayload || !parser?.resolveTrackIsrc || !parser?.buildLyricsUrl) return;
        if (provider.getLyrics.hangulMirrorFallback) return;
        const original = provider.getLyrics;
        const cacheVersion = `${provider.cacheVersion || 'lyricsplus'}-hangul-mirrors-2`;
        provider.cacheVersion = cacheVersion;
        const usable = result => ['karaoke', 'synced', 'unsynced'].some(key => result?.[key]?.length > 0);
        const wrapped = async function (info) {
            const controller = new AbortController();
            const timer = setTimeout(() => controller.abort(), 18000);
            const attempts = [];
            const native = Promise.resolve().then(() => original.call(this, info));
            const load = async (base, url) => {
                const cooling = mirrorCooldowns.get(base);
                if (cooling?.until > Date.now()) {
                    attempts.push({ host: base, status: cooling.status, skipped: true });
                    return null;
                }
                const response = await fetch(String(url), { signal: controller.signal, credentials: 'omit' });
                attempts.push({ host: base, status: response.status || (response.ok ? 200 : 404) });
                // An answer not read is cancelled: an unread body keeps its connection and a renderer handle open.
                if (!response.ok) void response.body?.cancel?.().catch(() => {});
                if (response.status === 429 || response.status >= 500) {
                    const retry = response.headers?.get?.('Retry-After');
                    const seconds = Number(retry);
                    const delay = retry && !Number.isFinite(seconds) ? Date.parse(retry) - Date.now() : seconds * 1000;
                    mirrorCooldowns.set(base, { status: response.status,
                        until: Date.now() + Math.min(300000, Math.max(30000, delay || 60000)) });
                    return null;
                }
                return response.ok ? response.json() : null;
            };
            const extra = async () => {
                const isrc = await parser.resolveTrackIsrc(info);
                const cleaned = cleanLookupTitle(info.title);
                const candidates = [{ ...info }];
                const primaryArtist = String(info.artist || '').split(',')[0].trim();
                if (primaryArtist && primaryArtist !== info.artist) candidates.push({ ...info,
                    title: cleaned || info.title, artist: primaryArtist });
                if (cleaned && cleaned !== info.title) candidates.push({ ...info, title: cleaned });
                const nativeBases = parser.getApiBases?.() || [];
                // Exact recording metadata stays first. A cover's ISRC is never
                // attached to an original-song title or a different artist.
                for (let index = 0; index < candidates.length; index++) {
                    const candidate = candidates[index];
                    for (const base of ['https://lyricsplus.binimum.org', 'https://lyricsplus.prjktla.my.id']) {
                        if (index === 0 && !isrc && nativeBases.includes(base)) continue;
                        try {
                            const url = new URL(parser.buildLyricsUrl(base, candidate, null));
                            if (isrc) url.searchParams.set('isrc', isrc);
                            const payload = await load(base, url);
                            if (!payload) continue;
                            if (isrc && payload.metadata?.isrc && payload.metadata.isrc !== isrc) continue;
                            if (index > 0) {
                                let metadata = payload.metadata || {};
                                if (!metadata.title || !metadata.artist) {
                                    const identityUrl = new URL('/v1/metadata/get', base);
                                    identityUrl.searchParams.set('title', candidate.title);
                                    identityUrl.searchParams.set('artist', candidate.artist);
                                    const identity = await load(base, identityUrl);
                                    const found = identity?.metadata;
                                    if (!found || !metadata.source || found.source !== metadata.source) continue;
                                    metadata = { ...metadata, ...found };
                                }
                                if (!sameRecordingMetadata(metadata, info)) continue;
                            }
                            const duration = Number(info.durationMs ?? info.duration_ms ?? info.duration ?? 0);
                            const milliseconds = duration > 10000 ? duration : duration * 1000;
                            const parsed = parser.parseLyricsPayload(payload, milliseconds);
                            if (!usable(parsed)) continue;
                            if (index > 0 && milliseconds) {
                                const end = Math.max(...(payload.lyrics || []).map(line => Number(line.time || 0) + Number(line.duration || 0)));
                                if (!Number.isFinite(end) || end > milliseconds + 3000 || end < milliseconds * .6) continue;
                            }
                            return { ...parsed, uri: info.uri || '', provider: 'lyricsplus', cacheVersion,
                                karaokeSource: parsed.karaoke ? 'lyricsplus' : null, error: null,
                                copyright: 'Lyrics from LyricsPlus.', isrc: isrc || null,
                                lyricsPlus: { mirror: base, type: payload.type || null,
                                    source: payload.metadata?.source || null, language: payload.metadata?.language || null,
                                    title: payload.metadata?.title || null, songWriters: payload.metadata?.songWriters || [],
                                    agents: payload.metadata?.agents || {}, songParts: payload.metadata?.songParts || [],
                                    totalDuration: payload.metadata?.totalDuration || null, cached: payload.cached ?? null,
                                    lookupTitle: candidate.title, normalizedTitle: index > 0 } };
                        } catch (error) {
                            if (controller.signal.aborted) throw error;
                            attempts.push({ host: base, status: 0, error: error.name || 'Error' });
                        }
                    }
                }
                throw new Error('No verified lyrics on the additional mirrors');
            };
            try {
                const result = await Promise.any([
                    native.then(result => { if (!usable(result)) throw new Error(result?.error || 'No lyrics'); return result; }),
                    extra()
                ]);
                lyricLookups.set(info.uri, { status: 'success', attempts, normalizedTitle: !!result.lyricsPlus?.normalizedTitle });
                return { ...result, cacheVersion };
            } catch {
                // Preserve the provider contract and retain transient diagnostics
                // instead of treating a throttled endpoint as a permanent miss.
                const retryable = controller.signal.aborted || attempts.some(item => item.status === 0 || item.status === 429 || item.status >= 500);
                lyricLookups.set(info.uri, { status: retryable ? 'temporary-error' : 'not-found', attempts });
                const result = await native.catch(() => null);
                return { ...(result || { error: 'No lyrics found', uri: info.uri }), cacheVersion,
                    retryable, lyricsLookup: lyricLookups.get(info.uri) };
            } finally {
                clearTimeout(timer);
                controller.abort();
                if (lyricLookups.size > 60) lyricLookups.delete(lyricLookups.keys().next().value);
            }
        };
        wrapped.hangulMirrorFallback = true;
        provider.getLyrics = wrapped;
    }
    function setFastLoading(enabled) {
        const manager = window.LyricsAddonManager;
        if (!manager?.setPreferLyricsTypeOverProviderOrderEnabled) return;
        const previousKey = PREFIX + 'loading-previous';
        if (!storage().get(previousKey)) storage().set(previousKey, JSON.stringify({
            typeFirst: manager.isPreferLyricsTypeOverProviderOrderEnabled()
        }));
        const previous = JSON.parse(storage().get(previousKey));
        const next = enabled ? false : previous.typeFirst;
        if (manager.isPreferLyricsTypeOverProviderOrderEnabled() !== next) {
            manager.setPreferLyricsTypeOverProviderOrderEnabled(next);
        }
        storage().set(PREFIX + 'fast-loading', String(enabled));
    }
    // The "〔문장 전체〕" (whole-sentence) grouping label that older source rows carry, as data, not screen text.
    const hideGroupingLabel = line => typeof line === 'string'
        ? line.replace(/^\s*(?:〔\uBB38\uC7A5\s*\uC804\uCCB4〕|\[\uBB38\uC7A5\s*\uC804\uCCB4\])\s*/u, '') : line;
    // The helper's own marker for a line without pronunciation data, "(발음 자료 없음)" (see bridge.py).
    const NO_READING = '(\uBC1C\uC74C \uC790\uB8CC \uC5C6\uC74C)';
    function cleanPronunciation(result) {
        return Array.isArray(result?.phonetic)
            ? { ...result, phonetic: result.phonetic.map(hideGroupingLabel) } : result;
    }
    function filterCachedPronunciation() {
        const cache = window.LyricsService.cache;
        if (cache.getTranslation.hangulLabelFilter) return;
        const original = cache.getTranslation;
        const filtered = async function (...args) {
            const result = await original.apply(this, args);
            if (args[2] !== true) return result;
            const metadata = result?.hangulReading;
            const activeProviders = window.AIAddonManager?.getEnabledProvidersFor?.('pronunciation') || [];
            const ours = args[3] === ID || !!metadata || (/^ko(?:-|$)/i.test(args[1] || '') &&
                activeProviders.length === 1 && activeProviders[0].id === ID);
            if (metadata?.generated_lines?.length && !automaticEnabled()) return null;
            // Rows generated by older offline kana rules are recomputed with the current rules.
            if (metadata?.generated_lines?.length && metadata.phonetics_version !== '2') return null;
            // Songs that fell back to automatic readings under older matching rules get one more lookup.
            if (metadata?.generated_lines?.length && metadata.matching_version !== '0.3.2') return null;
            // Made while a source did not answer: the song may have readings, so it is looked up again after the helper's wait.
            if (metadata?.generated_lines?.length && metadata.retry_at <= Date.now() / 1000) return null;
            if (ours && result?.phonetic?.includes(NO_READING) && metadata?.matching_version !== '0.3.2') return null;
            if (ours && automaticEnabled() && result?.phonetic?.includes(NO_READING)) return null;
            if (metadata) {
                rememberResult(args[0], metadata);
            }
            return cleanPronunciation(result);
        };
        filtered.hangulLabelFilter = true;
        cache.getTranslation = filtered;
        const originalSet = cache.setTranslation;
        if (typeof originalSet === 'function') cache.setTranslation = async function (...args) {
            if (args[2] === true && Array.isArray(args[3]?.phonetic)) {
                const pending = pendingResults.get(args[0]);
                if (pending && JSON.stringify(pending.phonetic) === JSON.stringify(args[3].phonetic)) {
                    args[3] = { ...args[3], hangulReading: pending.metadata };
                }
            }
            return originalSet.apply(this, args);
        };
    }

    function supersededError() {
        const error = new Error(t('lookup_superseded'));
        error.name = 'AbortError'; error.superseded = true;
        return error;
    }
    async function request(path, body, { signal, timeoutMs = 45000 } = {}) {
        const controller = new AbortController();
        const timer = setTimeout(() => controller.abort(), timeoutMs);
        const abort = () => controller.abort();
        signal?.addEventListener('abort', abort, { once: true });
        if (signal?.aborted) controller.abort();
        try {
            const response = await fetch(BASE + path, {
                method: body ? 'POST' : 'GET',
                headers: { 'X-Hangul-Language': language(),
                    ...(body ? { 'Content-Type': 'application/json', 'X-Hangul-Lyrics-Client': 'ivlyrics' } : {}) },
                body: body ? JSON.stringify(body) : undefined,
                signal: controller.signal,
                credentials: 'omit'
            });
            const result = await response.json();
            if ((response.status === 409 && result.superseded) ||
                (body?.foreground && body.track_id !== activeTrackId())) throw supersededError();
            if (!response.ok) {
                const error = new Error(result.error || t('readings_failed'));
                error.retryable = response.status === 404 || response.status === 429 || response.status >= 500;
                throw error;
            }
            return result;
        } catch (error) {
            if (signal?.aborted || (body?.foreground && body.track_id !== activeTrackId())) throw supersededError();
            if (error.superseded) throw error;
            if (error instanceof TypeError || error.name === 'AbortError') {
                const failure = new Error(t('helper_unreachable'));
                failure.retryable = true;
                throw failure;
            }
            if (error.name === 'SyntaxError') error.retryable = true;
            throw error;
        } finally {
            clearTimeout(timer);
            signal?.removeEventListener('abort', abort);
        }
    }

    function retryDelay(milliseconds, signal) {
        return new Promise((resolve, reject) => {
            const cleanup = () => signal.removeEventListener('abort', abort);
            const timer = setTimeout(() => { cleanup(); resolve(); }, milliseconds);
            const abort = () => { clearTimeout(timer); cleanup(); reject(supersededError()); };
            signal.addEventListener('abort', abort, { once: true });
            if (signal.aborted) abort();
        });
    }
    function resolveReadings(body) {
        const key = JSON.stringify(body);
        if (inflightLookups.has(key)) return inflightLookups.get(key);
        const controller = new AbortController();
        const checkTrack = () => {
            if (body.foreground && body.track_id !== activeTrackId()) controller.abort();
            if (controller.signal.aborted) throw supersededError();
        };
        const onSongChange = () => {
            if (body.foreground && body.track_id !== activeTrackId()) controller.abort();
        };
        if (body.foreground) Spicetify.Player.addEventListener?.('songchange', onSongChange);
        const deadline = Date.now() + 60000;
        const job = (async () => {
            const delays = body.foreground ? [0, 2000, 2000, 2000] : [0];
            for (let attempt = 0; attempt < delays.length; attempt++) {
                checkTrack();
                try {
                    const result = await request('/resolve', { ...body, retry_attempt: attempt }, {
                        signal: controller.signal, timeoutMs: Math.max(1, Math.min(45000, deadline - Date.now()))
                    });
                    checkTrack();
                    if (!result.valid || !Array.isArray(result.phonetic) || result.phonetic.length !== String(body.text).split('\n').length) {
                        const error = new Error(t('lines_mismatch'));
                        error.retryable = true;
                        throw error;
                    }
                    return { ...result, lookup_attempts: attempt + 1 };
                } catch (error) {
                    checkTrack();
                    const delay = delays[attempt + 1];
                    if (!error.retryable || !delay || Date.now() + delay >= deadline) throw error;
                    await retryDelay(delay, controller.signal);
                }
            }
        })().finally(() => {
            if (body.foreground) Spicetify.Player.removeEventListener?.('songchange', onSongChange);
            inflightLookups.delete(key);
        });
        inflightLookups.set(key, job);
        return job;
    }

    const storage = () => Spicetify.LocalStorage;
    const currentKey = () => window.SpotifyHangulLinks?.currentTrack?.()?.uri || Spicetify.Player.data?.item?.uri || '';
    function currentTitle() {
        const item = window.SpotifyHangulLinks?.currentTrack?.() || Spicetify.Player.data?.item;
        return item?.name || item?.metadata?.title || window.LyricsService?.getCurrentTrackInfo?.()?.title || '';
    }
    async function copyCurrentTitle() {
        const title = currentTitle();
        if (!title) {
            Spicetify.showNotification?.(t('select_song_to_copy'), true);
            return;
        }
        try {
            await Spicetify.Platform.ClipboardAPI.copy(title);
        } catch {
            Spicetify.showNotification?.(t('copy_failed'), true);
        }
    }
    // The helper starts the updater, which reports the result in its own window.
    async function checkForUpdate() {
        try {
            await request('/update/check', {}, { timeoutMs: 5000 });
            Spicetify.showNotification?.(t('update_checking'), false, 1500);
        } catch {
            Spicetify.showNotification?.(t('update_check_failed'), true);
        }
    }
    let footerCopyInstalled = false;
    function installFooterTitleCopy() {
        if (footerCopyInstalled || !window.document?.addEventListener) return;
        footerCopyInstalled = true;
        window.document.addEventListener('contextmenu', event => {
            const link = event.target?.closest?.('a');
            if (!link?.closest('[data-testid="now-playing-widget-v2"]') || link.textContent.trim() !== currentTitle()) return;
            event.preventDefault();
            event.stopPropagation();
            void copyCurrentTitle();
        }, true);
    }
    function sourceUrls() {
        try { return JSON.parse(storage().get(PREFIX + 'sources') || '{}'); }
        catch { return {}; }
    }

    function Settings() {
        const React = Spicetify.React;
        const h = React.createElement;
        // The address belongs to the song the window opened for. If the song changes while the window is open,
        // leaving the field must not write this address onto the next song.
        const [key] = React.useState(currentKey);
        const [url, setUrl] = React.useState(() => sourceUrls()[key] || '');
        const typedUrl = React.useRef(url);
        const [message, setMessage] = React.useState(() => t('checking_connection'));
        const [saveStatus, setSaveStatus] = React.useState('');
        const [urlError, setUrlError] = React.useState('');
        const [source, setSource] = React.useState(currentResult);
        const lookup = lyricLookups.get(key);
        const [automatic, setAutomatic] = React.useState(automaticEnabled);
        const [fast, setFast] = React.useState(() => storage().get(PREFIX + 'fast-loading') !== 'false');
        const reloadCurrentLyrics = () => {
            if (typeof window.reloadLyrics !== 'function') return false;
            try { window.reloadLyrics(); return true; } catch { return false; }
        };
        React.useEffect(() => {
            let active = true;
            request('/health').then(health => {
                if (!active) return;
                setMessage(t('connected'));
                // The helper's last request can belong to a prefetched track.
                // Only current-track metadata is a source for this settings view.
                if (!source) setSource(currentResult());
            }).catch(error => { if (active) setMessage(error.message); });
            return () => { active = false; };
        }, []);
        // Each setting is saved when it changes. The result goes on its own status line, because the
        // connection check above can still be writing the first one.
        const persist = write => {
            try {
                write();
                setSaveStatus(reloadCurrentLyrics() ? t('saved_reloaded') : t('saved'));
            } catch (error) { setSaveStatus(error.message); }
        };
        // Saves the address on Enter, on leaving the field and when the window closes (mounted = false, warns via
        // toast if discarded). An unchanged address does nothing, so Enter followed by leaving the field saves once.
        const commitUrl = async (value, mounted = true) => {
            const next = value.trim();
            const urls = sourceUrls();
            if (next === (urls[key] || '')) { if (mounted) setUrlError(''); return; }
            let parsed = null;
            try { parsed = next ? new URL(next) : null; } catch {}
            if (next && !(parsed && parsed.protocol === 'https:' && !parsed.username && !parsed.password && (!parsed.port || parsed.port === '443') &&
                (parsed.hostname === 'namu.wiki' || parsed.hostname.endsWith('.tistory.com') ||
                    (parsed.hostname === 'haneum.site' && /^\/songs\/[^/]+$/.test(parsed.pathname))))) {
                if (mounted) { setUrlError(t('invalid_source_url')); setSaveStatus(''); }
                else Spicetify.showNotification?.(t('invalid_source_url_discarded'), true);
                return;
            }
            if (!key) {
                if (mounted) { setUrlError(t('select_song_first')); setSaveStatus(''); }
                else Spicetify.showNotification?.(t('select_song_first'), true);
                return;
            }
            if (next) urls[key] = next; else delete urls[key];
            try {
                storage().set(PREFIX + 'sources', JSON.stringify(urls));
                if (mounted) setUrlError('');
                // Only the address changes what the song's stored pronunciation was built from, so only it clears the
                // song's cached row. The two checkboxes need no clearing: the cache filter drops automatic rows while
                // automatic pronunciation is off and rows with gaps while it is on, and fast display only reorders providers.
                const trackId = window.LyricsService?.getTranslationCacheId?.(key);
                if (trackId) await window.LyricsService.clearTranslationCache(trackId);
                const reloaded = reloadCurrentLyrics();
                if (mounted) setSaveStatus(reloaded ? t('saved_reloaded') : t('saved'));
            } catch (error) {
                if (mounted) setSaveStatus(error.message);
                else Spicetify.showNotification?.(error.message, true);
            }
        };
        // Closing the window with Esc can unmount it without the field losing focus first.
        React.useEffect(() => () => { void commitUrl(typedUrl.current, false); }, []);
        return h('div', { style: { display: 'grid', gap: '12px', lineHeight: '1.6', padding: '12px' } },
            h('strong', null, t('provider_name')),
            h('p', null, t('intro')),
            h('p', { role: 'status' }, message),
            lookup?.status === 'temporary-error' && h('p', null, t('lyrics_server_error')),
            source?.source_url && h('p', null,
                t('latest_source'), h('a', { href: source.source_url, target: '_blank', rel: 'noopener noreferrer' }, source.source_title || source.title || t('lyrics_page')),
                t('line_count', source.matched, source.total)),
            source?.generated_lines?.length > 0 && h('p', null, t('generated_lines', source.generated_lines.length)),
            h('p', null, t('cover_note')),
            h('label', null, t('source_url_label'),
                h('input', { value: url, onChange: event => { typedUrl.current = event.target.value; setUrl(event.target.value); setSaveStatus(''); },
                    onKeyDown: event => { if (event.key === 'Enter') void commitUrl(event.target.value); },
                    onBlur: event => { void commitUrl(event.target.value); },
                    placeholder: t('source_url_placeholder'),
                    'aria-invalid': urlError ? 'true' : undefined, 'aria-describedby': urlError ? 'hangul-source-url-error' : undefined,
                    style: { width: '100%', color: 'inherit', background: '#242424', padding: '9px', border: '1px solid ' + (urlError ? '#f15e6c' : '#777'), borderRadius: '6px' } })),
            urlError && h('small', { id: 'hangul-source-url-error', role: 'alert', style: { color: '#f15e6c' } }, urlError),
            h('small', null, t('autosave_note')),
            h('label', null,
                h('input', { type: 'checkbox', checked: automatic, onChange: event => {
                    const enabled = event.target.checked;
                    persist(() => { storage().set(PREFIX + 'automatic-fallback', String(enabled)); setAutomatic(enabled); });
                } }),
                ' ' + t('automatic_label')),
            h('small', null, t('automatic_note')),
            h('label', null,
                h('input', { type: 'checkbox', checked: fast, onChange: event => {
                    const enabled = event.target.checked;
                    persist(() => { setFastLoading(enabled); setFast(enabled); });
                } }),
                ' ' + t('fast_label')),
            h('div', { style: { display: 'flex', alignItems: 'center', gap: '10px', flexWrap: 'wrap' } },
                h('p', { role: 'status', style: { margin: 0 } }, saveStatus),
                saveStatus && h('button', { type: 'button', onClick: () => {
                    setSaveStatus(reloadCurrentLyrics() ? t('reloaded_now') : t('reload_unavailable'));
                }, style: { background: 'transparent', color: 'inherit', border: '1px solid #ffffff50', borderRadius: '16px', padding: '4px 12px', cursor: 'pointer', font: 'inherit' } }, t('reload_now'))),
            h('small', null, t('footer_note')));
    }

    function setVisual(key, value) {
        storage().set('ivLyrics:visual:' + key, String(value));
        if (typeof CONFIG !== 'undefined' && CONFIG.visual) CONFIG.visual[key] = value;
        if (window.CONFIG?.visual) window.CONFIG.visual[key] = value;
    }

    const addon = {
        id: ID,
        name: t('provider_name'),
        author: 'ForUltraplayer',
        version: '1.0.2',
        description: { ko: STRINGS.ko.provider_description, en: STRINGS.en.provider_description },
        supports: { pronunciation: true, translate: false, metadata: false, tmi: false,
            lyricsStudy: false, characterPronunciation: false, culturalAnnotations: false, wordSupplements: false },
        async init() {
            const manager = window.AIAddonManager;
            void ensureLinkPlayer().catch(error => console.warn('[SpotifyHangul] ' + error.message));
            installFooterTitleCopy();
            installLyricsPlusFallback();
            setFastLoading(storage().get(PREFIX + 'fast-loading') !== 'false');
            if (storage().get(PREFIX + 'configured') !== 'true') {
                const previous = {};
                const keys = ['translate:target-language', 'translate:pronunciation-notation',
                    'translation-mode:japanese', 'translation-mode-2:japanese'];
                for (const key of keys) previous[key] = storage().get('ivLyrics:visual:' + key);
                previous.providerOrder = manager.getProviderOrder();
                previous.capabilities = {};
                for (const provider of manager.getAddons()) {
                    if (provider.id === ID || !provider.supports?.pronunciation) continue;
                    previous.capabilities[provider.id] = manager.getAddonSetting(provider.id, 'capability:pronunciation', null);
                    manager.setCapabilityEnabled(provider.id, 'pronunciation', false);
                }
                storage().set(PREFIX + 'previous', JSON.stringify(previous));
                manager.setProviderEnabled(ID, true);
                manager.setCapabilityEnabled(ID, 'pronunciation', true);
                manager.setProviderOrder([ID, ...manager.getProviderOrder().filter(id => id !== ID)]);
                setVisual('translate:target-language', 'ko');
                setVisual('translate:pronunciation-notation', 'translation');
                setVisual('translation-mode:japanese', 'gemini_romaji');
                setVisual('translation-mode-2:japanese', 'none');
                storage().set(PREFIX + 'configured', 'true');
            }
            // Repair the initial local build's language-code/name mismatch once.
            if (storage().get(PREFIX + 'display-config-version') !== '1') {
                const previous = JSON.parse(storage().get(PREFIX + 'previous') || '{}');
                for (const key of ['translation-mode:japanese', 'translation-mode-2:japanese']) {
                    if (!(key in previous)) previous[key] = storage().get('ivLyrics:visual:' + key);
                }
                storage().set(PREFIX + 'previous', JSON.stringify(previous));
                setVisual('translation-mode:japanese', 'gemini_romaji');
                setVisual('translation-mode-2:japanese', 'none');
                storage().set(PREFIX + 'display-config-version', '1');
            }
            if (Spicetify.Menu?.Item) new Spicetify.Menu.Item(t('menu_settings'), false, () => {
                Spicetify.PopupModal.display({ title: t('menu_settings'), content: Spicetify.React.createElement(Settings), isLarge: true });
            }).register();
            if (Spicetify.Menu?.Item) new Spicetify.Menu.Item(t('menu_copy_title'), false, copyCurrentTitle).register();
            if (Spicetify.Menu?.Item) new Spicetify.Menu.Item(t('menu_update', addon.version), false, checkForUpdate).register();
            if (Spicetify.ContextMenu?.Item) new Spicetify.ContextMenu.Item(t('copy_title'),
                ([uri]) => { if (uri === currentKey()) return copyCurrentTitle(); },
                uris => uris.length === 1 && !!currentKey() && uris[0] === currentKey()
            ).register();
        },
        getSettingsUI: () => Settings,
        async testConnection() { return (await request('/health')).app === 'ivLyricsHangul'; },
        async translateLyrics({ trackId: requestedTrackId, title, artist, text, lang, wantSmartPhonetic, pronunciationNotation, sourceLang, onLine }) {
            if (!wantSmartPhonetic || !/^ko(?:-|$)/i.test(lang || '') ||
                (pronunciationNotation && pronunciationNotation !== 'translation') ||
                (sourceLang && sourceLang !== 'auto' && !/^ja(?:-|$)/i.test(sourceLang))) {
                throw new Error(t('japanese_only'));
            }
            const trackKey = currentKey();
            const urls = sourceUrls();
            const sourceUrl = requestedTrackId
                ? Object.entries(urls).find(([uri]) => window.LyricsService.getTranslationCacheId?.(uri) === requestedTrackId)?.[1] || ''
                : urls[trackKey] || '';
            const trackId = requestedTrackId || window.LyricsService.getTranslationCacheId?.(trackKey);
            const result = cleanPronunciation(await resolveReadings({ title, artist, text,
                source_url: sourceUrl, automatic_fallback: automaticEnabled(),
                track_id: trackId || '', foreground: !!trackId && trackId === activeTrackId() }));
            if (!result.valid || !Array.isArray(result.phonetic) || result.phonetic.length !== String(text).split('\n').length) {
                throw new Error(t('lines_mismatch'));
            }
            const { phonetic, ...metadata } = result;
            rememberResult(trackId, metadata);
            if (trackId) {
                pendingResults.set(trackId, { phonetic, metadata });
                if (pendingResults.size > 50) pendingResults.delete(pendingResults.keys().next().value);
            }
            if (typeof onLine === 'function') result.phonetic.forEach((line, index) => onLine(index, line, { provider: ID, final: true }));
            return { phonetic: result.phonetic, hangulReading: metadata };
        }
    };
    window.HangulLyricsProvider = { addon, getLastResult: currentResult, getLookupStatus: uri => lyricLookups.get(uri || currentKey()) || null,
        ensureLinkPlayer };
    let attempts = 0;
    const register = () => {
        if (window.AIAddonManager && window.Spicetify?.LocalStorage && window.LyricsService?.cache?.getTranslation) {
            filterCachedPronunciation();
            window.AIAddonManager.register(addon);
            void ensureLinkPlayer().catch(error => console.warn('[SpotifyHangul] ' + error.message));
        } else if (++attempts < 120) setTimeout(register, 500);
    };
    register();
})();
