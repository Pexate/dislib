"""Reconcile artist metadata collected from MusicBrainz, Discogs, and Last.fm."""

from __future__ import annotations

import argparse
import difflib
import json
import re
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any


FUZZY_THRESHOLD = 0.92
SOURCE_NAMES = ("lastfm", "discogs", "musicbrainz")


def _normalized(value: str) -> str:
    value = unicodedata.normalize("NFKD", value.casefold())
    value = "".join(char for char in value if not unicodedata.combining(char))
    return " ".join(re.findall(r"[a-z0-9]+", value))


def _similarity(left: str, right: str) -> float:
    normalized_left, normalized_right = _normalized(left), _normalized(right)
    if not normalized_left or not normalized_right:
        return float(normalized_left == normalized_right and bool(normalized_left))
    return difflib.SequenceMatcher(None, normalized_left, normalized_right).ratio()


def _label(value: str) -> str:
    words = []
    for word in value.strip().split():
        letters = [char for char in word if char.isalpha()]
        if letters and all(char.isupper() for char in letters) and len(letters) > 2:
            word = word.lower()
        words.append(word[:1].upper() + word[1:])
    return " ".join(words)


def _fuzzy_groups(values: list[str]) -> list[list[str]]:
    unique = list(dict.fromkeys(value.strip() for value in values if value.strip()))
    parents = list(range(len(unique)))

    def find(index: int) -> int:
        while parents[index] != index:
            parents[index] = parents[parents[index]]
            index = parents[index]
        return index

    for left in range(len(unique)):
        for right in range(left + 1, len(unique)):
            if _similarity(unique[left], unique[right]) >= FUZZY_THRESHOLD:
                left_root, right_root = find(left), find(right)
                if left_root != right_root:
                    parents[right_root] = left_root

    groups: dict[int, list[str]] = defaultdict(list)
    for index, value in enumerate(unique):
        groups[find(index)].append(value)
    return list(groups.values())


def _as_tags(raw_tags: Any) -> list[dict[str, Any]]:
    tags = []
    if not isinstance(raw_tags, list):
        return tags
    for raw in raw_tags:
        if isinstance(raw, str):
            name, weight = raw.strip(), 50
        elif isinstance(raw, dict):
            name = str(raw.get("name") or "").strip()
            try:
                weight = int(raw.get("weight", 50))
            except (TypeError, ValueError):
                weight = 50
        else:
            continue
        if name:
            tags.append({"name": name, "weight": max(0, min(weight, 100))})
    return tags


def _tag_aliases(tags: list[dict[str, Any]]) -> tuple[dict[str, str], dict[str, str]]:
    occurrences: Counter[str] = Counter()
    total_weight: Counter[str] = Counter()
    names = []
    for tag in tags:
        name = tag["name"]
        names.append(name)
        occurrences[name] += 1
        total_weight[name] += tag["weight"]

    canonical_by_name: dict[str, str] = {}
    aliases: dict[str, str] = {}
    for group in _fuzzy_groups(names):
        preferred = max(
            group,
            key=lambda name: (
                sum(char.isupper() for char in name),
                occurrences[name],
                total_weight[name],
                -group.index(name),
            ),
        )
        canonical = _label(preferred)
        for name in group:
            canonical_by_name[name] = canonical
            normalized = _normalized(name)
            aliases[name] = canonical
            aliases[name.casefold()] = canonical
            aliases[normalized] = canonical
            aliases[normalized.replace(" ", "-")] = canonical
            aliases[normalized.replace(" ", "_")] = canonical
        aliases[canonical] = canonical
    return canonical_by_name, aliases


def _merge_tags(raw_tags: list[dict[str, Any]], canonical_by_name: dict[str, str]) -> list[dict[str, Any]]:
    weights: dict[str, int] = {}
    for tag in raw_tags:
        name = canonical_by_name[tag["name"]]
        weights[name] = max(weights.get(name, 0), tag["weight"])
    return [
        {"name": name, "id": None, "weight": weight}
        for name, weight in sorted(weights.items(), key=lambda item: (-item[1], item[0].casefold()))
    ]


def _empty_artist(name: str) -> dict[str, Any]:
    return {
        "name": name,
        "id": None,
        "sources": {"lastfm": None, "discogs": None, "musicbrainz": None},
    }


