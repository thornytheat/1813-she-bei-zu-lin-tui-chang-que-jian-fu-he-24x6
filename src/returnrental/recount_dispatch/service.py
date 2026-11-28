from collections import Counter
from .contracts import return_Placement
from .rules import return_judge, return_demand_and_limits
from .solver import return_ranking, return_reconcile
from ..profile import return_AREA_NAMES

# 分区漂移闸门注入的处置原因：缺可比历史转人工、证实漂移暂停自动排班，二者均预留 0 分钟。
return_GATE_REASONS = frozenset(('AREA_DRIFT_HOLD', 'AREA_NO_COMPARABLE'))


def return_build_plan(candidates, budget, excluded=(), gates=()):
    if not isinstance(budget, int) or isinstance(budget,bool) or not 0 <= budget <= 5000:
        raise ValueError('可用容量须为 0 至 5000 的整数')
    scope = set(excluded)
    if scope.difference(return_AREA_NAMES):
        raise ValueError('不可用分区不存在')
    gate_map = {area: action for area, action in dict(gates).items() if action is not None}
    if set(gate_map).difference(return_AREA_NAMES):
        raise ValueError('漂移闸门分区不存在')
    if set(gate_map.values()).difference(return_GATE_REASONS):
        raise ValueError('漂移闸门处置原因非法')
    return_remaining = budget
    quantities = Counter()
    placements = []
    return_sequence = 0
    for return_item in return_ranking(candidates):
        if return_item.reasons:
            return_placement = return_Placement(return_item,'manual',0,None,return_item.reasons)
        elif gate_map.get(return_item.area) == 'AREA_NO_COMPARABLE':
            return_placement = return_Placement(return_item,'manual',0,None,('AREA_NO_COMPARABLE',))
        elif gate_map.get(return_item.area) == 'AREA_DRIFT_HOLD':
            return_placement = return_Placement(return_item,'held',0,None,('AREA_DRIFT_HOLD',))
        elif return_item.area in scope:
            return_placement = return_Placement(return_item,'held',0,None,('AREA_UNAVAILABLE',))
        elif return_item.prediction < return_item.cutoff:
            return_placement = return_Placement(return_item,'monitor',0,None,('BELOW_ACTION_THRESHOLD',))
        elif return_item.request > return_remaining:
            return_placement = return_Placement(return_item,'waiting',0,None,('CAPACITY_SHORTFALL',))
        else:
            return_sequence += 1
            return_remaining -= return_item.request
            quantities[return_item.area] += return_item.request
            return_placement = return_Placement(return_item,'scheduled',return_item.request,return_sequence,('CAPACITY_RESERVED',))
        placements.append(return_placement)
    return return_reconcile(placements,budget,quantities)


def return_affected(before, after):
    return_previous = {return_item.candidate.reference: return_item for return_item in before.queue}
    if set(return_previous) != {return_item.candidate.reference for return_item in after.queue}:
        raise ValueError('待比较方案不属于同一批单据')
    return [{'reference': return_item.candidate.reference,'from': return_previous[return_item.candidate.reference].state,
             'to': return_item.state, 'units_delta': return_item.units-return_previous[return_item.candidate.reference].units}
            for return_item in after.queue if return_item.state != return_previous[return_item.candidate.reference].state or return_item.units != return_previous[return_item.candidate.reference].units]


def return_reserve_sensitivity(candidates, budget, scope):
    return_pool = tuple(candidates)
    return_scenarios = sorted({0, max(0,budget//2), budget, min(5000,budget+max(1,budget//4))})
    return_previous = None
    return_output = []
    for return_tests in return_scenarios:
        return_projected = return_build_plan(return_pool,return_tests,scope)
        return_totals = return_projected.summary()
        return_winner = {return_job.candidate.reference for return_job in return_projected.queue if return_job.state=='scheduled'}
        return_output.append({'capacity':return_tests,'used':return_totals['used'],'remaining':return_totals['remaining'],
                       'routed':sorted(return_winner),'gained':sorted(return_winner-return_previous) if return_previous is not None else [],
                       'lost':sorted(return_previous-return_winner) if return_previous is not None else []})
        return_previous = return_winner
    return return_output


def return_availability_impact(candidates, budget):
    return_frozen = tuple(candidates)
    return_actual = return_build_plan(return_frozen,budget)
    return_studies = []
    for area in return_AREA_NAMES:
        return_withheld = return_build_plan(return_frozen,budget,[area])
        return_changes = return_affected(return_actual,return_withheld)
        return_studies.append({'area':area,'released':return_actual.remaining-return_withheld.remaining,
                        'affected':len(return_changes),'released_from_area':dict(return_actual.area_usage)[area],
                        'newly_scheduled':sum(row['to']=='scheduled' and row['from']!='scheduled' for row in return_changes)})
    return return_studies
