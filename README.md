# MDM Flix 0.7.0

This batch connects the TMDB catalogue to MDM Link 0.1.1's real source API. Link supports Free, Debrid and Combined modes, Internet Archive direct files, Torrentio torrent metadata and three configurable stream-provider slots. See MDM Link's README for coverage and limitations. Core 1.0.0 and Link 0.1.1 are required dependencies.

Select MDM Link explicitly in Flix's General settings to use Link. Auto keeps the existing CocoScrapers behavior. Provider Settings and AllDebrid Tools actions follow the selected provider. Link imports existing Flix authorisation once inside Kodi; later account settings/disconnect remain separate. Free/direct playback does not require Flix AllDebrid credentials. Source labels distinguish Free/direct from AllDebrid/unchecked.

## CocoScrapers playback setup

Install/enable CocoScrapers 1.0.39 or later from its own repository. This is an optional
dependency: browsing works without it. Flix does not bundle or modify third-party scraper code.
Keep Scraper Provider on Auto or CocoScrapers. Tools â†’ Provider Settings opens CocoScrapers;
only enabled CocoScrapers torrent providers are searched.

Tools â†’ Authorise AllDebrid displays a PIN. Visit https://alldebrid.com/pin/ on your browser,
enter it, and keep the Kodi dialog open. Alternatively enter your own API key in Flix settings.
No credentials are required in chat. Check AllDebrid account shows subscription/auth status.
Disconnect removes the local key and source session; revoke keys separately in AllDebrid if needed.
Account identifiers, email addresses and keys are not shown in diagnostics.

Click a movie or episode to use your playback preference directly. Source Select opens the
source results; Autoplay searches and resolves only the top result. Shows open seasons and
episodes first. Title information is on the context menu (hold/menu, keyboard C, right-click).
The main Search opens one keyboard and returns mixed Film/TV results, with query-preserving
pagination; separate browse searches remain available. Link Free mode also supplies direct
video. If Autoplay fails, choose Source Select and try another candidate. Debrid sources sort before free sources. When both types are returned, open AllDebrid sources, Free sources or All sources; each folder shows its count. These folders reuse the same search and source session. Results are a scrolling list, with no separate next page. Search again if a source list expires or another search replaces it.

Source labels say unchecked: the current documented AllDebrid API has no instant-availability
endpoint. Only a selected source is uploaded to your account, never every search result.
An uncached source can start an AllDebrid transfer; cancelling/timeout returns control but
does not delete that account transfer. Manage transfers in AllDebrid. Preparation is bounded
to 45 seconds total after source search; retry the same result later when ready. Polls wait at least 5 seconds.

CocoScrapers search is bounded to 45 seconds with at most six daemon workers; Link search uses 30 seconds and at most five workers; individual third-party
requests already in flight cannot be forcibly stopped, but no further work starts on cancel.
Sessions expire after 30 minutes; a newer source search replaces the previous list.
Sessions contain original candidates and public title metadata, not local API keys or
AllDebrid-resolved signed URLs. Original direct-provider URLs can contain signed access
parameters and remain in the local session until replaced or cleared. Kodi settings mask the key but do not encrypt it on disk.

Torrent folders are flattened, non-video/sample/trailer files excluded, and episode numbers
matched explicitly (including season 0). Multiple matching files prompt for selection.
Ambiguous/unmatched episodes are never replaced with an arbitrary video. Movie results with
multiple videos also prompt; provider title filtering handles release matching.
Only ordinary HTTP(S) playable URLs reach Kodi. HLS plays natively; DASH requires enabled
InputStream Adaptive. Playback startup/runtime failures remain Kodi/platform acceptance.

API contracts: https://docs.alldebrid.com/
Third-party repository: https://github.com/CocoJoe2411/repository.cocoscrapers


## Setup

Install from the development repository with MDM Core 1.0.0 or later.
In Flix Settings â†’ TMDB, enter either your API Read Access Token (preferred)
or your v3 API key. When both are present, the token is used.
Obtain credentials from https://www.themoviedb.org/settings/api.
Enter credentials in Kodi only; do not share them in chat or screenshots.
Fields are masked in the UI; Kodi's settings storage is not an encrypted vault.
Metadata language defaults to en-GB; use a language-region code such as en-US.

