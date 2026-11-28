import csv
import io
import json
from hashlib import sha256
from .contracts import return_Export


def return_canonical_json(payload):
    return json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(',',':'), allow_nan=False)


def return_fingerprint(payload):
    return sha256(return_canonical_json(payload).encode()).hexdigest()


def return_cell(value):
    if isinstance(value, str) and value.startswith(('=', '+', '-', '@', '\t', '\r')):
        return "'"+value
    return value


def return_export_plan(plan, reference):
    return_buffer = io.StringIO(newline='')
    return_writer = csv.writer(return_buffer,lineterminator='\r\n')
    return_writer.writerow(['reference','area','prediction','lower','upper','revision','state','units','resolution'])
    for return_entry in plan.queue:
        return_item = return_entry.candidate
        return_writer.writerow([return_cell(return_item.reference),return_cell(return_item.area),return_item.prediction,*return_item.band,return_item.source_revision,
                         return_entry.state,return_entry.units,'|'.join(return_entry.resolution)])
    return_contents = return_buffer.getvalue().encode('utf-8-sig')
    return return_Export(return_contents,'returnrental-'+reference[:12]+'.csv',sha256(return_contents).hexdigest(),len(plan.queue))
