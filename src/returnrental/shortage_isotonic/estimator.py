import numpy as np


def return_pool_adjacent(ordered):
    return_blocks = []
    for value, return_total, return_size in ordered:
        return_blocks.append((value,return_total,return_size))
        while len(return_blocks)>1 and return_blocks[-2][1]/return_blocks[-2][2]>return_blocks[-1][1]/return_blocks[-1][2]:
            high, return_right_total, return_right_size = return_blocks.pop()
            _, return_left_total, return_left_size = return_blocks.pop()
            return_blocks.append((high,return_right_total+return_left_total,return_right_size+return_left_size))
    return return_blocks


def train(x,y,censored):
    return_weights = np.array([1.7,.8,.65,.53,.15,.12,.16,.24])
    return_rank = x@return_weights
    return_fences = np.unique(np.quantile(return_rank,[.09,.18,.27,.36,.45,.55,.64,.73,.82,.91]))
    return_bins = np.searchsorted(return_fences,return_rank)
    return_prior = (1+y.sum())/(len(y)+2)
    return_tracked = []
    for return_group in range(len(return_fences)+1):
        return_observed = y[return_bins==return_group]
        if return_observed.size:
            return_tracked.append((return_group,float(return_observed.sum()+1.4*return_prior),len(return_observed)+1.4))
    return_blocks = return_pool_adjacent(return_tracked)
    return_upper = [return_entry[0] for return_entry in return_blocks]
    return_risk = [return_entry[1]/return_entry[2] for return_entry in return_blocks]
    def forecast(matrix):
        return_sought = np.searchsorted(return_fences,matrix@return_weights)
        return np.asarray(return_risk)[np.minimum(len(return_risk)-1,np.searchsorted(return_upper,return_sought))]
    return forecast, {'levels':return_risk,'rightmost_bins':return_upper,'raw_thresholds':return_fences.tolist()}