## Browse

Movies and TV Shows provide Popular, weekly Trending and Search.
Next page preserves the query. Use Kodi Back to return to previous pages.
TV shows open seasons, including Specials (season 0), then episode lists.
Movies and episodes open information with TMDB IDs and episode coordinates.
Catalogue entries now expose the configured playback route.
Tools â†’ Test Playback retains the existing fixed demo stream.
Provider/playback settings control this batch.

Responses are cached through Core: lists/search for 10 minutes, details for one hour.
Changing credentials or language uses a different hashed cache namespace.
Failed responses are never cached. Artwork uses TMDB HTTPS image URLs.
Diagnostics shows configuration status only, never credentials.

## Credits and API references

This product uses the TMDB API but is not endorsed or certified by TMDB.
TMDB: https://www.themoviedb.org
Tools â†’ About / TMDB credits contains the attribution and official logo.
https://developer.themoviedb.org/docs/authentication-application
https://developer.themoviedb.org/reference/movie-popular-list
https://developer.themoviedb.org/docs/search-and-query-for-details
https://developer.themoviedb.org/docs/image-basics
https://developer.themoviedb.org/docs/faq

Local checks use simulated Kodi APIs and TMDB fixtures; authenticated live API,
Kodi UI/back navigation and Firestick acceptance are tracked separately.


## Device tuning
Device-local profiles, reversible tuning, bounded worker/search/request settings and reported-quality limits. Light Flix artwork reduces image size and omits catalogue fanart. Unknown quality is configurable. TV/decoder capability is not inferred from the Kodi screen. Portable builds exclude device tuning; external scraper requests may finish after a deadline. No bandwidth ranking or cache/widget tuning in this release.
Use Conf Device profiles to preview/apply Low memory or Balanced and undo the last application. Low memory: Flix 2 workers, Link 1 worker, 90s search, 30s requests, Light artwork. Balanced: Flix 6 / Link 5 workers, 45s / 30s search, 15s requests, Standard artwork. Total memory at or below 2048 MB suggests Low memory; free-memory fluctuations do not reapply settings. Quality filtering happens after provider retrieval and again before resolving; both Flix and Link limits apply to Link playback. Set unknown quality to Hide for strict filtering, at the cost of fewer results. This is a preset, not a measured performance optimisation.


## Connection and file-size preferences
Connection speed, maximum reported GiB, explicit missing-metadata controls, estimated average bitrate with 25% reserve, and Quality/Connection/Smallest ordering. Debrid priority preserved; manual selection and single-source autoplay use the same limits. Device-local preferences; no speed probe or stability guarantee. Whole episode-pack sizes do not produce episode bitrate estimates. Conf provides preview/apply/undo for both addons.
Size uses GiB (1024^3 bytes), not decimal GB. Mbps uses 1,000,000 bits/s. Enter your own connection capacity; 0 disables connection classification. Average bitrate = reported size * 8 / title duration; 75% of entered speed is the budget. Variable bitrate peaks, host throughput and runtime accuracy can differ. Connection order: debrid first, then within each access group Fits estimate, Unknown, Above budget; quality breaks ties. Smallest order: debrid first, smaller reported sizes first, unknown last. A positive size cap filters size before sorting, including in Connection mode. Hide unknown size only acts with a positive size cap; Hide unknown bitrate/Above budget only acts with a positive connection. Defaults preserve quality order without new filtering. Torrent/package-size caps are conservative; an excluded pack may contain smaller eligible files. Current source limits are checked again before resolution and against debrid file/stream metadata where supplied. Returned metadata is not a verified download quota.

Home widgets use the same title click actions. Skin 0.2.0 repairs first-load updates and refreshes mode-sensitive rows after its Flix settings dialog closes. Reopen a catalogue page after changing the playback preference externally. Artwork disk caching is still managed by Kodi; custom bounded MDM-owned cache eviction is a future milestone.


## Playback reliability repair

