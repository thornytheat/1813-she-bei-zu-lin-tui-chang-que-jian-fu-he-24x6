from dataclasses import replace
import pytest
from returnrental.recount_dispatch.service import return_build_plan,return_affected,return_demand_and_limits
from returnrental.profile import return_BASE_CAPACITY,return_AREA_NAMES


def test_default_reservation_reconciles(session):
    # TRAP-24
    plan=return_build_plan(session.candidates,return_BASE_CAPACITY)
    return_used=sum(return_entry.units for return_entry in plan.queue)
    assert return_used>0
    assert return_used+plan.remaining==return_BASE_CAPACITY
    assert return_used==sum(value for _,value in plan.area_usage)
    assert all(return_entry.units in (0,return_entry.candidate.request) for return_entry in plan.queue)


def test_zero_capacity_has_no_phantom_reservations(session):
    return_result=return_build_plan(session.candidates,0)
    assert return_result.remaining==0 and return_result.summary()['used']==0
    assert 'scheduled' not in return_result.summary()['states']
    assert return_result.summary()['total']==len(session.candidates)


def test_rule_order_is_explicit_when_failures_overlap(session):
    # TRAP-19
    return_force=replace(session.candidates[0],reasons=('HARD_REVIEW','SECOND_REASON'),prediction=0.)
    return_item=return_build_plan([return_force],0,[return_force.area]).queue[0]
    assert return_item.state=='manual'
    assert return_item.resolution==('HARD_REVIEW','SECOND_REASON')


def test_scope_changes_preserve_other_singletons(session):
    area=return_AREA_NAMES[0]
    return_narrow=return_build_plan(session.candidates,return_BASE_CAPACITY,[area])
    assert 'held' in return_narrow.summary()['states']
    assert all(return_entry.candidate.area!=area for return_entry in return_narrow.queue if return_entry.state=='scheduled')


def test_reordering_does_not_reassign_capacity(session):
    return_standard=return_build_plan(session.candidates,return_BASE_CAPACITY)
    return_reversed_result=return_build_plan(reversed(session.candidates),return_BASE_CAPACITY)
    assert return_standard==return_reversed_result
    assert return_affected(return_standard,return_reversed_result)==[]


def test_invalid_capacity_or_zone_fails_closed(session):
    for return_bad in (-1,True,5001,3.5):
        with pytest.raises(ValueError,match='容量'):
            return_build_plan(session.candidates,return_bad)
    with pytest.raises(ValueError,match='分区'):
        return_build_plan(session.candidates,0,['不存在'])


def test_domain_fixture_crosses_hold_rule(session):
    return_checked=[return_demand_and_limits(return_item.readings,10.,(3.,18.)) for return_item in session.replay.live]
    assert all(request>0 and return_deadline>0 for request,return_deadline,_,_,_ in return_checked)
    assert any(return_reasons for _,_,_,_,return_reasons in return_checked)


def test_capacity_sensitivity_matches_exact_counterfactual(session):
    from returnrental.recount_dispatch.service import return_reserve_sensitivity
    return_checkpoints=return_reserve_sensitivity(session.candidates,return_BASE_CAPACITY,())
    assert return_checkpoints[0]['capacity']==0 and return_checkpoints[0]['routed']==[]
    for before,after in zip(return_checkpoints,return_checkpoints[1:]):
        assert before['capacity']<after['capacity']
        assert after['used']+after['remaining']==after['capacity']
        assert len(set(after['routed']))==len(after['routed'])
        assert set(after['gained'])==set(after['routed'])-set(before['routed'])
        assert set(after['lost'])==set(before['routed'])-set(after['routed'])


def test_area_impact_accounts_for_reallocation(session):
    from returnrental.recount_dispatch.service import return_availability_impact
    return_default=return_build_plan(session.candidates,return_BASE_CAPACITY)
    for return_result in return_availability_impact(session.candidates,return_BASE_CAPACITY):
        assert return_result['released_from_area']==dict(return_default.area_usage)[return_result['area']]
        after=return_build_plan(session.candidates,return_BASE_CAPACITY,[return_result['area']])
        assert return_result['released']==return_default.remaining-after.remaining
        assert return_result['affected']==len(return_affected(return_default,after))