def _release_matches(releases: list[dict[str, Any]], title: str) -> dict[str, Any] | None:
    best = None
    best_score = 0.0
    for release in releases:
        score = _similarity(release["title"], title)
        if score >= FUZZY_THRESHOLD and score > best_score:
            best, best_score = release, score
    return best


def _release(releases: list[dict[str, Any]], title: Any, primary_name: str) -> dict[str, Any] | None:
    if not isinstance(title, str) or not title.strip():
        return None
    existing = _release_matches(releases, title.strip())
    if existing is not None:
        return existing
    result = {
        "title": title.strip(),
        "other_artists": [],
        "_primary_name": primary_name,
        "_tags": [],
    }
    releases.append(result)
    return result


def _add_other_artist(release: dict[str, Any], name: Any) -> None:
    if not isinstance(name, str) or not name.strip():
        return
    name = name.strip()
    if _similarity(name, release["_primary_name"]) < FUZZY_THRESHOLD:
        if not any(_similarity(item["name"], name) >= FUZZY_THRESHOLD for item in release["other_artists"]):
            release["other_artists"].append(_empty_artist(name))


def _split_collaborators(title: str, primary_name: str) -> list[str]:
    if not re.search(r"\bsplit\b", title, flags=re.IGNORECASE):
        return []
    body = re.split(r"\bsplit\b", title, maxsplit=1, flags=re.IGNORECASE)[0]
    names = re.split(r"\s*(?:/|&|\bwith\b|\bvs\.?\b|\+)\s*", body, flags=re.IGNORECASE)
    return [name.strip(" -:") for name in names if name.strip(" -:") and _similarity(name.strip(" -:"), primary_name) < FUZZY_THRESHOLD]


def _canonical_artist_name(group: list[str]) -> str:
    preferred = max(
        group,
        key=lambda name: (sum(char.isupper() for char in name), -group.index(name)),
    )
    return _label(preferred)