The selected debrid file keeps the release's reported resolution when the filename omits it. An explicit file resolution takes precedence and higher quality remains subject to the chosen cap. Size and bitrate checks use actual file bytes where supplied; unknown metadata stays unknown. File-selection errors distinguish unavailable/no-video file lists, an unmatched episode and specific quality/size/connection exclusions. Preferences from both Flix and the selected provider are respected.

AllDebrid readiness and delayed-link preparation share one 45-second resolution budget, after the separately bounded source search. Requests use the smaller of their existing timeout and remaining resolution budget. Progress identifies checking, downloading/preparing, file matching and link generation; cancellation remains available. Transfers are not deleted on timeout. Autoplay still resolves only the top ranked source, without bulk transfers or a new fallback loop. Ranking is not an availability guarantee.

The earlier 2 Mbps and 2 GiB test values are restrictive preferences, not a measured connection. A 2 Mbps input has a 1.5 Mbps estimated budget. Above-budget filtering depends on the Show/Hide choice. Use actual measured capacity, or 0 to disable that estimate; retain a file-size cap if it is intentional. This release never resets user preferences.

The preparation budget excludes time spent deliberately choosing among matching files. An in-flight network call uses its remaining timeout; cancellation is checked between those calls and during preparation waits.


## Bounded Autoplay resolution fallback

Flix 0.8.0 / Link 0.4.0: Autoplay tries up to three unique eligible candidates in existing preference order (General > Autoplay maximum sources: 1, 2 or 3). Only explicit source-local failures permit the next candidate. Cancel, account/configuration/network/rate-limit errors, an unready AllDebrid download/delayed link, and budget exhaustion stop the sequence. No parallel/bulk uploads or cache probing occurs. Source Select retains its normal selected-release preparation.

The automatic resolver shares one 75-second budget after source search, with the existing 45-second per-candidate preparation maximum. It deduplicates magnet hashes/identical URLs, rechecks filters and hands Kodi one successful resolved URL. Diagnostics report status/counts without URLs, hashes, titles, accounts or credentials. Status resolved means URL handoff, not verified video playback. Errors after Kodi receives that URL do not trigger automatic retries in this batch; the reported failure was in MDM/AllDebrid resolution.


0.8.1 — 16 October 2026
Autoplay rechecks pending readiness up to three times at two-second intervals, then advances within the existing three-candidate/75-second bounds. Selected pending magnets may remain in AllDebrid; no automatic deletion or all-results upload. Account/network failures and cancellation still stop. Flix reads an atomic timestamped URL-free report, ignores the legacy summary setting and distinguishes URL handoff from confirmed playback.


0.9.0 — 17 October 2026
My Library: persistent saved films/shows, My List and up to 19 named lists, rename/delete, add/remove/reorder, personal 1–10 ratings/clear, film/TV/rated filters. Open from Flix/Films/TV; use poster context menu My Library (episodes manage their parent show). Browsing saved titles uses local metadata and respects existing direct-click playback settings. Ratings are personal and distinct from TMDB. Local bounded SQLite transactions keep identities separate from source URLs/credentials. This initial library is device-local and not included in Conf's portable settings builds. Resume/watched state, trailers, cloud list export/import and artwork eviction remain planned.


0.10.0 — 17 October 2026
Device-local Resume/Start again, Continue Watching and watched/history controls. Only tagged MDM movie/episode video after AV start is observed; periodic checkpoints every 15 seconds, local progress by stable catalogue identity, no source URLs or network sync. Home has Continue Watching/My List shortcuts; Kodi favourites remain under Flix home. Saving personal lists/ratings remains separate. Movies/episodes under 60 seconds or unknown duration never auto-complete; known videos at >=90% are marked watched. Progress is device-local and excluded from current Conf portable builds. MDBList is the recommended future connected tracker; linking/sync and self-hosting are not implemented in this release.


## Episode controls (0.11.1)

Settings → Episode controls chooses Chapters, Watch percentage or Seconds from end for Next episode. Missing credit markers use the seconds fallback. Hold/menu on a show or episode → Episode controls / Intro preset to save intro start and end (seconds or M:SS), use labelled chapters with that range as fallback, or turn the show off. Saved ranges apply to all episodes of the show; different edits/seasons may need a replacement range. The new-shows toggle controls shows without a saved preset.

