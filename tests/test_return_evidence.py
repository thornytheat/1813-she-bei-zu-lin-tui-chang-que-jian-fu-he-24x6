from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from csv import DictReader
from io import StringIO
import pytest
from returnrental.return_evidence.service import return_ReceiptStore,return_export_plan,return_fingerprint
from returnrental.return_evidence.contracts import return_StalePlan,return_ReplayConflict


def test_delivery_csv_has_exact_count_and_capacity(session):
    key,plan,_=session.preview()
    return_result=return_export_plan(plan,key)
    rows=list(DictReader(StringIO(return_result.contents.decode('utf-8-sig'))))
    assert len(rows)==return_result.row_count==len(plan.queue)
    assert sum(int(row['units']) for row in rows)==plan.summary()['used']
    assert sha256(return_result.contents).hexdigest()==return_result.sha256


def test_issue_is_idempotent_and_versioned(tmp_path):
    store=return_ReceiptStore(tmp_path/'book.db')
    return_first,return_fresh=store.publish('same-key','测试复核员',0,{'slots':9})
    return_again,return_replayed=store.publish('same-key','测试复核员',0,{'slots':9})
    assert return_first==return_again and return_fresh and not return_replayed
    return_next_row,_=store.publish('different-key','测试复核员',1,{'slots':10})
    assert return_next_row.revision==2 and return_next_row.supersedes==return_first.fingerprint
    assert store.revision(1)==return_first


def test_changed_input_rejects_old_preview(session):
    # TRAP-54
    before,_,_=session.preview()
    return_different,_,_=session.preview(0)
    assert before!=return_different
    assert before==session.preview()[0]
    assert return_fingerprint({'b':2,'a':1})==return_fingerprint({'a':1,'b':2})


def test_changed_replay_payload_reports_conflict(tmp_path):
    store=return_ReceiptStore(tmp_path/'book.db')
    store.publish('same-key','测试复核员',0,{'slots':9})
    with pytest.raises(return_ReplayConflict):
        store.publish('same-key','测试复核员',1,{'slots':15})
    assert len(store.timeline())==1


def test_concurrent_version_collision_never_double_signs(tmp_path):
    store=return_ReceiptStore(tmp_path/'book.db')
    def perform(j):
        try:
            return store.publish(f'key-{j}','测试复核员',0,{'candidate':j})[0].revision
        except return_StalePlan:
            return None
    with ThreadPoolExecutor(max_workers=3) as return_workers:
        return_results=list(return_workers.map(perform,range(3)))
    assert return_results.count(1)==1
    assert len(store.timeline())==1


def test_sql_parameters_keep_operator_text(tmp_path):
    store=return_ReceiptStore(tmp_path/'book.db')
    operator="O'Liu / 晚班"
    return_result,_=store.publish('safe-idempotency',operator,0,{'sheet':'完整'})
    assert return_result.operator==operator
    assert store.latest().payload=={'sheet':'完整'}


def test_signoff_verification_detects_changed_payload(tmp_path):
    from returnrental.return_evidence.service import return_verify_receipt_chain
    store=return_ReceiptStore(tmp_path/'book.db')
    return_original,_=store.publish('version-one','测试复核员',0,{'slots':9})
    store.publish('version-two','测试复核员',1,{'slots':10})
    assert return_verify_receipt_chain(store)['healthy']
    from contextlib import closing
    with closing(store.connect()) as return_conn:
        return_conn.execute('UPDATE runbook SET document=? WHERE revision=?',('{"slots":11}',return_original.revision))
    return_audit=return_verify_receipt_chain(store)
    assert not return_audit['healthy']
    assert return_audit['violations']==['PAYLOAD_MISMATCH:1']


def test_signed_report_totals_can_be_replayed(session,tmp_path):
    from returnrental.return_evidence.service import return_signed_batch_totals,return_signed_review_queue
    store=return_ReceiptStore(tmp_path/'book.db')
    return_signed=session.document()
    return_entry,_=store.publish('docket-check','测试复核员',0,return_signed)
    report=return_signed_batch_totals(store,return_entry.revision)
    assert report['cleared'] and report['total']==return_signed['summary']['total']
    assert sum(report['by_area'].values())==return_signed['summary']['used']
    return_jobs=return_signed_review_queue(store,return_entry.revision)
    assert all(row['state']=='manual' for row in return_jobs)
    assert len(return_jobs)==return_signed['summary']['states']['manual']
    assert return_signed_batch_totals(store,77) is None
    assert return_signed_review_queue(store,77) is None
