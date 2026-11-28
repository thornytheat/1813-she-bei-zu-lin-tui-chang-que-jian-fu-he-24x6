from .contracts import return_Signals

return_FEATURE_NAMES = ('serial_gaps', 'cases_open', 'rental_days', 'return_delta', 'identity_gap', 'open_container', 'hire_exposure', 'late_return_pressure')


def return_derive(values):
    return_serial_gaps, return_cases_open, return_rental_days, return_return_delta = return_scaled_inputs(values)
    return_identity_gap = return_serial_gaps*return_cases_open
    return_open_container = return_cases_open*return_return_delta
    return_hire_exposure = return_rental_days*(.5+return_serial_gaps)
    return_late_return_pressure = return_serial_gaps*return_return_delta
    return (return_serial_gaps, return_cases_open, return_rental_days, return_return_delta,
            return_identity_gap, return_open_container, return_hire_exposure, return_late_return_pressure)


def return_signal_row(ticket):
    return_derived = return_derive(ticket.readings)
    return return_Signals(ticket.reference, ticket.area, return_derived, ticket.readings, ticket.outcome, ticket.censored)


def return_scaled_inputs(values):
    return_serial_gaps, return_cases_open, return_rental_days, return_return_delta = values
    return_serial_gaps_fraction = (return_serial_gaps - 0.) / (13. - 0.)
    return_cases_open_fraction = (return_cases_open - 0.) / (16. - 0.)
    return_rental_days_fraction = (return_rental_days - 2.) / (45. - 2.)
    return_return_delta_fraction = (return_return_delta - 0.) / (31. - 0.)
    return return_serial_gaps_fraction, return_cases_open_fraction, return_rental_days_fraction, return_return_delta_fraction


def return_feature_facts(values):
    return_normalized = return_scaled_inputs(values)
    return_calculated = return_derive(values)
    return [{'field': name, 'raw': raw, 'position': round(return_pos, 4), 'derived': round(return_mix, 5)}
            for name, raw, return_pos, return_mix in zip(return_FEATURE_NAMES[:4], values, return_normalized, return_calculated[4:], strict=True)]