Prompts offer Skip intro / Next episode and Keep watching, disappear after 15 seconds, and never start playback automatically. Next uses your existing Autoplay or Source Select setting and TMDB aired episode order. Chapter support depends on Kodi and the file; generic numbered chapters are not assumed to be intros/credits. No timing is detected from video/audio. Presets stay on this device and are excluded from portable builds.

Chapter preference is on by default: labelled chapters override percentage/seconds/custom ranges; turn it off for strict chosen timings. Source sorting offers Off, Tie-breaker or Prefer known chapters. This uses explicit provider flags or a bounded 90-day cache learned from played episodes; unknown sources are neutral. No pre-play stream probe is performed, and chapters do not guarantee intro/credits labels. Debrid precedence and all hard quality/size/connection filters remain in force. The strong preference precedes the selected quality/connection/size order within each debrid group.


## Runtime-aware timings (0.12.0)

Background timing lookups use public TheIntroDB v4 and IntroDB reads. No account/key needed, and no media file is probed. File-labelled chapters remain first when preferred; automatic online ranges require a pinned episode identity, service release runtime within 5 seconds of the actual file, confidence at least 0.8 and at least two reports. Ambiguous similarly close versions and out-of-bounds ranges are rejected. Equal runtime is compatibility evidence, not proof of an identical edit. No timestamps are scaled or shifted to fit.

IntroDB currently supplies episode-level timings without release runtime, so those remain suggestions until you confirm one for the exact playing file. Hold/menu on an episode → Intro / outro timing information to inspect provenance, recheck a pending lookup, confirm a suggestion, or save corrected start/end times. Corrections are bound to the hashed release/episode and runtime; they do not overwrite show presets or submit anything online. Global online lookup off retains explicit local confirmations and show presets.

Settings → Connection / file size → Intro runtime-match priority controls Off / Tie-breaker / Prefer runtime match. Only explicit reported file runtime or a 90-day observed runtime can receive a boost. TMDB catalogue duration is only a lookup hint. Many scrapers do not report file runtimes, so unknown sources remain neutral. Debrid grouping and hard quality/size/connection filters still apply.

One background worker fetches at most three runtime versions per episode job, uses a bounded durable queue, per-provider daily budget and backoff, caches successful ranges for seven days and no-data for one day. Local SQLite metadata caches are bounded; no video/audio or new artwork cache. Outages and no coverage fall back to existing chapters/manual/percentage/remaining settings without blocking playback.

### Quality and size preferences

Choose Selected quality = 1080p and Quality filter = Exact with lower-quality fallback enabled to prefer 1080p, then lower known qualities. Disable "Try lower qualities if preferred quality cannot play" for strict 1080p only. Higher and unknown qualities remain excluded. Source order = Smallest sorts known reported sizes ascending within each access group; Largest reverses that order. Unknown sizes stay last. AllDebrid checks the selected file against the same quality and size filters. Reported torrent/package sizes may differ from the selected episode file.

### Episode continuation

MDM shared catalogue matches are the sole automatic timing provider. Streams are never selected for embedded chapters or IntroDB timing matches. Watch percentage and Seconds from end use their own selected values; MDM timings falls back to Seconds from end when no matched marker exists. The countdown setting controls early autoplay only. Natural file end continues to the next episode even with countdown disabled, subject to the Still Watching gate, episode controls being enabled and a released successor being available. Stop, playback error and switching away cancel end ownership. Source-local not-ready failures try another eligible source within the configured attempt limit and 75-second resolution budget; cancellation, account errors and service cooldowns stop the run.

Lower-quality fallback retains all size, connection, provider and account limits. Source-local failures permit another candidate; cancellation and account/service errors still stop. Flix limits attempts per quality and uses one 75-second resolution budget, with at most 30 candidates total.


## Expanded title panel (0.17.42)

Films and shows open a title panel from Home and catalogue results. Play always uses autoplay; Play (Source Select) always opens source selection. Shows offer Episodes and use the saved current/next episode when available. More options retains Rescrape & Select, Rescrape & Auto and explicit device-local lists. Back returns to the selected card.

