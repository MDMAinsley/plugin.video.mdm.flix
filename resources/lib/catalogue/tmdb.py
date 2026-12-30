"""Application-authenticated TMDB requests using the shared Core helpers."""
from resources.lib import device_policy
import hashlib
import json
import re
from urllib.parse import urlencode

try:
    from resources.lib.catalogue._tmdb_public_key import DEFAULT_TMDB_API_KEY
except ImportError:
    DEFAULT_TMDB_API_KEY = ""


class CatalogueError(Exception):
    pass


def number(value, minimum=0, maximum=None):
    if not (type(value) is int or isinstance(value, str) and re.fullmatch(r"[0-9]+", value)):
        raise CatalogueError("This catalogue link is invalid. Return to Movies or TV Shows.")
    try:
        result = int(value)
    except (TypeError, ValueError, OverflowError):
        raise CatalogueError("This catalogue link is invalid. Return to Movies or TV Shows.")
    if isinstance(value, bool) or result < minimum or (maximum is not None and result > maximum):
        raise CatalogueError("This catalogue link is invalid. Return to Movies or TV Shows.")
    return result


class TMDB:
    BASE = "https://api.themoviedb.org/3/"

    def __init__(self, addon, core, *, cache_only=False):
        self.core = core
        self.addon = addon
        self.cache_only = cache_only
        self.token = addon.getSetting("tmdb_token").strip()
        self.key = addon.getSetting("tmdb_api_key").strip() or DEFAULT_TMDB_API_KEY
        language = addon.getSetting("tmdb_language").strip() or "en-GB"
        self.language = language if re.fullmatch(r"[a-z]{2}-[A-Z]{2}", language) else "en-GB"

    @property
    def configured(self):
        return bool(self.token or self.key)

    @staticmethod
    def valid(data, field=None):
        return (isinstance(data, dict) and data.get("success") is not False and
                (isinstance(data.get(field), list) if field else type(data.get("id")) is int and data["id"] > 0))

    def request(self, endpoint, params=None, field=None, ttl=600, *, refresh=False):
        if not self.configured:
            raise CatalogueError("Enter your TMDB read token or API key in MDM Flix Settings → TMDB, then reopen this page.")
        if self.core is None:
            raise CatalogueError("MDM Core is unavailable. Enable or reinstall MDM Core 1.0.0 or later.")
        query = dict(params or {})
        query.setdefault("language", self.language)
        # Hash credentials and query for the cache key; plugin URLs contain no credentials.
        auth = self.token or self.key
        digest = hashlib.sha256(json.dumps([auth, endpoint, query], sort_keys=True).encode("utf-8")).hexdigest()
        cache_key = "plugin.video.mdm.flix:tmdb:" + digest
        try:
            cached = self.core.cache.get_cache(cache_key)
        except Exception:
            cached = None
        if not refresh and self.valid(cached, field):
            return cached
        if self.cache_only:
            raise CatalogueError('This catalogue page is not cached.')
        headers = {"Accept": "application/json"}
        if self.token:
            headers["Authorization"] = "Bearer " + self.token
        else:
            query["api_key"] = self.key
        try:
            data = self.core.network.download_json(self.BASE + endpoint + "?" + urlencode(query), timeout=device_policy.integer(self.addon,"device_request_timeout",15,10,60), headers=headers)
        except Exception:
            data = None
        if not self.valid(data, field):
            raise CatalogueError("TMDB could not load this page. Check your credentials and internet connection, then try again.")
        try:
            self.core.cache.set_cache(cache_key, data, ttl=ttl)
        except Exception:
            pass  # A cache failure must not prevent browsing a valid response.
        return data

    def listing(self, media, kind, page=1, query=""):
        if media not in ("movie", "tv") or kind not in ("popular", "trending", "search", "christmas", "now_playing"):
            raise CatalogueError("Unknown catalogue list.")
        params = {"page": number(page, 1, 500)}
        if kind == "christmas":
            if media != "movie":raise CatalogueError("Christmas films are a movie catalogue.")
            from datetime import date
            params.update(with_keywords="207317", include_adult="false", sort_by="popularity.desc")
            params["primary_release_date.lte"] = date.today().isoformat()
            return self.request("discover/movie", params, field="results")
        if kind == "now_playing":
            if media != "movie":raise CatalogueError("In cinemas is a movie catalogue.")
            params["region"] = self.language.rsplit("-", 1)[1]
            return self.request("movie/now_playing", params, field="results")
        endpoint = media + "/popular"
        if kind == "trending":
            endpoint = "trending/" + media + "/week"
        elif kind == "search":
            endpoint = "search/" + media
            params.update(query=query, include_adult="false")
        return self.request(endpoint, params, field="results")

    def search_all(self, query, page=1):
        if not isinstance(query, str) or not query.strip() or len(query) > 200:
            raise CatalogueError("Enter a search of 1 to 200 characters.")
        return self.request("search/multi", {"query": query.strip(),
            "page": number(page, 1, 500), "include_adult": "false"}, field="results")

    def details(self, media, tmdb_id):
        if media not in ("movie", "tv"):
            raise CatalogueError("Unknown media type.")
        return self.request(media + "/" + str(number(tmdb_id, 1)), ttl=3600)

    def season(self, tmdb_id, season):
        return self.request("tv/{}/season/{}".format(number(tmdb_id, 1), number(season)), field="episodes", ttl=3600)

    @staticmethod
    def image(path, size="w500"):
        if not isinstance(path, str) or not re.fullmatch(r"/[A-Za-z0-9_.-]+", path):
            return ""
        return "https://image.tmdb.org/t/p/" + size + path
