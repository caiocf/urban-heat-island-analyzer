"""Leitura e validacao do MTL em JSON do Landsat (BR3.12). Valor interno de U1."""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from typing import Any

from urban_heat_island.constants import MTL_REQUIRED_FIELDS
from urban_heat_island.errors import PipelineStageError


@dataclass(frozen=True)
class CalibrationCoefficients:
    radiance_mult_b10: float
    radiance_add_b10: float
    k1_constant_b10: float
    k2_constant_b10: float
    reflectance_mult_b4: float
    reflectance_add_b4: float
    reflectance_mult_b5: float
    reflectance_add_b5: float
    sun_elevation_deg: float

    def as_details(self) -> dict[str, str]:
        return {name: repr(value) for name, value in self.__dict__.items()}


def _find_field(node: Any, name: str) -> Any:
    if isinstance(node, dict):
        if name in node:
            return node[name]
        for child in node.values():
            found = _find_field(child, name)
            if found is not None:
                return found
    return None


def parse_mtl(text: str, *, stage: str = "lst") -> CalibrationCoefficients:
    """Valida os nove campos numericos e finitos. Campo ausente ou invalido: data_unavailable."""
    try:
        document = json.loads(text)
    except ValueError:
        raise PipelineStageError(
            stage,
            "source_unavailable",
            "o MTL baixado nao e um JSON valido",
            remediation="Confirme que o token do .env permite baixar ativos do LandsatLook.",
        ) from None
    root = document.get("LANDSAT_METADATA_FILE") if isinstance(document, dict) else None
    if not isinstance(root, dict):
        raise PipelineStageError(stage, "data_unavailable", "MTL sem a secao LANDSAT_METADATA_FILE")
    values: dict[str, float] = {}
    for name in MTL_REQUIRED_FIELDS:
        raw = _find_field(root, name)
        try:
            number = float(raw)  # type: ignore[arg-type]
        except (TypeError, ValueError):
            raise PipelineStageError(
                stage, "data_unavailable", f"MTL: campo {name} ausente ou nao numerico"
            ) from None
        if not math.isfinite(number):
            raise PipelineStageError(stage, "data_unavailable", f"MTL: campo {name} nao e finito")
        values[name] = number
    if not (values["K1_CONSTANT_BAND_10"] > 0 and values["K2_CONSTANT_BAND_10"] > 0):
        raise PipelineStageError(
            stage, "data_unavailable", "MTL: K1 e K2 da banda 10 devem ser maiores que 0"
        )
    if not (0 < values["SUN_ELEVATION"] <= 90):
        raise PipelineStageError(
            stage, "data_unavailable", "MTL: SUN_ELEVATION deve ser maior que 0 e ate 90"
        )
    return CalibrationCoefficients(
        radiance_mult_b10=values["RADIANCE_MULT_BAND_10"],
        radiance_add_b10=values["RADIANCE_ADD_BAND_10"],
        k1_constant_b10=values["K1_CONSTANT_BAND_10"],
        k2_constant_b10=values["K2_CONSTANT_BAND_10"],
        reflectance_mult_b4=values["REFLECTANCE_MULT_BAND_4"],
        reflectance_add_b4=values["REFLECTANCE_ADD_BAND_4"],
        reflectance_mult_b5=values["REFLECTANCE_MULT_BAND_5"],
        reflectance_add_b5=values["REFLECTANCE_ADD_BAND_5"],
        sun_elevation_deg=values["SUN_ELEVATION"],
    )
