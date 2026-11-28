from statistics import mean, median
from .service import return_paired


def return_error_band(model, rows):
    return_guesses = return_paired(model,rows)
    return_errors = sorted(abs(prediction-return_record.target) for prediction,return_record in return_guesses if return_record.target is not None and not return_record.censored)
    if not return_errors:
        return {'count':0,'mean':None,'median':None,'maximum':None}
    return {'count':len(return_errors),'mean':mean(return_errors),'median':median(return_errors),'maximum':return_errors[-1]}


def return_stable_slice(model, rows):
    return_bulk = return_paired(model,rows)
    return_worst = max((abs(prediction-model.predict(return_item.number)) for prediction,return_item in return_bulk),default=0.)
    return {'samples':len(return_bulk),'singleton_delta':return_worst,'passed':return_worst<=1e-8}
