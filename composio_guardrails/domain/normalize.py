from __future__ import annotations

from .models import RawTool, Tool


def normalize(raw: RawTool) -> Tool:
    data = raw.data
    slug = str(data.get("slug", ""))
    toolkit_data = data.get("toolkit") or {}
    toolkit = str(toolkit_data.get("slug") or slug.split("_", 1)[0].lower())
    prefix = f"{toolkit.upper()}_"
    verb = slug[len(prefix) :] if slug.startswith(prefix) else slug
    description_parts = [
        data.get("description") or "",
        data.get("human_description") or "",
    ]

    return Tool(
        slug=slug,
        toolkit=toolkit,
        verb=verb,
        scopes=list(data.get("scopes") or []),
        hints=list(data.get("tags") or []),
        description="\n".join(part for part in description_parts if part),
        no_auth=bool(data.get("no_auth", False)),
    )


def normalize_many(raw_tools: list[RawTool]) -> list[Tool]:
    return [normalize(raw) for raw in raw_tools]
