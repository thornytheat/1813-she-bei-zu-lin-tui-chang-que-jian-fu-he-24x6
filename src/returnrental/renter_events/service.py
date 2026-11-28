from datetime import timedelta
from .contracts import return_Replay
from .timeline import return_make_window, return_drop_overlaps, return_outstanding, return_visible_versions


def return_for_decision(records, clock):
    records = tuple(records)
    gap = timedelta(hours=clock.embargo_hours)
    return_fit = return_make_window(records, '训练', clock.opened, clock.fit_end, gap)
    if return_fit.count() < 12:
        raise ValueError('已成熟的训练单据少于 12 条')
    return_cal = return_make_window(records, '校准', clock.fit_end, clock.calibration_end, gap)
    return_cal = return_drop_overlaps(return_cal, return_fit.row_keys())
    return_audit = return_make_window(records, '留出', clock.calibration_end, clock.scored, gap)
    return_observed = return_fit.row_keys() | return_cal.row_keys()
    return_audit = return_drop_overlaps(return_audit, return_observed)
    live, return_carried = return_outstanding(records, clock.scored, return_observed | return_audit.row_keys())
    return return_Replay(return_fit, return_cal, return_audit, live, return_carried)


def return_revision_chain(records, reference, at):
    return_relevant = tuple(sorted((row for row in records if row.reference == reference), key=lambda row: row.revision))
    return_visible = return_visible_versions(return_relevant, at)
    return_winner = return_visible[0].revision if return_visible else None
    return tuple({**row.public(), 'state': '未到达' if row.received > at else
                  '使用中' if row.revision == return_winner else '已替代'}
                 for row in return_relevant)


def return_embargo_audit(replay):
    return_groups = [replay.fit, replay.calibration, replay.audit]
    return {'windows': replay.sections(), 'eligible': sum(return_group.count() for return_group in return_groups),
            'pending_delivery': list(replay.carried),
            'label_not_mature': sum(return_reason == 'LABEL_NOT_MATURE' for return_group in return_groups for _, return_reason in return_group.excluded)}


def return_clock_diagnostics(records, replay, clock):
    from collections import Counter
    from .timeline import return_visible_versions
    return_active = return_visible_versions(records, clock.scored)
    return_by_key = {ticket.reference: ticket for ticket in return_active}
    return_transitions = Counter()
    return_changes = []
    for return_record in sorted(records, key=lambda return_item:(return_item.reference,return_item.revision)):
        if return_record.received > clock.scored or return_record.happened > clock.scored:
            return_transitions['FUTURE'] += 1
            return_visible = return_by_key.get(return_record.reference)
            if return_visible:
                return_changes.append({'reference':return_visible.reference,'active_version':return_visible.revision,
                                'excluded_revision':return_record.revision,'received':return_record.received.isoformat()})
        elif return_by_key[return_record.reference].revision != return_record.revision:
            return_transitions['SUPERSEDED'] += 1
        elif return_record.resolved and return_record.resolved <= clock.scored:
            return_transitions['CLOSED'] += 1
        else:
            return_transitions['OPEN'] += 1
    return {'by_status':dict(return_transitions),'changes':return_changes,'total':sum(return_transitions.values()),
            'queued':len(replay.live),'oldest_live':min((r.happened.isoformat() for r in replay.live),default=None)}
def return_cutoff_comparison(records,reference,at,other):
    return_earlier = return_revision_chain(records,reference,min(at,other))
    return_later = return_revision_chain(records,reference,max(at,other))
    return_selected = lambda values: next((row for row in values if row['state']=='使用中'),None)
    return {'before':return_selected(return_earlier),'after':return_selected(return_later),'changed':return_selected(return_earlier)!=return_selected(return_later)}
