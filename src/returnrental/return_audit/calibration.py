import math
import numpy as np
from .contracts import return_Calibration


def return_stable_probability(logits):
    return np.exp(-np.logaddexp(0.0, -np.asarray(logits, dtype=float)))


def return_observed_pairs(pairs):
    return [(forecast, row.target) for forecast, row in pairs if row.target is not None and not row.censored]


def return_residual_radius(residuals):
    residuals = sorted(float(abs(return_error)) for return_error in residuals)
    if not residuals:
        return 0.0
    return_rank = min(len(residuals), math.ceil((len(residuals) + 1) * .80))
    return residuals[return_rank - 1]


def return_calibrate(pairs, classification):
    return_known = return_observed_pairs(pairs)
    if not return_known:
        return return_Calibration(0., 1., 1. if classification else 0., 0, 'NO_LABELS', classification)
    return_estimated, return_measured = np.asarray(return_known, dtype=float).T
    if classification and len(set(return_measured)) < 2:
        return return_Calibration(0., 1., return_residual_radius(return_estimated-return_measured), len(return_known), 'SINGLE_CLASS', classification)
    if len(return_known) < 8:
        return return_Calibration(0., 1., return_residual_radius(return_estimated-return_measured), len(return_known), 'LOW_SUPPORT', classification)
    if classification:
        return_limited = np.clip(return_estimated, 1e-6, 1.-1e-6)
        logits = np.log(return_limited / (1-return_limited))
        return_alternatives = []
        for return_temp in (.70, .85, 1., 1.15, 1.4, 1.8):
            return_probabilities = return_stable_probability(logits / return_temp)
            return_alternatives.append((float(np.mean((return_probabilities-return_measured)**2)), abs(return_temp-1.), return_temp))
        return_temperature = min(return_alternatives)[2]
        return_shaped = return_stable_probability(logits / return_temperature)
        return_spread = float(np.var(return_shaped))
        return_slope = float(np.clip(np.mean((return_shaped-return_shaped.mean()) * (return_measured-return_measured.mean())) / (return_spread+.022), .50, 1.35))
        return_bias = float((return_measured.mean() - return_slope * return_shaped.mean())*.65)
        # Keep the exported calibrator affine in raw probability and compare on the calibrator window.
        return_candidate = np.clip(return_bias+return_slope*return_estimated, 0., 1.)
        if np.mean((return_candidate-return_measured)**2) >= np.mean((return_estimated-return_measured)**2):
            return_bias, return_slope, return_candidate = 0., 1., return_estimated
        return return_Calibration(return_bias, return_slope, return_residual_radius(return_candidate-return_measured), len(return_known), 'AFFINE_VALIDATED', True)
    return_bias = float(np.median(return_measured-return_estimated))
    return return_Calibration(return_bias, 1., return_residual_radius(return_measured-return_estimated-return_bias), len(return_known), 'RESIDUAL_VALIDATED', False)
