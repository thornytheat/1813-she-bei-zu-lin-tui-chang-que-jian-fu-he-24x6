from collections import defaultdict
from datetime import timedelta
from .contracts import return_Window


def return_visible_versions(records, at):
    return_active = {}
    for return_record in records:
        if return_record.happened > at or return_record.received > at:
            continue
        current = return_active.get(return_record.reference)
        if current is None or (return_record.revision, return_record.received) > (current.revision, current.received):
            return_active[return_record.reference] = return_record
    return tuple(sorted(return_active.values(), key=lambda ticket: (ticket.happened, ticket.reference)))


def return_classify_interval(records, low, high, gap):
    return_visible = return_visible_versions(records, high)
    candidates = [return_record for return_record in return_visible if low <= return_record.happened < high]
    return_exclusions = []
    return_available = []
    for return_item in candidates:
        return_resolved = return_item.resolved
        if return_item.happened >= high - gap:
            return_exclusions.append((return_item.reference, 'EMBARGO'))
        elif return_resolved is None or return_resolved >= high:
            return_exclusions.append((return_item.reference, 'LABEL_NOT_MATURE'))
        else:
            return_available.append(return_item)
    return_seen = {return_item.reference for return_item in candidates}
    return_delayed = defaultdict(list)
    for return_record in records:
        if return_record.reference not in return_seen and low <= return_record.happened < high and return_record.received > high:
            return_delayed[return_record.reference].append(return_record)
    return_exclusions.extend((key, 'LATE_DELIVERY') for key in sorted(return_delayed))
    return tuple(return_available), tuple(return_exclusions)


def return_make_window(records, name, low, high, gap):
    return_staged, return_exclusions = return_classify_interval(records, low, high, gap)
    return return_Window(name, (low, high), return_staged, return_exclusions)


def return_drop_overlaps(window, keys):
    return_flagged = tuple((return_record.reference, 'ALREADY_SEEN') for return_record in window.booked if return_record.reference in keys)
    return_remaining = tuple(return_record for return_record in window.booked if return_record.reference not in keys)
    return return_Window(window.position, window.dates, return_remaining, window.excluded + return_flagged)


def return_outstanding(records, at, trained):
    keys = {return_record.reference for return_record in records if return_record.happened <= at}
    return_visible = return_visible_versions(records, at)
    live = tuple(ticket for ticket in return_visible if ticket.reference not in trained
                 and (ticket.resolved is None or ticket.resolved > at))
    return_carried = tuple(sorted(keys.difference(ticket.reference for ticket in return_visible)))
    return live, return_carried
