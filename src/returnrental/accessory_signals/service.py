import numpy as np
from .contracts import return_Scaling, return_Support
from .derivations import return_FEATURE_NAMES, return_feature_facts, return_signal_row, return_scaled_inputs
from ..profile import return_AREA_NAMES


def return_as_matrix(rows):
    matrix = np.asarray([row.number for row in rows], dtype=np.float64)
    if matrix.ndim != 2 or matrix.shape[1] != len(return_FEATURE_NAMES):
        raise ValueError('需要非空且列宽一致的特征矩阵')
    if not np.isfinite(matrix).all():
        raise ValueError('报告含非有限特征')
    return matrix


def return_learn_geometry(rows):
    matrix = return_as_matrix(rows)
    return_center = np.median(matrix, axis=0)
    return_quantiles = np.quantile(matrix, [.15, .85], axis=0)
    return_width = return_quantiles[1] - return_quantiles[0]
    return_degenerate = return_width <= 1e-9
    return return_Scaling(tuple(return_center), tuple(np.where(return_degenerate, 1., return_width)),
                   tuple(name for name, return_closed in zip(return_FEATURE_NAMES, return_degenerate, strict=True) if return_closed), len(matrix))


def return_to_standard(matrix, geometry):
    return (np.asarray(matrix, dtype=np.float64) - geometry.centers) / geometry.scales


def return_support_check(row, geometry, seen_areas):
    return_standard = return_to_standard(row.number, geometry)
    return_raw_positions = return_scaled_inputs(row.source_values)
    return_reasons = []
    return_novel = [return_FEATURE_NAMES[i] for i, return_position in enumerate(return_raw_positions) if not -.18 <= return_position <= 1.18]
    if return_novel:
        return_reasons.append('OUTSIDE_READING_ENVELOPE')
    if row.area not in seen_areas:
        return_reasons.append('AREA_WITHOUT_HISTORY')
    return_columns = tuple(return_FEATURE_NAMES[i] for i in np.argsort(-np.abs(return_standard), kind='stable')[:3])
    return_distance = float(np.max(np.abs(return_standard)))
    if return_distance > 4.2:
        return_reasons.append('OUTSIDE_TRAINING_SUPPORT')
    return return_Support(return_distance, tuple(return_reasons), tuple(return_novel) or return_columns)


def return_per_area(rows):
    rows = tuple(rows)
    return {name: sum(row.area == name for row in rows) for name in return_AREA_NAMES}


def return_perturbation_paths(ticket, geometry):
    from dataclasses import replace
    from ..profile import return_FIELDS
    return_origin = return_signal_row(ticket)
    raw = return_origin.source_values
    return_positive = []
    return_negative = []
    for return_position, (field,return_label,return_lower,return_upper) in enumerate(return_FIELDS):
        return_span = float(return_upper)-float(return_lower)
        return_step = max(.01, return_span*.04)
        return_measure = raw[return_position]
        return_upper_perturbation = list(raw)
        return_lower_perturbation = list(raw)
        return_upper_perturbation[return_position] = return_measure + return_step
        return_lower_perturbation[return_position] = max(0.,return_measure-return_step)
        return_up = return_signal_row(replace(ticket,readings=tuple(return_upper_perturbation)))
        return_down = return_signal_row(replace(ticket,readings=tuple(return_lower_perturbation)))
        return_positive.append((field,return_label,return_measure,return_upper_perturbation[return_position],return_up))
        return_negative.append((field,return_label,return_measure,return_lower_perturbation[return_position],return_down))
    return_findings = []
    baseline = return_to_standard(return_origin.number,geometry)
    for return_up,return_down in zip(return_positive,return_negative,strict=True):
        return_high_delta = return_to_standard(return_up[-1].number,geometry)-baseline
        return_low_delta = return_to_standard(return_down[-1].number,geometry)-baseline
        return_fields = tuple(return_FEATURE_NAMES[return_slot] for return_slot,value in enumerate(return_high_delta) if abs(value)>1e-8)
        return_findings.append({'field':return_up[0],'label':return_up[1],'original':return_up[2],'low':return_down[3],'high':return_up[3],
                         'lower_input':return_down[-1].number,'upper_input':return_up[-1].number,'affected':return_fields,
                         'span_movement':float(np.linalg.norm(return_high_delta-return_low_delta))})
    return return_findings


def return_feature_quality(rows,geometry):
    samples = tuple(rows)
    matrix = return_to_standard(return_as_matrix(samples),geometry)
    return_violations = []
    for return_slot, name in enumerate(return_FEATURE_NAMES):
        return_column = matrix[:,return_slot]
        return_center = float(np.median(return_column))
        return_deviations = np.abs(return_column-return_center)
        return_violations.append({'feature':name,'max_robust_distance':float(np.max(return_deviations)),
                           'beyond_training_width':int(np.count_nonzero(return_deviations>1.)),
                           'same_center':int(np.count_nonzero(return_deviations<1e-6))})
    return return_violations
def return_summarize_feature_flags(rows, geometry, observed_areas):
    items = [return_support_check(row,geometry,observed_areas) for row in rows]
    return_counters = {}
    for return_item in items:
        for return_column in return_item.contributing:
            if return_item.reasons:
                return_counters[return_column] = return_counters.get(return_column,0) + 1
    return {'review_columns':return_counters,'observed':len(items),'accepted':sum(return_item.accepted for return_item in items),
            'out_of_support':sum(not return_item.accepted for return_item in items)}
