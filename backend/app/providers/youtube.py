"""YouTube Data API v3 video search (SPEC §7). Metadata only — no downloads, no transcripts."""

import re
from datetime import datetime

import httpx

from app.providers.base import Provenance, ProviderError
from app.providers.video_search import (
    VideoCandidate,
    VideoSearchProvider,
    VideoSearchQuery,
    VideoSearchResult,
)

API = "https://www.googleapis.com/youtube/v3"
_DURATION = re.compile(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?")


def parse_duration(iso: str | None) -> int | None:
    """ISO 8601 duration (PT1H2M3S) → seconds."""
    if not iso:
        return None
    m = _DURATION.fullmatch(iso)
    if not m:
        return None
    d, h, mi, s = (int(x or 0) for x in m.groups())
    return d * 86400 + h * 3600 + mi * 60 + s


class YouTubeSearchProvider(VideoSearchProvider):
    name = "youtube"
    is_mock = False

    def __init__(self, api_key: str, timeout: float, transport: httpx.BaseTransport | None = None):
        self.api_key = api_key
        self.client = httpx.Client(base_url=API, timeout=timeout, transport=transport)

    def _get(self, path: str, params: dict) -> dict:
        try:
            res = self.client.get(path, params={**params, "key": self.api_key})
        except httpx.TimeoutException as exc:
            raise ProviderError(self.name, path, "timeout") from exc
        except httpx.HTTPError as exc:
            raise ProviderError(self.name, path, "connection_error") from exc
        if res.status_code == 403 and "quota" in res.text.lower():
            raise ProviderError(self.name, path, "quota_exceeded")
        if res.status_code >= 400:
            raise ProviderError(self.name, path, f"http_{res.status_code}")
        try:
            return res.json()
        except ValueError as exc:
            raise ProviderError(self.name, path, "invalid_json") from exc

    def search(self, query: VideoSearchQuery) -> VideoSearchResult:
        terms = " ".join(x for x in (query.topic, query.subject, query.academic_level) if x)
        found = self._get(
            "/search",
            {
                "part": "snippet",
                "type": "video",
                "q": terms,
                "maxResults": min(25, max(query.max_results * 3, 10)),
                "relevanceLanguage": query.language,
                "safeSearch": "strict",
                "videoEmbeddable": "true",
            },
        )
        ids = [i["id"]["videoId"] for i in found.get("items", []) if i.get("id", {}).get("videoId")]
        if not ids:
            return VideoSearchResult(
                provider=self.name, provenance=Provenance.EXTERNAL, candidates=[]
            )
        details = self._get(
            "/videos", {"part": "snippet,contentDetails,statistics", "id": ",".join(ids)}
        )
        candidates = []
        for item in details.get("items", []):
            sn = item.get("snippet", {})
            published = sn.get("publishedAt")
            candidates.append(
                VideoCandidate(
                    video_id=item["id"],
                    url=f"https://www.youtube.com/watch?v={item['id']}",
                    title=sn.get("title", ""),
                    channel=sn.get("channelTitle"),
                    description=sn.get("description"),
                    duration_seconds=parse_duration(item.get("contentDetails", {}).get("duration")),
                    published_at=datetime.fromisoformat(published.replace("Z", "+00:00"))
                    if published
                    else None,
                    language=sn.get("defaultAudioLanguage") or sn.get("defaultLanguage"),
                    view_count=int(item.get("statistics", {}).get("viewCount", 0) or 0),
                    live=sn.get("liveBroadcastContent", "none") != "none",
                    provenance=Provenance.EXTERNAL,
                )
            )
        return VideoSearchResult(
            provider=self.name, provenance=Provenance.EXTERNAL, candidates=candidates
        )
