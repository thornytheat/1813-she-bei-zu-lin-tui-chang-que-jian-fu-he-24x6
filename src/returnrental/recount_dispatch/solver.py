from collections import Counter, defaultdict, deque
from .contracts import return_Placement, return_Plan
from ..profile import return_AREA_NAMES

def return_ranking(items):
    """Use lower interval evidence so noisy risk quotes cannot jump the queue."""
    return sorted(items,key=lambda return_item:(bool(return_item.reasons),-round(return_item.band[0]*10),
                                         -return_item.priority,return_item.deadline,return_item.reference))


def return_reconcile(placements, budget, quantities):
    return_booked = sum(return_item.units for return_item in placements)
    return_identifiers = {return_item.candidate.reference for return_item in placements}
    if len(return_identifiers) != len(placements):
        raise ValueError('方案中存在重复单号')
    if return_booked != sum(quantities.values()) or not 0 <= return_booked <= budget:
        raise ValueError('方案容量不守恒')
    for return_item in placements:
        if (return_item.state == 'scheduled') != (return_item.units > 0):
            raise ValueError('单据状态与预留量冲突')
        if return_item.units and return_item.units != return_item.candidate.request:
            raise ValueError('存在被拆分的业务单据')
    return return_Plan(budget, budget-return_booked, tuple(placements), tuple((area, quantities[area]) for area in return_AREA_NAMES))