def reconcile(record: dict[str, Any]) -> tuple[dict[str, Any], dict[str, str]]:
    sources = record.get("sources") or {}
    if not isinstance(sources, dict):
        sources = {}
    musicbrainz = sources.get("musicbrainz") if isinstance(sources.get("musicbrainz"), dict) else {}
    discogs = sources.get("discogs") if isinstance(sources.get("discogs"), dict) else {}
    lastfm = sources.get("lastfm") if isinstance(sources.get("lastfm"), dict) else {}

    primary_name = next(
        (source.get("name") for source in (discogs, musicbrainz, lastfm) if source.get("name")),
        record.get("artist_query") or "Unknown Artist",
    )
    primary_name = str(primary_name)

    raw_artist_tags: list[dict[str, Any]] = []
    raw_artist_tags.extend(_as_tags(musicbrainz.get("artist_tags")))
    raw_artist_tags.extend(_as_tags(discogs.get("genres")))
    raw_artist_tags.extend(_as_tags(discogs.get("styles")))
    raw_artist_tags.extend(_as_tags(lastfm.get("tags")))

    releases: list[dict[str, Any]] = []
    for source_release in discogs.get("releases", []) if isinstance(discogs.get("releases"), list) else []:
        if not isinstance(source_release, dict):
            continue
        title = source_release.get("title")
        target = _release(releases, title, primary_name)
        if target is None:
            continue
        target["_tags"].extend(_as_tags(source_release.get("genres")))
        target["_tags"].extend(_as_tags(source_release.get("styles")))
        artists = source_release.get("artists", [])
        if isinstance(artists, list):
            for artist in artists:
                if isinstance(artist, dict) and artist.get("name"):
                    artist_name = str(artist["name"])
                    _add_other_artist(target, artist_name)

    for source_release in musicbrainz.get("release_groups", []) if isinstance(musicbrainz.get("release_groups"), list) else []:
        if not isinstance(source_release, dict):
            continue
        target = _release(releases, source_release.get("title"), primary_name)
        if target is not None:
            target["_tags"].extend(_as_tags(source_release.get("tags")))

    related_candidates: list[dict[str, Any]] = []
    lastfm_releases = lastfm.get("releases", [])
    if isinstance(lastfm_releases, list):
        for source_release in lastfm_releases:
            if not isinstance(source_release, dict):
                continue
            target = _release(releases, source_release.get("title"), primary_name)
            if target is None:
                continue
            target["_tags"].extend(_as_tags(source_release.get("tags")))
            for artist_name in _split_collaborators(target["title"], primary_name):
                _add_other_artist(target, artist_name)

    for release in releases:
        for artist in release["other_artists"]:
            discogs_source_id = next(
                (
                    source_artist.get("id")
                    for source_release in (discogs.get("releases", []) or [])
                    if isinstance(source_release, dict)
                    and _similarity(source_release.get("title", ""), release["title"]) >= FUZZY_THRESHOLD
                    for source_artist in source_release.get("artists", [])
                    if isinstance(source_artist, dict)
                    and _similarity(str(source_artist.get("name", "")), artist["name"]) >= FUZZY_THRESHOLD
                ),
                None,
            )
            artist["sources"]["discogs"] = discogs_source_id
            related_candidates.append(artist)

    similar_artists = lastfm.get("similar_artists", [])
    if isinstance(similar_artists, list):
        for similar in similar_artists:
            if isinstance(similar, dict) and similar.get("name"):
                artist = _empty_artist(str(similar["name"]))
                matching_related = next(
                    (
                        existing
                        for existing in related_candidates
                        if _similarity(existing["name"], artist["name"]) >= FUZZY_THRESHOLD
                    ),
                    None,
                )
                if matching_related:
                    matching_related["sources"]["lastfm"] = None
                else:
                    related_candidates.append(artist)

    # Coalesce duplicates while preserving first-seen order and source identifiers.
    related_groups: list[list[dict[str, Any]]] = []
    for candidate in related_candidates:
        group = next(
            (
                group
                for group in related_groups
                if _similarity(group[0]["name"], candidate["name"]) >= FUZZY_THRESHOLD
            ),
            None,
        )
        if group is None:
            related_groups.append([candidate])
        else:
            group.append(candidate)

    related_artists = []
    for group in related_groups:
        artist = _empty_artist(_canonical_artist_name([item["name"] for item in group]))
        for candidate in group:
            for source_name in SOURCE_NAMES:
                if candidate["sources"].get(source_name) is not None:
                    artist["sources"][source_name] = candidate["sources"][source_name]
        related_artists.append(artist)

    all_tag_candidates = list(raw_artist_tags)
    for release in releases:
        all_tag_candidates.extend(release["_tags"])
    canonical_by_name, tag_aliases = _tag_aliases(all_tag_candidates)

    result = {
        "name": primary_name,
        "alternate_names": [],
        "tags": _merge_tags(raw_artist_tags, canonical_by_name),
        "description": "",
        "id": None,
        "sources": {
            "lastfm": lastfm.get("mbid") or lastfm.get("id"),
            "discogs": discogs.get("id"),
            "musicbrainz": musicbrainz.get("mbid") or musicbrainz.get("id"),
        },
        "related_artists": related_artists,
        "releases": [
            {
                "title": release["title"],
                "other_artists": [
                    {"name": artist["name"], "id": None}
                    for artist in release["other_artists"]
                ],
                "id": None,
                "tags": _merge_tags(release["_tags"], canonical_by_name),
            }
            for release in releases
        ],
    }

    source_names = [
        str(source["name"])
        for source in (musicbrainz, discogs, lastfm)
        if source.get("name") and _similarity(str(source["name"]), primary_name) < FUZZY_THRESHOLD
    ]
    result["alternate_names"] = list(dict.fromkeys(source_names))

    artist_aliases: dict[str, str] = {}
    artist_alias_names = [
        primary_name,
        *source_names,
        *(candidate["name"] for candidate in related_candidates),
    ]
    for group in _fuzzy_groups(artist_alias_names):
        canonical = _canonical_artist_name(group)
        for name in group:
            artist_aliases[name] = canonical
            artist_aliases[name.casefold()] = canonical
    aliases = {**tag_aliases, **artist_aliases}
    return result, dict(sorted(aliases.items(), key=lambda item: item[0].casefold()))


def main() -> None:
    root = Path(__file__).resolve().parents[4]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", nargs="?", type=Path, default=root / "raw_metadata/dropdead.json")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--aliases", type=Path)
    args = parser.parse_args()

    record = json.loads(args.input.read_text(encoding="utf-8"))
    if not isinstance(record, dict):
        parser.error("input must contain a JSON object")
    reconciled, aliases = reconcile(record)
    output_path = args.output or args.input.with_name(f"{args.input.stem}_reconciled.json")
    aliases_path = args.aliases or args.input.with_name(f"{args.input.stem}_tag_aliases.json")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    aliases_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(reconciled, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    aliases_path.write_text(json.dumps(aliases, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
