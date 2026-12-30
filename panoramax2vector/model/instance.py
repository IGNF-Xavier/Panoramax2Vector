#! python3  # noqa: E265

"""A Panoramax instance, as advertised by the federation."""

from __future__ import annotations

from dataclasses import dataclass, field


def _localized(block: dict, locale: str) -> str:
    """Pick the best available translation out of a Panoramax label block.

    Instances publish their name, description and coverage as
    ``{"label": ..., "langs": {"en": ..., "fr": ...}}``.

    :param block: label block, may be empty or malformed
    :param locale: two letter language code
    :return: the most relevant string, possibly empty
    """
    if not isinstance(block, dict):
        return str(block or "")
    langs = block.get("langs") or {}
    if isinstance(langs, dict):
        for candidate in (locale, "en", "fr"):
            value = langs.get(candidate)
            if value:
                return str(value)
    return str(block.get("label") or "")


@dataclass
class Instance:
    """A Panoramax server the plugin can talk to."""

    url: str
    identifier: str = ""
    label: str = ""
    description: str = ""
    geo_coverage: str = ""
    license_id: str = ""
    version: str = ""
    temporal_start: str = ""
    temporal_end: str = ""
    is_custom: bool = False
    warnings: list[str] = field(default_factory=list)

    @property
    def display_name(self) -> str:
        """Human readable name, falling back to the host name."""
        if self.label:
            return self.label
        if self.identifier:
            return self.identifier
        return self.url.replace("https://", "").replace("http://", "").rstrip("/")

    @property
    def summary(self) -> str:
        """One line description used in tooltips and lists."""
        parts = [part for part in (self.geo_coverage, self.license_id) if part]
        return " - ".join(parts)

    @classmethod
    def from_federation(cls, payload: dict, locale: str = "en") -> "Instance":
        """Build an instance from an entry of ``/api/instances``.

        :param payload: one element of the ``instances`` array
        :param locale: two letter language code used to pick translations
        """
        configuration = payload.get("configuration") or {}
        license_block = configuration.get("license") or {}
        extent = (payload.get("extent") or {}).get("temporal") or {}
        interval = extent.get("interval") or [[None, None]]
        first_interval = interval[0] if interval else [None, None]

        # coverage descriptions may contain a bit of HTML and line breaks
        coverage = _localized(configuration.get("geo_coverage") or {}, locale)
        coverage = coverage.replace("<b>", "").replace("</b>", "")
        coverage = " ".join(coverage.split())

        return cls(
            url=str(payload.get("url") or "").rstrip("/"),
            identifier=str(payload.get("name") or ""),
            label=_localized(configuration.get("name") or {}, locale)
            or str(payload.get("name") or ""),
            description=" ".join(
                _localized(configuration.get("description") or {}, locale).split()
            ),
            geo_coverage=coverage,
            license_id=str(license_block.get("id") or "").strip("[]"),
            version=str(configuration.get("version") or ""),
            temporal_start=str((first_interval or [None])[0] or "")[:10],
            temporal_end=str((first_interval or [None, None])[-1] or "")[:10],
        )

    def as_dict(self) -> dict:
        """Serialise the instance, for the on-disk cache."""
        return {
            "url": self.url,
            "identifier": self.identifier,
            "label": self.label,
            "description": self.description,
            "geo_coverage": self.geo_coverage,
            "license_id": self.license_id,
            "version": self.version,
            "temporal_start": self.temporal_start,
            "temporal_end": self.temporal_end,
            "is_custom": self.is_custom,
        }

    @classmethod
    def from_dict(cls, payload: dict) -> "Instance":
        """Rebuild an instance from the on-disk cache."""
        return cls(
            url=str(payload.get("url") or "").rstrip("/"),
            identifier=str(payload.get("identifier") or ""),
            label=str(payload.get("label") or ""),
            description=str(payload.get("description") or ""),
            geo_coverage=str(payload.get("geo_coverage") or ""),
            license_id=str(payload.get("license_id") or ""),
            version=str(payload.get("version") or ""),
            temporal_start=str(payload.get("temporal_start") or ""),
            temporal_end=str(payload.get("temporal_end") or ""),
            is_custom=bool(payload.get("is_custom")),
        )
