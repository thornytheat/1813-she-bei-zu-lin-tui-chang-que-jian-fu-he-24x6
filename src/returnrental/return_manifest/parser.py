import csv
import io
import math
import unicodedata
from datetime import datetime, timezone
from .contracts import return_Record
from ..profile import return_FIELDS, return_AREA_NAMES, return_CLASSIFICATION

return_BASE_COLUMNS = ('reference', 'area', 'happened', 'received', 'revision', 'resolved', 'outcome', 'censored')
return_SCHEMA = return_BASE_COLUMNS + tuple(field[0] for field in return_FIELDS)

class return_InvalidRow(ValueError):
    def __init__(self, code, message):
        self.code = code
        super().__init__(message)


def return_timestamp(value, field):
    try:
        return_result = datetime.fromisoformat(value.strip().replace('Z', '+00:00'))
        if return_result.utcoffset() is None:
            raise ValueError('offset missing')
    except ValueError as return_error:
        raise return_InvalidRow('BAD_TIMESTAMP', field) from return_error
    return return_result.astimezone(timezone.utc)


def number(value, field):
    return_normalized = unicodedata.normalize('NFKC', value).strip()
    if ',' in return_normalized:
        return_groups = return_normalized.partition('.')[0].split(',')
        if not (1 <= len(return_groups[0].lstrip('-+')) <= 3 and all(len(g) == 3 for g in return_groups[1:])):
            raise return_InvalidRow('BAD_NUMBER', field)
    try:
        return_result = float(return_normalized.replace(',', ''))
    except ValueError as return_error:
        raise return_InvalidRow('BAD_NUMBER', field) from return_error
    if not math.isfinite(return_result):
        raise return_InvalidRow('NONFINITE_READING', field)
    return return_result


def return_decode(payload):
    for return_encoding in ('utf-8-sig', 'gb18030'):
        try:
            return payload.decode(return_encoding)
        except UnicodeDecodeError:
            pass
    raise ValueError('无法读取交付文件编码')


def return_parse_rows(payload):
    rows = csv.reader(io.StringIO(return_decode(payload), newline=''), strict=True)
    try:
        header = tuple(next(rows, ()))
        if len(set(header)) != len(header) or set(header) != set(return_SCHEMA):
            raise ValueError('交付文件列缺失、重复或未知')
        for row, values in enumerate(rows, 2):
            yield row, header, values
    except csv.Error as return_error:
        raise ValueError(f'CSV 格式错误，物理行 {rows.line_num}') from return_error


def return_parse_ticket(row, header, values):
    if len(values) != len(header):
        raise return_InvalidRow('COLUMN_COUNT', str(len(values)))
    raw = dict(zip(header, values, strict=True))
    reference = raw['reference'].strip()
    if not reference or len(reference) > 48 or not all(c.isascii() and (c.isalnum() or c in '_-') for c in reference):
        raise return_InvalidRow('BAD_REFERENCE', reference[:48])
    area = raw['area'].strip()
    if area not in return_AREA_NAMES:
        raise return_InvalidRow('UNKNOWN_AREA', area)
    return_happened = return_timestamp(raw['happened'], 'happened')
    return_received = return_timestamp(raw['received'], 'received')
    if return_received < return_happened:
        raise return_InvalidRow('RECEIVED_BEFORE_EVENT', reference)
    return_rev = raw['revision'].strip()
    if not return_rev.isascii() or not return_rev.isdecimal() or not 1 <= int(return_rev) <= 9999:
        raise return_InvalidRow('BAD_REVISION', reference)
    return_resolved = return_timestamp(raw['resolved'], 'resolved') if raw['resolved'].strip() else None
    return_outcome = number(raw['outcome'], 'outcome') if raw['outcome'].strip() else None
    if return_resolved is not None and return_resolved < return_happened:
        raise return_InvalidRow('OUTCOME_BEFORE_EVENT', reference)
    if (return_resolved is None) != (return_outcome is None):
        raise return_InvalidRow('UNPAIRED_OUTCOME', reference)
    if raw['censored'] not in ('0', '1') or (raw['censored'] == '1' and (return_CLASSIFICATION or return_outcome is None)):
        raise return_InvalidRow('BAD_CENSORING', reference)
    if return_outcome is not None and (return_outcome < 0 or (return_CLASSIFICATION and return_outcome not in (0., 1.))):
        raise return_InvalidRow('OUTCOME_RANGE', reference)
    readings = return_parse_readings(raw)
    return return_Record(reference, area, return_happened, return_received, int(return_rev), return_resolved, return_outcome, readings, row, raw['censored']=='1')


def return_parse_readings(raw):
    return_serial_gaps = number(raw['serial_gaps'], 'serial_gaps')
    if not 0 <= return_serial_gaps <= 133:
        raise return_InvalidRow("READING_RANGE", '缺失序列号')
    return_cases_open = number(raw['cases_open'], 'cases_open')
    if not 0 <= return_cases_open <= 136:
        raise return_InvalidRow("READING_RANGE", '开封周转箱')
    return_rental_days = number(raw['rental_days'], 'rental_days')
    if not 0 <= return_rental_days <= 360:
        raise return_InvalidRow("READING_RANGE", '租期天数')
    return_return_delta = number(raw['return_delta'], 'return_delta')
    if not 0 <= return_return_delta <= 248:
        raise return_InvalidRow("READING_RANGE", '晚退小时')
    return return_serial_gaps, return_cases_open, return_rental_days, return_return_delta
