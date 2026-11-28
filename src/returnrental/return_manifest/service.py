from collections import defaultdict
from hashlib import sha256
from .contracts import return_ImportBatch, return_Rejection
from .parser import return_InvalidRow, return_parse_rows, return_parse_ticket


def return_reconcile_delivery(payload):
    return_indexed = defaultdict(list)
    return_quarantine = []
    return_delivery_count = 0
    for row, header, values in return_parse_rows(payload):
        return_delivery_count += 1
        if tuple(values) == header:
            return_quarantine.append(return_Rejection(row, '', 'REPEATED_HEADER', '交付文件分段表头'))
            continue
        return_candidate = values[header.index('reference')] if len(values) == len(header) else ''
        try:
            return_record = return_parse_ticket(row, header, values)
        except return_InvalidRow as return_error:
            return_quarantine.append(return_Rejection(row, return_candidate[:48], return_error.code, str(return_error)))
        else:
            return_indexed[return_record.identity()].append(return_record)
    return_accepted = []
    for key, return_versions in sorted(return_indexed.items()):
        return_branches = {return_item.payload() for return_item in return_versions}
        if len(return_branches) == 1:
            return_accepted.append(return_versions[0])
            return_rejected = return_versions[1:]
            code = 'REDELIVERY'
        else:
            return_rejected = return_versions
            code = 'REVISION_CONFLICT'
        for return_record in return_rejected:
            return_quarantine.append(return_Rejection(return_record.row, key[0], code, f'修订 {key[1]}'))
    return_result = return_ImportBatch(tuple(return_accepted), tuple(sorted(return_quarantine, key=lambda return_item: return_item.row)),
                         return_delivery_count, sha256(payload).hexdigest())
    if not return_result.reconciles:
        raise ValueError('导入笔数未对平')
    return return_result
