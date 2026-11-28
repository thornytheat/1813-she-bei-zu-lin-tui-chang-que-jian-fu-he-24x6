from dataclasses import replace
from datetime import timedelta
from returnrental.renter_events.service import return_for_decision, return_revision_chain,return_embargo_audit
from returnrental.renter_events.timeline import return_visible_versions


def test_future_correction_cannot_reach_training(session):
    # TRAP-42
    return_original=session.replay.fit.booked[0]
    return_future=replace(return_original,revision=99,received=session.clock.scored+timedelta(days=1),outcome=999.)
    return_second=return_for_decision(session.source.rows+(return_future,),session.clock)
    assert return_second.fit.booked==session.replay.fit.booked
    assert return_second.calibration.booked==session.replay.calibration.booked
    assert return_second.audit.booked==session.replay.audit.booked


def test_windows_never_share_an_identity(session):
    return_groups=[session.replay.fit.row_keys(),session.replay.calibration.row_keys(),session.replay.audit.row_keys()]
    assert all(return_groups[i].isdisjoint(return_groups[j]) for i in range(len(return_groups)) for j in range(i+1,len(return_groups)))
    assert sum(map(len,return_groups))==return_embargo_audit(session.replay)['eligible']


def test_late_delivery_retained_in_report(session):
    return_delays=[return_reason for window in (session.replay.fit,session.replay.calibration,session.replay.audit) for _,return_reason in window.excluded]
    assert 'LATE_DELIVERY' in return_delays
    assert 'EMBARGO' in return_delays
    assert 'LABEL_NOT_MATURE' in return_delays


def test_revision_chain_marks_future_unavailable(session):
    return_original=next(row for row in session.replay.live if row.revision>1)
    return_history=return_revision_chain(session.source.rows,return_original.reference,session.clock.scored)
    assert [row['state'] for row in return_history]==['已替代','使用中','未到达']
    assert return_history[1]['revision']==return_original.revision


def test_order_of_delivery_does_not_change_replay(session):
    return_reversed_replay=return_for_decision(reversed(session.source.rows),session.clock)
    assert return_reversed_replay.fit.booked==session.replay.fit.booked
    assert return_reversed_replay.live==session.replay.live


def test_event_and_receipt_must_both_be_visible(session):
    # TRAP-23
    return_record=session.replay.live[0]
    return_later=replace(return_record,received=session.clock.scored+timedelta(minutes=1))
    assert not return_visible_versions([return_later],session.clock.scored)
    assert return_visible_versions([return_record],session.clock.scored)==(return_record,)


def test_clock_reconciles_every_stored_revision(session):
    from returnrental.renter_events.service import return_clock_diagnostics
    return_total=return_clock_diagnostics(session.source.rows,session.replay,session.clock)
    assert return_total['total']==len(session.source.rows)
    assert return_total['by_status']['FUTURE']>=1
    assert return_total['by_status']['SUPERSEDED']>=1
    assert return_total['queued']==len(session.replay.live)
    assert return_total['changes'][0]['excluded_revision']==3


def test_comparison_replays_selected_document(session):
    from returnrental.renter_events.service import return_cutoff_comparison
    ticket=next(return_item for return_item in session.replay.live if return_item.revision==2)
    return_result=return_cutoff_comparison(session.source.rows,ticket.reference,session.clock.fit_end,session.clock.scored)
    assert return_result['before'] is None
    assert return_result['after']['revision']==2
    assert return_result['changed']
    return_same=return_cutoff_comparison(session.source.rows,ticket.reference,session.clock.scored,session.clock.scored)
    assert return_same['before']==return_same['after']
    assert not return_same['changed']


def test_overlapping_identity_removed_even_when_event_is_revised(session):
    from returnrental.renter_events.contracts import return_Window
    from returnrental.renter_events.timeline import return_drop_overlaps
    return_record=session.replay.calibration.booked[0]
    window=return_Window('later',(session.clock.fit_end,session.clock.calibration_end),(return_record,),())
    after=return_drop_overlaps(window,{return_record.reference})
    assert after.count()==0
    assert after.excluded==((return_record.reference,'ALREADY_SEEN'),)
