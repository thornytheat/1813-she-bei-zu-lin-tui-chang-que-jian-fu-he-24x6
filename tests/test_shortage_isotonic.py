from dataclasses import replace
import numpy as np
import pytest
from returnrental.shortage_isotonic.service import return_fit,return_paired,return_local_sensitivity
from returnrental.shortage_isotonic.diagnosis import return_stable_slice,return_error_band
from returnrental.accessory_signals.service import return_signal_row


def test_batch_and_singleton_agree(session):
    # TRAP-53
    return_result=return_stable_slice(session.model,list(session.live_signals.values())[::2])
    assert return_result['passed'] and return_result['samples']>=10


def test_shape_validation_rejects_ragged_projection(session):
    with pytest.raises(ValueError,match='列数'):
        session.model.batch(np.ones((7,4)))
    with pytest.raises(ValueError,match='非有限'):
        session.model.batch(np.full((7,8), np.inf))
    assert session.model.batch(np.empty((0,8))).shape==(0,)


def test_model_parameter_signature_has_no_holdout(session):
    return_matured=tuple(return_signal_row(row) for row in session.replay.fit.booked)
    assert return_fit(return_matured).describe()==session.model.describe()
    return_modified=replace(return_matured[0],target=1.-return_matured[0].target if session.model.classification else return_matured[0].target+4)
    assert return_fit((return_modified,)+return_matured[1:]).parameters['fit_sha256']!=session.model.parameters['fit_sha256']


def test_duplicate_fit_cannot_silently_change_weight(session):
    row=return_signal_row(session.replay.fit.booked[0])
    with pytest.raises(ValueError,match='重复'):
        return_fit([row]*13)


def test_sensitivity_matches_independent_probe(session):
    ticket=next(iter(session.live_signals.values()))
    return_base=session.model.predict(ticket.number)
    return_facts=return_local_sensitivity(session.model,ticket)
    return_revised=list(ticket.number)
    return_revised[0]+=.04
    assert return_facts[0]['difference']==pytest.approx(session.model.predict(return_revised)-return_base,abs=1e-8)
    assert len(return_facts)==8


def test_training_error_summary_matches_paired_projection(session):
    rows=tuple(return_signal_row(row) for row in session.replay.fit.booked)
    return_actual=return_error_band(session.model,rows)
    return_comparison=[abs(return_estimate-row.target) for return_estimate,row in return_paired(session.model,rows) if not row.censored]
    assert return_actual['count']==len(return_comparison)
    assert return_actual['maximum']==max(return_comparison)


def test_grouped_effects_match_raw_training(session):
    from returnrental.shortage_isotonic.service import return_grouped_fit_effects
    return_groups=return_grouped_fit_effects(session.model,session.training)
    expected=sum(not return_record.censored for return_record in session.training)
    assert sum(return_group['votes'] for return_group in return_groups)==expected
    for return_group in return_groups:
        assert return_group['prediction_min']<=return_group['prediction_max']
        assert return_group['underestimate_count']+return_group['overestimate_count']<=return_group['votes']


def test_physical_bounds_equal_direct_scoring(session):
    from returnrental.shortage_isotonic.service import return_measurement_uncertainty
    from returnrental.accessory_signals.service import return_perturbation_paths
    return_paths=return_perturbation_paths(session.replay.live[0],session.geometry)
    return_reported=return_measurement_uncertainty(session.model,return_paths)
    for return_item,expected in zip(return_reported,return_paths,strict=True):
        return_estimate=session.model.predict(expected['upper_input'])
        assert return_item['forecast_at_high']==pytest.approx(return_estimate,abs=1e-8)
        assert return_item['forecast_at_high']-return_item['forecast_at_low']==return_item['marginal_difference']
    assert not return_measurement_uncertainty(session.model,[])


def test_attribution_shares_reconcile(session):
    from returnrental.shortage_isotonic.service import return_attribution_breakdown
    row=next(iter(session.live_signals.values()))
    return_facts=return_attribution_breakdown(session.model,row)
    return_magnitudes=[abs(return_item['difference']) for return_item in return_facts]
    assert return_magnitudes==sorted(return_magnitudes,reverse=True)
    expected=1 if any(return_magnitudes) else 0
    assert sum(row['share'] for row in return_facts)==pytest.approx(expected)
