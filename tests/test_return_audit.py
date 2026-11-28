from dataclasses import replace
import numpy as np
import pytest
from returnrental.return_audit.service import return_calibrate,return_evaluate,return_average_precision,return_benchmark,return_residual_radius
from returnrental.return_audit.calibration import return_stable_probability


def test_empty_calibration_signals_manual_review(session):
    return_rule=return_calibrate([],session.model.classification)
    assert return_rule.status=='NO_LABELS' and return_rule.count==0
    return_result=return_evaluate([],return_rule,0.,session.model.classification)
    assert return_result.model is None and return_result.baseline is None and return_result.count==0


def test_class_prior_never_explodes():
    # TRAP-43
    assert return_average_precision([(.9,0),(.2,0)]) is None
    assert return_average_precision([(.9,1),(.2,0)])==1.
    assert return_average_precision([(.9,1),(.9,0)])==.5


def test_probability_extremes_against_reference():
    values=return_stable_probability([-500.,0.,500.])
    assert np.isfinite(values).all()
    assert values[0]==pytest.approx(7.124576406741286e-218,rel=1e-12,abs=0.)
    assert values[1:].tolist()==[.5,1.]


def test_quantile_rank_preserves_ties():
    assert return_residual_radius([3,1,7,2,2])==7.
    assert return_residual_radius([.5])==.5
    assert return_residual_radius([])==0.


def test_benchmark_uses_median_or_probability():
    assert return_benchmark([1,1,100],False)==1
    assert return_benchmark([0,1,1],True)==pytest.approx(2/3)
    with pytest.raises(ValueError,match='成熟'):
        return_benchmark([],False)


def test_audit_compares_same_eligible_people(session):
    row=session.validation.public()
    assert row['count']>25
    assert row['model']>=0 and row['baseline']>0
    assert sum(return_group['n'] for return_group in row['strata'])==row['count']
    assert sum(return_group['covered'] for return_group in row['strata'])==row['covered']


def test_censoring_excludes_truth_from_audit(session):
    return_anchor=next(iter(session.live_signals.values()))
    return_pair=[(.9,replace(return_anchor,target=1.,censored=True))]
    assert return_evaluate(return_pair,session.calibration,.5,session.model.classification).count==0


def test_residual_bias_respects_cutoff_and_censor(session):
    from returnrental.return_audit.service import return_audit_residuals
    return_anchor=next(iter(session.live_signals.values()))
    return_known=replace(return_anchor,target=.8,censored=False)
    pairs=[(.5,return_known),(.9,replace(return_known,censored=True))]
    report=return_audit_residuals(pairs,session.calibration)
    assert report['bias']==session.calibration.apply(.5)-.8
    assert report['bands'][0]['observed']==1
    assert report['coverage'] in (0.,1.)


def test_reliability_bins_preserve_octet_counts(session):
    from returnrental.return_audit.service import return_reliability_points
    return_anchor=next(iter(session.live_signals.values()))
    return_given=[(p,replace(return_anchor,target=float(i%2))) for i,p in enumerate([0.,.08,.19,.2,.5,.73,.95,1.])]
    return_output=return_reliability_points(return_given,session.calibration)
    if session.model.classification:
        assert sum(x['n'] for x in return_output)==len(return_given)
        assert return_output[-1]['bounds']==[.8,1.]
        assert all(return_item['predicted'] is None for return_item in return_output if return_item['n']==0)
    else:
        assert return_output==[]


def test_threshold_grid_scores_instead_of_guessing(session):
    from returnrental.return_audit.service import return_choose_operating_threshold
    return_anchor=next(iter(session.live_signals.values()))
    return_measured=[(.1,replace(return_anchor,target=0.)),(.7,replace(return_anchor,target=1.))]
    with pytest.raises(ValueError,match='正'):
        return_choose_operating_threshold(return_measured,session.calibration,missed_cost=0)
    return_result=return_choose_operating_threshold(return_measured,session.calibration)
    if session.model.classification:
        return_best=return_result['minimum']
        assert return_best['dispatch_loss']==min(return_item['dispatch_loss'] for return_item in return_result['grid'])
    else:
        assert return_result is None
