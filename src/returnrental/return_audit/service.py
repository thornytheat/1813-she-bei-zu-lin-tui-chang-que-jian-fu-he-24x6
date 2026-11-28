from collections import defaultdict
from statistics import mean, median
from .calibration import return_calibrate, return_residual_radius
from .contracts import return_Validation


def return_benchmark(labels, classification):
    return_settled = [return_label for return_label in labels if return_label is not None]
    if not return_settled:
        raise ValueError('参考线缺少成熟结果')
    return mean(return_settled) if classification else median(return_settled)


def return_average_precision(points):
    return_total = sum(return_actual == 1 for _, return_actual in points)
    if not return_total:
        return None
    return_buckets = defaultdict(list)
    for return_estimate, return_actual in points:
        return_buckets[return_estimate].append(return_actual)
    return_considered = return_retrieved = 0
    return_result = 0.0
    for return_score in sorted(return_buckets, reverse=True):
        return_group = return_buckets[return_score]
        return_hits = int(sum(return_group))
        return_retrieved += return_hits
        return_considered += len(return_group)
        return_result += return_hits / return_total * return_retrieved / return_considered
    return return_result


def return_evaluate(pairs, mapping, baseline, classification):
    return_by_area = defaultdict(list)
    for raw, row in pairs:
        if row.target is None or row.censored:
            continue
        return_estimate = mapping.apply(raw)
        low, high = mapping.band(raw)
        return_by_area[row.area].append((return_estimate, row.target, low <= row.target <= high))
    rows = [return_record for return_group in return_by_area.values() for return_record in return_group]
    return_loss = lambda guess, return_actual: (guess-return_actual)**2 if classification else abs(guess-return_actual)
    return_strata = tuple({'area': area, 'n': len(records), 'loss': round(mean(return_loss(e, y) for e, y, _ in records), 6),
                    'covered': sum(return_covered for _, _, return_covered in records)} for area, records in sorted(return_by_area.items()))
    return return_Validation('Brier' if classification else 'MAE',
                      mean(return_loss(return_estimate, return_actual) for return_estimate, return_actual, _ in rows) if rows else None,
                      mean(return_loss(baseline, return_actual) for _, return_actual, _ in rows) if rows else None,
                      len(rows), sum(y == 1 for _, y, _ in rows) if classification else 0,
                      sum(return_overlap for _, _, return_overlap in rows),
                      return_average_precision([(e,y) for e,y,_ in rows]) if classification else None, return_strata)


def return_audit_residuals(pairs,calibration):
    from statistics import median
    residuals = [(calibration.apply(return_score)-row.target,row.area) for return_score,row in pairs
                 if row.target is not None and not row.censored]
    if not residuals:
        return {'median':None,'bias':None,'coverage':None,'bands':[]}
    return_buckets = []
    for area in sorted({name for _,name in residuals}):
        return_signed = [return_error for return_error,name in residuals if name==area]
        return_inside = sum(abs(return_error)<=calibration.radius+1e-12 for return_error in return_signed)
        return_buckets.append({'area':area,'observed':len(return_signed),'bias':mean(return_signed),
                        'covered':return_inside,'overestimate':sum(return_error>0 for return_error in return_signed),
                        'underestimate':sum(return_error<0 for return_error in return_signed)})
    return_global_error = [return_error for return_error,_ in residuals]
    return {'median':median(return_global_error),'bias':mean(return_global_error),'bands':return_buckets,
            'coverage':sum(row['covered'] for row in return_buckets)/len(return_global_error)}


def return_reliability_points(pairs,mapping):
    return_effective = [(mapping.apply(return_score),row.target) for return_score,row in pairs if row.target is not None and not row.censored]
    if not mapping.classification:
        return []
    return_bins = [[] for _ in range(5)]
    for return_projection,return_actual in return_effective:
        return_bins[min(4,int(return_projection*5))].append((return_projection,return_actual))
    return_reliability = []
    for return_index,points in enumerate(return_bins):
        if points:
            return_avg_pred = mean(prediction for prediction,_ in points)
            return_rate = mean(return_actual for _,return_actual in points)
        else:
            return_avg_pred = return_rate = None
        return_reliability.append({'bin':return_index,'bounds':[return_index/5,(return_index+1)/5],'n':len(points),
                            'predicted':return_avg_pred,'observed':return_rate,
                            'gap':abs(return_avg_pred-return_rate) if points else None})
    return return_reliability
def return_choose_operating_threshold(pairs,mapping,missed_cost=3.,false_cost=1.):
    if min(missed_cost,false_cost)<=0:
        raise ValueError('复核成本须为正')
    if not mapping.classification:
        return None
    labels = [(mapping.apply(return_score),return_point.target) for return_score,return_point in pairs if not return_point.censored and return_point.target is not None]
    if len({return_label for _,return_label in labels})<2:
        return None
    return_cases = []
    for return_level in (.15,.25,.35,.45,.55,.65,.75,.85):
        return_missed = sum(return_score<return_level and return_observed==1 for return_score,return_observed in labels)
        return_unnecessary = sum(return_score>=return_level and return_observed==0 for return_score,return_observed in labels)
        return_cases.append({'threshold':return_level,'missed':return_missed,'unnecessary':return_unnecessary,
                      'dispatch_loss':missed_cost*return_missed+false_cost*return_unnecessary})
    return {'minimum':min(return_cases,key=lambda return_item:(return_item['dispatch_loss'],return_item['missed'],return_item['threshold'])),'grid':return_cases}
