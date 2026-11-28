import csv
from io import StringIO
from fastapi.testclient import TestClient
from returnrental.api import app
from returnrental.profile import return_BASE_CAPACITY


def test_api_runs_full_business_document(monkeypatch,tmp_path):
    monkeypatch.setenv('DECISION_LOG',str(tmp_path/'decisions.db'))
    return_client=TestClient(app)
    assert return_client.get('/health').json()['status']=='ok'
    before=return_client.get('/api/plan').json()['report']
    assert before['summary']['used']>0
    assert before['evidence']['validation']['count']>25
    return_response=return_client.post('/api/preview',json={'capacity':0})
    assert return_response.status_code==200
    after=return_response.json()['report']
    assert after['summary']['used']==0
    assert return_response.json()['comparison']['changed']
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
