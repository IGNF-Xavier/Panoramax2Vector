#! python3  # noqa: E265

"""Discovery of the Panoramax instances the plugin can connect to.

Instances are not hard coded: the federation publishes the up to date list at
``https://api.panoramax.xyz/api/instances``. That list is fetched on demand,
cached on disk so QGIS starts fast and keeps working offline, and completed by
whatever custom instance the user registered by hand.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

from qgis.core import Qgis, QgsApplication, QgsSettings
from qgis.PyQt.QtCore import QLocale

from panoramax2vector.__about__ import __title__
from panoramax2vector.model.instance import Instance
from panoramax2vector.service.api_client import ApiClient
from panoramax2vector.toolbelt import PlgLogger

#: Federation entry point listing every public instance.
FEDERATION_URL = "https://api.panoramax.xyz"

#: Meta catalogue: a single entry point searching across every instance.
METACATALOG_URL = "https://explore.panoramax.fr"

#: How long the on-disk cache is considered fresh, in seconds (7 days).
CACHE_TTL_SECONDS = 7 * 24 * 3600

#: Bundled snapshot, used the very first time and when the network is down.
FALLBACK_PATH = Path(__file__).parent.parent / "resources" / "instances.json"


class InstanceRegistry:
    """Lists, caches and validates the reachable Panoramax instances."""

    def __init__(self) -> None:
        self.log = PlgLogger().log
        self._instances: list[Instance] | None = None

    # ------------------------------------------------------------------
    # Paths and locale
    # ------------------------------------------------------------------

    @staticmethod
    def cache_path() -> Path:
        """Where the downloaded list is cached, inside the QGIS profile."""
        root = Path(QgsApplication.qgisSettingsDirPath()) / "panoramax2vector"
        root.mkdir(parents=True, exist_ok=True)
        return root / "instances_cache.json"

    @staticmethod
    def locale() -> str:
        """Two letter language code of the QGIS interface."""
        return QgsSettings().value("locale/userLocale", QLocale().name())[0:2]

    # ------------------------------------------------------------------
    # Built-in entries
    # ------------------------------------------------------------------

    def metacatalog(self) -> Instance:
        """The federated entry point, searching across every instance."""
        return Instance(
            url=METACATALOG_URL,
            identifier="metacatalog",
            label="Méta-catalogue Panoramax",
            description=(
                "Point d'entrée fédéré : recherche dans les photos de toutes "
                "les instances publiques."
            ),
            geo_coverage="Monde entier",
        )

    # ------------------------------------------------------------------
    # Custom instances
    # ------------------------------------------------------------------

    @staticmethod
    def custom_instances() -> list[Instance]:
        """Instances registered by hand by the user."""
        settings = QgsSettings()
        settings.beginGroup(__title__)
        raw = settings.value("custom_instances", "[]")
        settings.endGroup()
        try:
            payload = json.loads(raw) if isinstance(raw, str) else (raw or [])
        except (TypeError, ValueError):
            payload = []
        instances = []
        for item in payload:
            instance = Instance.from_dict(item)
            instance.is_custom = True
            instances.append(instance)
        return instances

    def add_custom_instance(self, instance: Instance) -> None:
        """Persist a hand-registered instance."""
        instance.is_custom = True
        existing = [
            item for item in self.custom_instances() if item.url != instance.url
        ]
        existing.append(instance)
        self._save_custom(existing)

    def remove_custom_instance(self, url: str) -> None:
        """Forget a hand-registered instance."""
        self._save_custom(
            [item for item in self.custom_instances() if item.url != url]
        )

    def _save_custom(self, instances: list[Instance]) -> None:
        settings = QgsSettings()
        settings.beginGroup(__title__)
        settings.setValue(
            "custom_instances", json.dumps([item.as_dict() for item in instances])
        )
        settings.endGroup()
        self._instances = None

    # ------------------------------------------------------------------
    # Listing
    # ------------------------------------------------------------------

    def instances(
        self, force_refresh: bool = False, allow_download: bool = True
    ) -> list[Instance]:
        """Every instance the user can pick from.

        The meta catalogue comes first, then the federated instances sorted by
        name, then the custom ones.

        :param force_refresh: ignore the cache and query the federation
        :param allow_download: when ``False``, never hit the network; used at
            QGIS startup so the toolbar never blocks on a slow connection
        """
        if self._instances is not None and not force_refresh:
            return self._instances

        federated = self._load(
            force_refresh=force_refresh, allow_download=allow_download
        )
        federated.sort(key=lambda item: item.display_name.lower())

        known = {self.metacatalog().url}
        result = [self.metacatalog()]
        for instance in federated:
            if instance.url and instance.url not in known:
                known.add(instance.url)
                result.append(instance)
        for instance in self.custom_instances():
            if instance.url and instance.url not in known:
                known.add(instance.url)
                result.append(instance)

        self._instances = result
        return result

    def _load(
        self, force_refresh: bool = False, allow_download: bool = True
    ) -> list[Instance]:
        """Federated instances, from the network, the cache or the snapshot."""
        cache = self.cache_path()
        if not force_refresh and cache.is_file():
            age = time.time() - cache.stat().st_mtime
            if age < CACHE_TTL_SECONDS:
                cached = self._read_file(cache)
                if cached:
                    return cached

        if not allow_download:
            return self._read_file(cache) or self._read_file(FALLBACK_PATH)

        downloaded = self.download()
        if downloaded:
            self._write_cache(downloaded)
            return downloaded

        # network unavailable: stale cache is still much better than nothing
        cached = self._read_file(cache)
        if cached:
            self.log(
                message="Panoramax: using the cached instance list.",
                log_level=Qgis.MessageLevel.Info,
            )
            return cached
        return self._read_file(FALLBACK_PATH)

    def download(self) -> list[Instance]:
        """Query the federation for the current list of instances."""
        try:
            payload = ApiClient(FEDERATION_URL).get("api/instances")
        except Exception as error:  # noqa: BLE001 - offline is a normal case
            self.log(
                message=f"Panoramax: could not reach the federation ({error})",
                log_level=Qgis.MessageLevel.Warning,
            )
            return []

        locale = self.locale()
        instances = []
        for item in payload.get("instances") or []:
            try:
                instance = Instance.from_federation(item, locale)
            except Exception:  # noqa: BLE001 - skip a malformed entry
                continue
            if instance.url:
                instances.append(instance)
        return instances

    def _read_file(self, path: Path) -> list[Instance]:
        """Read a list of instances from a JSON file."""
        if not path or not Path(path).is_file():
            return []
        try:
            payload = json.loads(Path(path).read_text(encoding="utf-8"))
        except (OSError, ValueError) as error:
            self.log(
                message=f"Panoramax: unreadable instance list {path} ({error})",
                log_level=Qgis.MessageLevel.Warning,
            )
            return []
        return [Instance.from_dict(item) for item in payload.get("instances") or []]

    def _write_cache(self, instances: list[Instance]) -> None:
        """Persist the downloaded list next to the QGIS settings."""
        try:
            self.cache_path().write_text(
                json.dumps(
                    {"instances": [item.as_dict() for item in instances]},
                    ensure_ascii=False,
                    indent=1,
                ),
                encoding="utf-8",
            )
        except OSError as error:
            self.log(
                message=f"Panoramax: could not cache the instance list ({error})",
                log_level=Qgis.MessageLevel.Warning,
            )

    # ------------------------------------------------------------------
    # Validation of a custom URL
    # ------------------------------------------------------------------

    def probe(self, url: str) -> Instance:
        """Check that a URL really serves a Panoramax API, and describe it.

        :param url: base URL of the instance, with or without a trailing slash
        :raise ValueError: when the URL does not answer as a Panoramax server
        :return: the instance, filled with whatever metadata was advertised
        """
        url = (url or "").strip().rstrip("/")
        if not url:
            raise ValueError("L'adresse de l'instance est vide.")
        if not url.startswith(("http://", "https://")):
            url = f"https://{url}"

        client = ApiClient(url)
        try:
            landing = client.get("api")
        except Exception as error:  # noqa: BLE001 - reported to the user
            raise ValueError(
                f"Aucune API Panoramax n'a répondu à cette adresse.\n{error}"
            ) from error

        if not isinstance(landing, dict) or "links" not in landing:
            raise ValueError(
                "L'adresse répond, mais ne ressemble pas à une API Panoramax "
                "(catalogue STAC attendu)."
            )

        instance = Instance(
            url=url,
            identifier=str(landing.get("id") or ""),
            label=str(landing.get("title") or "") or url,
            description=" ".join(str(landing.get("description") or "").split()),
            is_custom=True,
        )

        # the configuration endpoint is optional but carries the nice metadata
        try:
            configuration = client.get("api/configuration")
        except Exception:  # noqa: BLE001 - optional endpoint
            configuration = {}
        if isinstance(configuration, dict) and configuration:
            enriched = Instance.from_federation(
                {"url": url, "name": instance.identifier, "configuration": configuration},
                self.locale(),
            )
            instance.label = enriched.label or instance.label
            instance.description = enriched.description or instance.description
            instance.geo_coverage = enriched.geo_coverage
            instance.license_id = enriched.license_id
            instance.version = enriched.version
        return instance
