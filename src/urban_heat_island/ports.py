"""Portas de ferramentas e de leitura de raster (C8, ADR-003, ADR-008)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Literal, Protocol

import numpy as np

from urban_heat_island.redaction import SensitiveUrl

VectorLayerName = Literal["land_use", "building"]


class ToolPort(Protocol):
    """Chamada de ferramenta externa (STAC). Falhas viram `ToolError`."""

    def call(
        self, server: str, tool: str, arguments: Mapping[str, object]
    ) -> Mapping[str, Any]: ...


class RasterReaderPort(Protocol):
    """Leitura de pixels e de texto de ativos autenticados. Falhas viram `ToolError`."""

    def read_window(
        self,
        asset_href: SensitiveUrl,
        window: Mapping[str, int | float],
        bands: Sequence[int],
    ) -> np.ndarray: ...

    def fetch_text(self, asset_href: SensitiveUrl) -> str: ...


@dataclass(frozen=True)
class FeatureBatch:
    """Resposta de uma parte: feicoes GeoJSON em WGS84 e se a fonte recusou por limite (BR6.2)."""

    features: tuple[Mapping[str, Any], ...] = ()
    limit_exceeded: bool = False


class VectorSourcePort(Protocol):
    """Fonte de dados vetoriais do OpenStreetMap (BR6.1). Falhas viram `ToolError`.

    `data_origin` e `real` ou `synthetic` (BR6.9). `limit_exceeded=True` so quando a fonte recusou
    a parte por excesso de feicoes; nenhuma outra resposta e interpretada como limite.
    """

    data_origin: str
    source_name: str
    reference: str
    source_notes: tuple[str, ...]

    def fetch(
        self, bbox: tuple[float, float, float, float], layer: VectorLayerName, max_features: int
    ) -> FeatureBatch: ...
