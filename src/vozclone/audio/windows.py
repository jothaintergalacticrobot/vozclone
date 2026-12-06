# SPDX-License-Identifier: GPL-3.0-only
"""Ventanas de transcripción cortadas en silencios."""

import numpy as np

WINDOW_SECONDS = 20
SEARCH_SECONDS = 3  # zona final de cada ventana donde se busca el silencio más claro


def windows(samples, rate: int) -> list[tuple[int, int]]:
    """Ventanas de unos 20 s cortadas en el punto más silencioso, para no partir palabras.

    Son deterministas para un mismo audio: la web reanuda por número de ventana.
    """
    frame, search, step = WINDOW_SECONDS * rate, SEARCH_SECONDS * rate, rate // 10
    bounds, start = [], 0
    while start < len(samples):
        end = start + frame
        if end >= len(samples):
            bounds.append((start, len(samples)))
            break
        lo = end - search
        energy = [float(np.mean(np.square(samples[i:i + step]))) for i in range(lo, end - step, step)]
        end = lo + (int(np.argmin(energy)) * step + step // 2)
        bounds.append((start, end))
        start = end
    return bounds