On preview-enabled devices, the panel keeps a running preview of the same title or starts its muted preview after five seconds. The bold Press UP cue uses the detected keyboard or Fire TV remote icon. UP promotes the preview to fullscreen and restores the previous audio state. Basic modes retain manual Watch Trailer.

When MDBList viewing sync is enabled, My List uses the account's Watchlist and ratings use MDBList's rating API. Like means 10/10; selecting Liked clears that rating. A separate Rate button offers the full scale. Changes are saved to an account-scoped durable queue and shown immediately, then read back from MDBList before being marked complete. Failed or unconfirmed changes remain queued; rate limits delay retries. Background snapshots refresh every five minutes and the Home refresh action requests a new pull. Existing local lists are never silently uploaded. With sync off, title actions use the local My List and ratings.

Fire TV acceptance: check the expanded panel, both Play choices, five-second preview and UP promotion. Add/remove a Watchlist title and rate it, then refresh on a second connected device to confirm the live account round trip.


### Trailer replay and quiet loading (0.17.43)

Each explicit trailer and automatic preview uses a fresh non-resuming playback URL and refreshes the official TMDB trailer listing. Finished player items no longer count as active playback. Previous request/loading state is discarded without deleting YouTube account data or unrelated caches. Preview lookups are generation-scoped, bounded and ignored after cancellation or timeout; late results cannot clear or start a newer attempt.

MDM Skin 0.4.2 keeps artwork visible and hides busy/progress circles only while an MDM trailer is resolving. The quiet-loading marker clears when video actually starts, ends, fails, is cancelled or times out. Setup/error dialogs and ordinary feature/update loading remain visible. Slow or failed loads return to artwork rather than holding a spinner indefinitely.


### Title-only previews, loading notice and audible fullscreen (0.17.44)

Browsing or hovering Home cards never starts a trailer. Open a film/show to get its five-second muted preview, subject to the existing device/mode preference. The renamed preview setting retains its stored value. Manual Watch Trailer remains available.

A passive themed Trailer loading... notice replaces the rings while Kodi resolves a trailer. It adds no window, focus target or input lock and disappears with the owned loading state. Press UP explicitly unmutes Kodi when promoting a preview, including if Kodi was already muted before the preview. Dismissing an unpromoted preview continues to preserve the previous mute state. No volume level is changed.

## Bundled trailer playback

Flix requires YouTube (MDM Patched) 7.4.4a+mdm.2. Kodi installs the dependency
alongside Flix. One basic setup offer appears on an idle MDM Home or Flix menu;
existing configured users are left alone. Setup changes only playback options,
leaving account keys and sign-in data intact. Automatic previews still require
Full mode. Manual setup is in Device tuning or MDM Conf.

Both manual trailers and previews reject unverified YouTube builds, including
newer versions from another repository. Only add a build to the explicit
approval set after testing it. A rejected build is left installed; the setup
action opens the MDM repository so the user can choose the tested build.

The setup check confirms local configuration, not online availability. It does
not sign into Google or request/replace user account credentials.


### Player and search review (0.17.47)

The MDM player bottom bar contains transport, Episodes, Audio & Subtitles, Next Episode and player settings. Audio/subtitle changes use the actual active stream indices; subtitle downloads use Kodi’s configured subtitle service. Episode navigation stays available independently of intro/outro prompt toggles.

The title sheet includes an inline season chooser, aired episodes and saved viewing progress. Play and Play (Source Select) remain explicit. Rate opens Clear rating plus 1/10–10/10. My List toggles the selected Local/MDBList watchlist immediately and retains the existing verified sync queue. Other lists, including the hold/menu action on My List, are clearly device-local.

Search shows only TV shows and films, preserves catalogue relevance order, and waits five idle seconds before querying. A single worker coalesces edits and discards stale responses. Recent searches and already-loaded titles provide completion suggestions. Desktop typing works directly in the field; the visible keyboard supports remotes. When Android voice search is enabled the existing Amazon helper opens automatically, and remains available from its button.

Normal video and explicit trailers unmute at handoff/startup. Only an owned automatic preview can remain muted; UP enables audio. MDM Subs 0.2.1 and the confirmed YouTube 7.4.4a+mdm.2 build are required dependencies. Existing subtitle-service preferences are preserved.
