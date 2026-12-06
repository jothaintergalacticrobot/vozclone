# SPDX-License-Identifier: GPL-3.0-only
"""Audio en memoria: lo que devuelven los motores y recibe la exportación."""

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class AudioBuffer:
    # Mono, coma flotante, escala nominal [-1, 1].
    samples: np.ndarray
    sample_rate: int

    def __post_init__(self) -> None:
        if self.sample_rate <= 0:
            raise ValueError("La frecuencia de muestreo debe ser positiva")
        if self.samples.ndim != 1 or self.samples.size == 0:
            raise ValueError("Se espera audio mono y no vacío")
        if not np.issubdtype(self.samples.dtype, np.floating):
            raise ValueError("Se esperan muestras en coma flotante")
        if not np.isfinite(self.samples).all():
            raise ValueError("El audio contiene NaN o infinitos")

    @property
    def duration(self) -> float:
        return self.samples.size / self.sample_rate
