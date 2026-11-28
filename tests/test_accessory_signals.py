from dataclasses import replace
import numpy as np
import pytest
from returnrental.accessory_signals.service import return_signal_row,return_learn_geometry,return_as_matrix,return_support_check,return_feature_facts,return_FEATURE_NAMES,return_to_standard


def test_zero_spread_is_well_defined(session):
    # TRAP-32
    return_position=return_signal_row(session.replay.fit.booked[0])
    return_shape=return_learn_geometry([return_position]*15)
    assert tuple(return_shape.scales)==(1.,)*8
    assert set(return_shape.constant)==set(return_FEATURE_NAMES)
    assert np.array_equal(return_to_standard(return_position.number,return_shape), np.zeros(8))


def test_domain_signals_attach_numeric_evidence(session):
    ticket=session.replay.live[0]
    signal=return_signal_row(ticket)
    return_facts=return_feature_facts(ticket.readings)
    assert len(signal.number)==8 and len(return_facts)==4
    assert [return_fact['raw'] for return_fact in return_facts]==list(ticket.readings)
    assert return_facts[0]['derived']==round(signal.number[4],5)


def test_ood_can_veto_a_high_point_forecast(session):
    # TRAP-44
    signal=return_signal_row(replace(session.replay.live[0],readings=(1e3,)*4))
    report=return_support_check(signal,session.geometry,{signal.area})
    assert 'OUTSIDE_READING_ENVELOPE' in report.reasons
    assert report.novelty>4.2
    assert return_FEATURE_NAMES[0] in report.contributing


def test_no_training_peek_into_candidates(session):
    return_fit=[return_signal_row(row) for row in session.replay.fit.booked]
    assert return_learn_geometry(return_fit)==session.geometry
    return_extended=return_learn_geometry(return_fit+[replace(return_fit[0],number=(9000.,)*8)]*len(return_fit))
    assert return_extended.centers!=session.geometry.centers


def test_unknown_area_requires_review(session):
    row=return_signal_row(session.replay.live[0])
    return_result=return_support_check(row,session.geometry,set())
    assert not return_result.accepted and 'AREA_WITHOUT_HISTORY' in return_result.reasons


def test_empty_and_nonfinite_matrix_rejected(session):
    with pytest.raises(ValueError,match='非空'):
        return_as_matrix([])
    row=return_signal_row(session.replay.fit.booked[0])
    with pytest.raises(ValueError,match='非有限'):
        return_as_matrix([replace(row,number=(float('nan'),)*8)])


def test_physical_probe_updates_dependent_features(session):
    from returnrental.accessory_signals.service import return_perturbation_paths
    ticket=session.replay.live[0]
    return_details=return_perturbation_paths(ticket,session.geometry)
    assert len(return_details)==4
    assert tuple(row['original'] for row in return_details)==ticket.readings
    for return_index,return_check in enumerate(return_details):
        assert return_check['upper_input'][return_index]>return_check['lower_input'][return_index]
        assert return_check['field'] in return_check['affected']
        assert return_check['span_movement']>0
    assert any(len(row['affected'])>1 for row in return_details)


def test_perturbation_reads_physical_lower_bound(session):
    from returnrental.accessory_signals.service import return_perturbation_paths
    return_original=session.replay.live[0]
    return_at_zero=replace(return_original,readings=(0.,*return_original.readings[1:]))
    return_first=return_perturbation_paths(return_at_zero,session.geometry)[0]
    assert return_first['low']==0.
    assert return_first['low']==return_first['original']<return_first['high']
    assert return_first['lower_input']==return_signal_row(return_at_zero).number


def test_quality_flags_shift_without_refitting(session):
    from returnrental.accessory_signals.service import return_feature_quality
    return_roster=list(session.training)
    return_standard=return_feature_quality(return_roster,session.geometry)
    return_addition=replace(return_roster[0],number=(1000.,)*8)
    return_modified=return_feature_quality(return_roster+[return_addition],session.geometry)
    assert all(return_new['max_robust_distance']>return_prior['max_robust_distance'] for return_new,return_prior in zip(return_modified,return_standard,strict=True))
    assert [row['feature'] for row in return_standard]==list(return_FEATURE_NAMES)
