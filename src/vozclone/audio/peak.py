# SPDX-License-Identifier: GPL-3.0-only
"""Bounded-memory oversampled peak measurement, including inter-sample peaks."""

import numpy as np
import soxr


def true_peak(samples: np.ndarray, sample_rate: int) -> float:
    peak = float(np.max(np.abs(samples)))
    block, context, factor = 32_768, 256, 4
    for start in range(0, samples.size, block):
        end = min(samples.size, start + block)
        left, right = max(0, start - context), min(samples.size, end + context)
        oversampled = soxr.resample(samples[left:right], sample_rate, sample_rate * factor, quality="VHQ")
        central = oversampled[(start - left) * factor:(end - left) * factor]
        peak = max(peak, float(np.max(np.abs(central))))
    return peak
