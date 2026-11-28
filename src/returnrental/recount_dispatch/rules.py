from math import ceil, isfinite
from .contracts import return_Candidate
from ..accessory_signals.service import return_feature_facts, return_scaled_inputs


def return_demand_and_limits(readings, prediction, band):
    return_serial_gaps, return_cases_open, return_rental_days, return_return_delta = return_scaled_inputs(readings)
    return_expected_returnrental = prediction
    return_requested_returnrental = 5+12*return_cases_open+4*return_rental_days
    return_deadline_returnrental = ceil(21+40*return_serial_gaps+21*return_rental_days)
    return_cutoff_returnrental = 0.30 + .06 * return_serial_gaps
    return_priority_returnrental = return_expected_returnrental + .6 * band[0] + .05*return_serial_gaps

    return_reasons = []
    if return_serial_gaps>.81 and return_return_delta>.71:
        return_reasons.append('DEPOSIT_DISPUTED')
    if return_cases_open>.83 and return_rental_days>.78:
        return_reasons.append('MULTI_SITE_INVENTORY')
    if return_return_delta>.90 and return_serial_gaps<.15:
        return_reasons.append('HANDOVER_TIMESTAMP_CHECK')

    return (return_requested_returnrental, return_deadline_returnrental, return_cutoff_returnrental,
            return_priority_returnrental, tuple(return_reasons))


def return_judge(ticket, signal, mapping, support, model):
    raw = model.predict(signal.number)
    prediction = mapping.apply(raw)
    band = mapping.band(raw)
    if not isfinite(prediction):
        raise ValueError('预测应为有限值')
    request, return_deadline, threshold, return_priority, return_errors = return_demand_and_limits(ticket.readings, prediction, band)
    return_reasons = return_errors + support.reasons
    if mapping.status in {'NO_LABELS', 'SINGLE_CLASS', 'LOW_SUPPORT'}:
        return_reasons += ('CALIBRATION_REVIEW',)
    return return_Candidate(ticket.reference, ticket.area, round(prediction,6), tuple(round(v,6) for v in band),
                     max(1,ceil(request)), round(return_priority,8), return_reasons, threshold,
                     tuple(return_feature_facts(ticket.readings)), return_deadline, ticket.revision)
