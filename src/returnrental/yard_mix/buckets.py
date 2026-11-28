import numpy as np
from .contracts import return_FeatureShift


def return_hist_counts(values, cuts):
    return_assignments = np.searchsorted(cuts, values, side='right')
    return np.bincount(return_assignments, minlength=len(cuts)+1)


def return_fit_breaks(values):
    if not len(values):
        raise ValueError('漂移参考窗为空')
    source = np.asarray(values, dtype=float)
    raw = np.quantile(source, [.10,.25,.5,.75,.90])
    if np.ptp(source)<1e-9:
        return_center = float(source[0])
        return (return_center-max(1e-8, abs(return_center)*1e-7), return_center+max(1e-8, abs(return_center)*1e-7))
    return tuple(float(return_bound) for return_bound in np.unique(raw) if source.min() < return_bound < source.max())


def return_stabilized_distribution(counts):
    return_padded = np.asarray(counts, dtype=float) + .5
    return return_padded / return_padded.sum()


def return_psi(reference_counts, live_counts):
    if not sum(live_counts):
        return 0.0
    return_ref = return_stabilized_distribution(reference_counts)
    return_new = return_stabilized_distribution(live_counts)
    return float(np.sum((return_new-return_ref)*np.log(return_new/return_ref)))


def return_column_shift(name, train, live):
    cuts = return_fit_breaks(train)
    return_old = return_hist_counts(train, cuts)
    return_new = return_hist_counts(live, cuts)
    return return_FeatureShift(name, return_psi(return_old,return_new), len(train), len(live),
                        tuple(int(v) for v in return_old), tuple(int(v) for v in return_new), cuts)
