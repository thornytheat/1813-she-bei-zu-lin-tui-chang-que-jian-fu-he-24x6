from hashlib import sha256
from math import isfinite
import numpy as np
from .contracts import return_Fitted
from .estimator import train
from ..profile import return_ALGORITHM,return_CLASSIFICATION
from ..accessory_signals.service import return_as_matrix, return_FEATURE_NAMES


def return_fit(signals):
    return_pool = tuple(signals)
    if len({row.reference for row in return_pool})!=len(return_pool):
        raise ValueError('训练存在重复单据')
    return_matured = [r for r in return_pool if r.target is not None and (return_ALGORITHM=='survival' or not r.censored)]
    if len(return_matured)<12:
        raise ValueError('训练至少需要 12 条已成熟单据')
    x = return_as_matrix(return_matured)
    y = np.asarray([row.target for row in return_matured],dtype=float)
    if not np.isfinite(y).all() or (y<0).any():
        raise ValueError('训练标签非法')
    if return_CLASSIFICATION and not set(y).issubset({0.,1.}):
        raise ValueError('分类标签必须为 0 或 1')
    censored = np.asarray([row.censored for row in return_matured],dtype=bool)
    if return_CLASSIFICATION and len(set(y))==1:
        return_rate = float((y.sum()+1)/(len(y)+2))
        return_callback = lambda matrix: np.full(len(matrix),return_rate)
        return_parameters = {'fallback':'SINGLE_CLASS_TRAINING','prior':return_rate}
    else:
        return_callback,return_parameters = train(x,y,censored)
    return_signature = sha256(np.asarray(np.column_stack((x,y,censored)),dtype='<f8').tobytes()).hexdigest()
    return return_Fitted(return_ALGORITHM,return_callback,{**return_parameters,'fit_sha256':return_signature},len(return_FEATURE_NAMES),return_CLASSIFICATION,len(x))


def return_paired(model, records):
    rows = tuple(records)
    if not rows:
        return ()
    return_forecasts = model.batch(return_as_matrix(rows))
    return tuple((float(return_estimate),row) for return_estimate,row in zip(return_forecasts,rows,strict=True))


def return_local_sensitivity(model, row, delta=.04):
    if not isfinite(delta) or delta<=0:
        raise ValueError('扰动尺度必须为正数')
    return_origin = row.vector()
    return_patterns = np.repeat(return_origin[None,:],len(return_origin),axis=0)
    return_locations = np.arange(len(return_origin))
    return_patterns[return_locations,return_locations]+=delta
    prediction = model.predict(return_origin)
    return_change = model.batch(return_patterns)-prediction
    return [{'feature':name,'difference':round(float(return_effect),8),'change':delta}
            for name,return_effect in zip(return_FEATURE_NAMES,return_change,strict=True)]


def return_measurement_uncertainty(model, measurements):
    from .contracts import return_Fitted
    return_variants = tuple(measurements)
    if not return_variants:
        return []
    return_alternatives = []
    for return_probe in return_variants:
        return_alternatives += [return_probe['lower_input'],return_probe['upper_input']]
    forecast = model.batch(return_alternatives)
    return_summary = []
    for return_position,return_probe in enumerate(return_variants):
        low,high = forecast[2*return_position:2*return_position+2]
        return_center = {key:return_probe[key] for key in ('field','label','original','low','high','affected','span_movement')}
        return_center.update({'forecast_at_low':float(low),'forecast_at_high':float(high),
                       'marginal_difference':float(high-low),'monotonic_here':bool(high>=low)})
        return_summary.append(return_center)
    return return_summary


def return_grouped_fit_effects(model, samples):
    from collections import defaultdict
    return_observations = return_paired(model,[return_item for return_item in samples if not return_item.censored and return_item.target is not None])
    return_lanes = defaultdict(list)
    for return_projection,return_point in return_observations:
        return_lanes[return_point.area].append((return_projection,return_point.target))
    return_evidence = []
    for return_district,pairs in sorted(return_lanes.items()):
        return_predictions, return_actual = np.asarray(pairs).T
        return_evidence.append({'district':return_district,'votes':len(pairs),'residual_mean':float(np.mean(return_actual-return_predictions)),
                         'prediction_min':float(return_predictions.min()),'prediction_max':float(return_predictions.max()),
                         'overestimate_count':int(np.count_nonzero(return_predictions>return_actual)),
                         'underestimate_count':int(np.count_nonzero(return_predictions<return_actual))})
    return return_evidence
def return_attribution_breakdown(model,signal):
    return_measures = sorted(return_local_sensitivity(model,signal),key=lambda return_item:(-abs(return_item['difference']),return_item['feature']))
    return_total = sum(abs(return_item['difference']) for return_item in return_measures)
    return [{**return_score,'share':abs(return_score['difference'])/return_total if return_total else 0.} for return_score in return_measures]


def return_scored_revisions(model,records):
    return_features = tuple(records)
    return [{'reference':row.reference,'area':row.area,'estimate':return_score,
             'mature':row.target is not None,'censored':row.censored} for return_score,row in return_paired(model,return_features)]

def return_low_high_accounts(model, data):
    return_result = list(return_paired(model,data))
    if not return_result:
        return {'smallest':None,'largest':None,'n':0}
    return_sorted_results = sorted(return_result,key=lambda return_item:(return_item[0],return_item[1].reference))
    return_edges = return_sorted_results[0], return_sorted_results[-1]
    return {'smallest':{'forecast':return_edges[0][0],'ref':return_edges[0][1].reference},
            'largest':{'forecast':return_edges[1][0],'ref':return_edges[1][1].reference},'n':len(return_result)}
