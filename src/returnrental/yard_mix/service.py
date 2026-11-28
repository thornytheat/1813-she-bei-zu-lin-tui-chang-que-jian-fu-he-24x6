from collections import Counter
from .contracts import return_ShiftReport, return_AreaGate, return_GATE_PSI_LIMIT, return_GATE_PSI_STRONG, return_GATE_MIN_PAIR, return_GATE_MIN_BREACHES, return_GATE_AUTO, return_GATE_NO_COMPARABLE, return_GATE_DRIFT
from .buckets import return_column_shift, return_fit_breaks, return_hist_counts, return_psi
from ..accessory_signals.service import return_FEATURE_NAMES, return_support_check
from ..profile import return_AREA_NAMES


def return_watch(reference, present, geometry):
    return_known = {row.area for row in reference}
    return_outside = Counter(row.area for row in present if not return_support_check(row, geometry, return_known).accepted)
    return_old_areas = Counter(row.area for row in reference)
    return_new_areas = Counter(row.area for row in present)
    return_buckets = [return_column_shift(name, [r.number[i] for r in reference], [r.number[i] for r in present])
               for i, name in enumerate(return_FEATURE_NAMES)]
    return_risk = sum(return_outside.values())
    return_areas = tuple({'area': name, 'training': return_old_areas[name], 'current': return_new_areas[name], 'outside': return_outside[name],
                   'share_delta': round(return_new_areas[name]/max(1,len(present))-return_old_areas[name]/max(1,len(reference)), 5)}
                  for name in return_AREA_NAMES)
    return_maximum = max(return_entry.divergence for return_entry in return_buckets)
    if not present:
        return_level = 'EMPTY'
    elif return_risk/len(present) > .25:
        return_level = 'HIGH_OOD'
    elif return_maximum >= .25:
        return_level = 'WATCH_SHIFT'
    else:
        return_level = 'STABLE'
    return return_ShiftReport(tuple(sorted(return_buckets,key=lambda row: (-row.divergence, row.column))), return_areas, return_level, len(present), return_risk)


def return_largest_contributors(report, take=3):
    if take < 1:
        raise ValueError('至少保留一列漂移证据')
    return tuple(return_feature.public() for return_feature in report.features[:take])


def return_conditional_population(report, reference, present):
    # A global mix change can hide a stable process in each work area.
    return_evidence = []
    for area in return_AREA_NAMES:
        return_previous = tuple(row for row in reference if row.area==area)
        current = tuple(row for row in present if row.area==area)
        if not return_previous or not current:
            return_evidence.append({'area':area,'state':'NO_PAIR','source':len(return_previous),'present':len(current),'variables':[]})
            continue
        return_components = []
        for return_column, name in enumerate(return_FEATURE_NAMES):
            source = [row.number[return_column] for row in return_previous]
            return_delivered = [row.number[return_column] for row in current]
            return_candidate = return_column_shift(name,source,return_delivered)
            return_overall = next(return_item for return_item in report.features if return_item.column==return_candidate.column)
            return_components.append({'feature':name,'conditional_psi':return_candidate.divergence,
                               'global_psi':return_overall.divergence,'excess':return_candidate.divergence-return_overall.divergence})
        return_evidence.append({'area':area,'state':'LOW_COUNTS' if min(len(return_previous),len(current))<8 else 'COMPARABLE',
                         'source':len(return_previous),'present':len(current),
                         'variables':sorted(return_components,key=lambda return_item:(-return_item['conditional_psi'],return_item['feature']))})
    return return_evidence


def return_isolate_mix(reference,present):
    return_source_areas = Counter(return_item.area for return_item in reference)
    return_current_areas = Counter(return_item.area for return_item in present)
    if not return_source_areas or not return_current_areas:
        return {'balance':0.,'focus':None,'rows':[]}
    return_n_old,return_n_new = sum(return_source_areas.values()),sum(return_current_areas.values())
    return_entries = []
    for area in return_AREA_NAMES:
        return_previous = return_source_areas[area]/return_n_old
        current = return_current_areas[area]/return_n_new
        return_entries.append({'area':area,'before':return_previous,'now':current,'distance':abs(current-return_previous)})
    return_dominant = max(return_entries,key=lambda return_item:(return_item['distance'],return_item['area']))
    return {'balance':sum(return_item['distance'] for return_item in return_entries)/2,'focus':return_dominant['area'],'rows':return_entries}


def return_window_feedback(area, baseline, current, threshold=.25):
    from math import isfinite
    if threshold<=0 or not isfinite(threshold):
        raise ValueError('漂移报警线须为正有限值')
    baseline = [row for row in baseline if row.area==area]
    current = [row for row in current if row.area==area]
    if not baseline or not current:
        return []
    return_identified = []
    for return_column, name in enumerate(return_FEATURE_NAMES):
        return_score = return_column_shift(name,[row.number[return_column] for row in baseline],[row.number[return_column] for row in current])
        if return_score.divergence>=threshold:
            return_identified.append(return_score.public())
    return sorted(return_identified,key=lambda return_item:(-return_item['psi'],return_item['feature']))
