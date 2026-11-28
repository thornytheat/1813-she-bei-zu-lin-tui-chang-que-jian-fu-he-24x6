import csv
from io import StringIO
from fastapi.testclient import TestClient
from returnrental.api import app
from returnrental.profile import return_BASE_CAPACITY, return_AREA_NAMES
from returnrental.recount_dispatch.service import return_build_plan


def test_api_runs_full_business_document(monkeypatch,tmp_path,session):
    monkeypatch.setenv('DECISION_LOG',str(tmp_path/'decisions.db'))
    return_client=TestClient(app)
    assert return_client.get('/health').json()['status']=='ok'
    before=return_client.get('/api/plan').json()['report']
    assert before['evidence']['validation']['count']>25
    # 报告须给出每个分区的漂移闸门裁决与证据充分性。
    assert [row['area'] for row in before['area_gates']]==list(return_AREA_NAMES)
    assert all(isinstance(row['sufficient_evidence'],bool) for row in before['area_gates'])
    # 闸门是默认行为的附加层：停用闸门后底层容量调度链路仍能预留班组分钟。
    ungated=return_build_plan(session.candidates,return_BASE_CAPACITY)
    assert ungated.summary()['used']>0
    return_response=return_client.post('/api/preview',json={'capacity':0})
    assert return_response.status_code==200
    after=return_response.json()['report']
    assert after['summary']['used']==0 and after['summary']['remaining']==0
    # 闸门默认会把漂移分区挡下，因此与“停用闸门”的同容量方案存在可定位差异。
    from returnrental.recount_dispatch.service import return_affected
    gated=return_build_plan(session.candidates,return_BASE_CAPACITY,gates=session.gate_actions.items())
    assert return_affected(ungated,gated)
    return_first=before['queue'][0]['reference']
    assert return_client.get('/api/records/'+return_first).json()['reference']==return_first
    assert return_client.get('/api/records/not-found').status_code==404
    return_rejected=return_client.get('/api/rejections').json()['rows']
    assert len(return_rejected)==before['evidence']['source']['rejected']
    return_csv_result=return_client.get('/api/export?capacity=0')
    rows=list(csv.DictReader(StringIO(return_csv_result.content.decode('utf-8-sig'))))
    assert len(rows)==after['summary']['total'] and sum(int(row['units']) for row in rows)==0
    payload={'capacity':0,'unavailable':[],'fingerprint':after['fingerprint'],'operator':'验收复核员',
             'key':'check-end-to-end','expected_revision':0}
    return_issue=return_client.post('/api/issue',json=payload)
    assert return_issue.status_code==201 and return_issue.json()['revision']==1
    assert return_client.post('/api/issue',json=payload).status_code==200
    assert return_client.post('/api/issue',json={**payload,'capacity':return_BASE_CAPACITY}).status_code==409
    assert return_client.get('/api/issued/1').json()==return_issue.json()


def test_diagnostics_and_records_cite_same_training_window(monkeypatch,tmp_path):
    monkeypatch.setenv('DECISION_LOG',str(tmp_path/'decisions.db'))
    return_client=TestClient(app)
    reference=return_client.get('/api/plan').json()['report']['queue'][0]['reference']
    return_detail=return_client.get('/api/records/'+reference).json()
    assert {row['field'] for row in return_detail['measurement_bounds']}=={row['field'] for row in return_detail['signals']}
    return_horizon=return_client.get('/api/diagnostics').json()
    assert sum(row['observed'] for row in return_horizon['residuals']['bands'])>25
    assert len(return_horizon['area_impact'])==3
    assert return_horizon['capacity_sensitivity'][0]['capacity']==0
    assert return_horizon['timeline']['queued']==return_horizon['outlier_reasons']['items']
    assert {row['area'] for row in return_horizon['area_gates']}==set(return_AREA_NAMES)
    assert set(return_horizon['gate_actions']).issubset(return_AREA_NAMES)
