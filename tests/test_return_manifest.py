from io import StringIO
import csv
import pytest
from returnrental.workflow import return_DEFAULT_INPUT
from returnrental.return_manifest.service import return_reconcile_delivery
from returnrental.return_manifest.parser import number,return_timestamp,return_InvalidRow


def test_delivery_conservation():
    return_result = return_reconcile_delivery(return_DEFAULT_INPUT.read_bytes())
    assert return_result.reconciles
    assert return_result.delivery_count > 220
    assert len(return_result.digest) == 64
    assert len({return_entry.identity() for return_entry in return_result.rows}) == len(return_result.rows)


def test_revision_collision_quarantines_both():
    # TRAP-14
    return_batch = return_reconcile_delivery(return_DEFAULT_INPUT.read_bytes())
    return_conflicts = [row for row in return_batch.rejected if row.reason=='REVISION_CONFLICT']
    assert len(return_conflicts)==2
    assert return_conflicts[0].reference==return_conflicts[1].reference
    assert all(return_entry.reference!=return_conflicts[0].reference for return_entry in return_batch.rows)


def test_duplicate_is_not_a_conflict():
    return_batch = return_reconcile_delivery(return_DEFAULT_INPUT.read_bytes())
    return_duplicate = next(row for row in return_batch.rejected if row.reason=='REDELIVERY')
    return_winning = [row for row in return_batch.rows if row.reference==return_duplicate.reference]
    assert len(return_winning)==1 and return_winning[0].row<return_duplicate.row


def test_flexible_number_with_strict_groups():
    assert number('１,２３０.５','reading')==1230.5
    with pytest.raises(return_InvalidRow,match='reading'):
        number('1,2','reading')
    with pytest.raises(return_InvalidRow) as return_error:
        number('NaN','outcome')
    assert return_error.value.code=='NONFINITE_READING'


def test_explicit_offset_and_clock_order():
    assert return_timestamp('2025-04-08T08:00+08:00','received')==return_timestamp('2025-04-08T00:00Z','received')
    with pytest.raises(return_InvalidRow) as return_error:
        return_timestamp('2025-04-08T08:00','received')
    assert return_error.value.code=='BAD_TIMESTAMP'


def test_empty_schema_is_a_delivery_error():
    with pytest.raises(ValueError,match='列缺失'):
        return_reconcile_delivery(b'unknown\n')


def test_reordered_header_preserves_payloads():
    source=list(csv.reader(StringIO(return_DEFAULT_INPUT.read_text(encoding='utf-8-sig'))))[:9]
    return_stream=StringIO(newline='')
    csv.writer(return_stream).writerows([return_entry[::-1] for return_entry in source])
    return_reversed_batch=return_reconcile_delivery(return_stream.getvalue().encode())
    return_compare=StringIO(newline='')
    csv.writer(return_compare).writerows(source)
    return_original=return_reconcile_delivery(return_compare.getvalue().encode())
    assert [return_entry.payload() for return_entry in return_reversed_batch.rows]==[return_entry.payload() for return_entry in return_original.rows]


def test_utf8_bom_repeated_header_has_own_reason():
    return_delivery = return_reconcile_delivery(return_DEFAULT_INPUT.read_bytes())
    return_repeated = [return_entry for return_entry in return_delivery.rejected if return_entry.reason=='REPEATED_HEADER']
    assert len(return_repeated)==1
    assert return_repeated[0].row==return_delivery.delivery_count+1
    assert return_repeated[0].reference==''


def test_legacy_export_is_readable():
    return_original = return_DEFAULT_INPUT.read_text(encoding='utf-8-sig')
    expected = return_reconcile_delivery(return_original.encode('utf-8'))
    return_legacy = return_reconcile_delivery(return_original.encode('gb18030'))
    assert return_legacy.rows==expected.rows
    assert return_legacy.rejected==expected.rejected
    assert return_legacy.digest!=expected.digest


def test_event_receipt_protection():
    with return_DEFAULT_INPUT.open(encoding='utf-8-sig',newline='') as source:
        return_cols,return_entry = [next(return_feed) for return_feed in [csv.reader(source),csv.reader(source)]]
    return_entry[3]='2020-04-08T00:00Z'
    return_output=StringIO(newline='')
    csv.writer(return_output).writerows([return_cols,return_entry])
    return_result=return_reconcile_delivery(return_output.getvalue().encode())
    assert return_result.rejected[0].reason=='RECEIVED_BEFORE_EVENT'
    assert return_result.reconciles and not return_result.rows