def return_paired_historical_reasons(present,geometry,reference):
    return_known = {return_record.area for return_record in reference}
    return_suspect = [return_support_check(return_record,geometry,return_known) for return_record in present]
    counts = Counter(code for return_finding in return_suspect for code in return_finding.reasons)
    return {'items':len(return_suspect),'review':sum(not return_finding.accepted for return_finding in return_suspect),
            'reasons':dict(counts),'furthest':max((return_item.novelty for return_item in return_suspect),default=0.)}

def return_observable_shift_alerts(present, reference, geometry):
    current = tuple(present)
    return_training = tuple(reference)
    return_changes = return_watch(return_training,current,geometry)
    return [{'area':area,'alerts':return_window_feedback(area,return_training,current)} for area in return_AREA_NAMES
            if any(return_part['area']==area and return_part['current']>=3 for return_part in return_changes.areas)]


def return_area_gates(reference, present, report=None, psi_limit=return_GATE_PSI_LIMIT,
                      strong_limit=return_GATE_PSI_STRONG, min_pair=return_GATE_MIN_PAIR,
                      min_breaches=return_GATE_MIN_BREACHES):
    # 全仓样本混合后会盖住小分区，因此漂移证据按各分区单独计算，再决定该分区能否自动排班。
    reference = tuple(reference)
    present = tuple(present)
    if min_pair < 1 or min_breaches < 1 or psi_limit <= 0 or strong_limit < psi_limit:
        raise ValueError('漂移证据门槛取值非法')
    global_by_column = ({shift.column: shift.divergence for shift in report.features}
                        if report is not None else None)
    gates = []
    for area in return_AREA_NAMES:
        previous = tuple(row for row in reference if row.area == area)
        current = tuple(row for row in present if row.area == area)
        n_ref, n_now = len(previous), len(current)
        if not previous or not current:
            gates.append(return_AreaGate(area, return_GATE_NO_COMPARABLE, n_ref, n_now, False, (),
                                  '缺少可比历史：参考窗或当前窗无该分区样本'))
            continue
        if min(n_ref, n_now) < min_pair:
            # 单子少时 PSI 容易虚高，证据不足不允许据漂移停班，转人工兜底。
            gates.append(return_AreaGate(area, return_GATE_NO_COMPARABLE, n_ref, n_now, False, (),
                                  f'可比样本不足：两侧最少 {min(n_ref, n_now)} 笔，低于证据门槛 {min_pair}'))
            continue
        breaches = []
        for column, name in enumerate(return_FEATURE_NAMES):
            conditional = return_column_shift(name, [row.number[column] for row in previous],
                                              [row.number[column] for row in current]).divergence
            global_psi = (global_by_column[name] if global_by_column is not None
                          else return_column_shift(name, [row.number[column] for row in reference],
                                                   [row.number[column] for row in present]).divergence)
            excess = conditional - global_psi
            # 条件 PSI 只在该分区内部计算：仅由分区占比变化造成的全仓漂移，区内条件 PSI 趋近 0，不会越线。
            # 因此是否停班只看区内条件 PSI 是否越线；excess 仅作“超出全仓多少”的诊断证据保留。
            if conditional >= psi_limit:
                breaches.append({'feature': name, 'conditional_psi': round(conditional, 6),
                                 'global_psi': round(global_psi, 6), 'excess': round(excess, 6),
                                 'strong': conditional >= strong_limit})
        breaches.sort(key=lambda item: (-item['conditional_psi'], item['feature']))
        confirmed = len(breaches) >= min_breaches or any(item['strong'] for item in breaches)
        if confirmed:
            verdict, reason = return_GATE_DRIFT, f'区内条件漂移证实：{len(breaches)} 列越线'
        else:
            verdict, reason = return_GATE_AUTO, '区内证据平稳，保留自动排班'
        gates.append(return_AreaGate(area, verdict, n_ref, n_now, True, tuple(breaches), reason))
    return tuple(gates)


def return_gate_verdict_map(gates):
    return {gate.area: gate.verdict for gate in gates}


def return_drift_gate_actions(gates):
    # 缺可比历史 -> 人工复核（不占班组分钟）；证实漂移 -> 暂停该区自动排班（同样不占分钟）。
    # 返回的是排班器认识的处置原因码，None 表示该分区维持自动排班。
    return {gate.area: ('AREA_NO_COMPARABLE' if gate.verdict == return_GATE_NO_COMPARABLE
                        else 'AREA_DRIFT_HOLD' if gate.verdict == return_GATE_DRIFT else None)
            for gate in gates}

