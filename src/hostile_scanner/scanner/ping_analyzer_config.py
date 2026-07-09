"""Ping-analyzer rules configuration.

Ships with a baked-in default so the app works fully offline. If a downloaded (or
user-supplied) rules file exists on disk, the higher-versioned of the two is used
— so a newer app's baked defaults supersede an old download, and a newer/custom
downloaded file supersedes the baked defaults.

The on-disk file format (also the manifest-linked download) is YAML:

    ping_analyzer:
      version: "1.0.0"
      max_cluster_size: 40
      resources:
        - {rs_value: 4300, label: "Ice", classification: "Commodity", location_group: "other"}
        ...
"""

from __future__ import annotations

from dataclasses import dataclass

from hostile_scanner.config import OmegaConfig, load_config
from hostile_scanner.scanner.resources import (
    ResourceManager,
    resource_manager,
    version_ge,
    version_tuple,
)

# Bump when the baked defaults below change.
_BAKED_VERSION = "1.0.0"


@dataclass(frozen=True)
class PingResource:
    rs_value: int
    label: str
    classification: str
    location_group: str


@dataclass(frozen=True)
class PingAnalyzerConfig:
    version: str
    max_cluster_size: int
    resources: list[PingResource]

    @classmethod
    def baked_default(cls) -> "PingAnalyzerConfig":
        commodities = [
            (3170, "Quantainium"),
            (3185, "Stileron"),
            (3200, "Savrillium"),
            (3370, "Ouratite"),
            (3385, "Riccite"),
            (3400, "Lindinium"),
            (3540, "Beryl"),
            (3555, "Taranite"),
            (3570, "Borase"),
            (3585, "Gold"),
            (3600, "Bexalite"),
            (3825, "Laranite"),
            (3840, "Aslarite"),
            (3855, "Titanium"),
            (3870, "Tungsten"),
            (3885, "Agricium"),
            (3900, "Torite"),
            (4180, "Hephaestanite"),
            (4195, "Tin"),
            (4210, "Quartz"),
            (4225, "Corundum"),
            (4240, "Copper"),
            (4255, "Silicon"),
            (4270, "Iron"),
            (4285, "Aluminium"),
            (4300, "Ice"),
        ]
        resources = [
            PingResource(rs_value, label, "Commodity", "other")
            for rs_value, label in commodities
        ]
        resources += [
            PingResource(2000, "Salvage Panels", "Salvage", "space"),
            PingResource(3000, "FPS Mineable", "Mineral", "surface"),
            PingResource(4000, "Ground Mineable", "Mineral", "surface"),
            PingResource(500, "Harvestable", "Plant", "surface"),
        ]
        return cls(version=_BAKED_VERSION, max_cluster_size=40, resources=resources)

    @classmethod
    def from_config(cls, config: OmegaConfig) -> "PingAnalyzerConfig":
        resources = [
            PingResource(
                rs_value=int(item["rs_value"]),
                label=str(item["label"]),
                classification=str(item["classification"]),
                location_group=str(item["location_group"]),
            )
            for item in config.get("ping_analyzer.resources", [])
        ]
        return cls(
            version=str(config.get("ping_analyzer.version", "0")),
            max_cluster_size=int(config.get("ping_analyzer.max_cluster_size")),
            resources=resources,
        )

    @classmethod
    def load(cls, manager: ResourceManager | None = None) -> "PingAnalyzerConfig":
        """Load the effective config: baked default vs. on-disk file, higher version wins."""
        manager = manager or resource_manager
        default = cls.baked_default()
        path = manager.resolve_resource_path("ping_analyzer")
        if path is None:
            return default
        try:
            override = cls.from_config(load_config(path))
        except Exception:  # noqa: BLE001 - malformed file -> fall back to baked
            return default
        # Higher version wins; ties go to the on-disk override.
        if version_ge(version_tuple(override.version), version_tuple(default.version)):
            return override
        return default
