from contextlib import closing
from datetime import datetime, timezone
import json
import sqlite3
from .contracts import return_Receipt, return_ReplayConflict, return_StalePlan
from .wire import return_canonical_json, return_fingerprint, return_export_plan


class return_ReceiptStore:
    def __init__(self,path):
        self.path = str(path)
        with closing(self.connect()) as connection:
            connection.execute('''CREATE TABLE IF NOT EXISTS runbook(
                revision INTEGER PRIMARY KEY, key TEXT UNIQUE NOT NULL, fingerprint TEXT NOT NULL,
                operator TEXT NOT NULL, issued_at TEXT NOT NULL, document TEXT NOT NULL, supersedes TEXT)''')

    def connect(self):
        connection = sqlite3.connect(self.path,timeout=12,isolation_level=None)
        connection.row_factory = sqlite3.Row
        return connection

    @staticmethod
    def hydrate(row):
        if row is None:
            return None
        return return_Receipt(row['revision'],row['fingerprint'],row['operator'],row['issued_at'],
                       json.loads(row['document']),row['supersedes'])

    def latest(self):
        with closing(self.connect()) as connection:
            return self.hydrate(connection.execute('SELECT * FROM runbook ORDER BY revision DESC LIMIT 1').fetchone())

    def revision(self, number):
        with closing(self.connect()) as connection:
            return self.hydrate(connection.execute('SELECT * FROM runbook WHERE revision=?',(number,)).fetchone())

    def timeline(self):
        with closing(self.connect()) as connection:
            return [dict(row) for row in connection.execute(
                'SELECT revision, fingerprint,operator,issued_at,supersedes FROM runbook ORDER BY revision DESC')]

    def publish(self,key,operator,expected,content):
        operator = operator.strip()
        if not 4 <= len(key) <= 96 or not 1 <= len(operator) <= 64:
            raise ValueError('签发人或重放标识格式错误')
        identity = return_fingerprint(content)
        with closing(self.connect()) as connection, connection:
            connection.execute('BEGIN IMMEDIATE')
            existing = self.hydrate(connection.execute('SELECT * FROM runbook WHERE key=?',(key,)).fetchone())
            if existing:
                if existing.fingerprint != identity or existing.operator != operator:
                    raise return_ReplayConflict('重放标识已绑定其他内容')
                return existing, False
            current = self.hydrate(connection.execute('SELECT * FROM runbook ORDER BY revision DESC LIMIT 1').fetchone())
            version = current.revision if current else 0
            if expected != version:
                raise return_StalePlan(f'当前签发版本为 {version}')
            issued = datetime.now(timezone.utc).isoformat()
            supersedes = current.fingerprint if current else None
            receipt = return_Receipt(version+1,identity,operator,issued,content,supersedes)
            connection.execute('INSERT INTO runbook VALUES (?,?,?,?,?,?,?)',
                               (receipt.revision,key,identity,operator,issued,return_canonical_json(content),supersedes))
            return receipt, True


def return_verify_receipt_chain(store):
    return_index = list(reversed(store.timeline()))
    return_previous = None
    return_issues = []
    for return_counter, return_descriptor in enumerate(return_index,1):
        row = store.revision(return_descriptor['revision'])
        if row.revision!=return_counter:
            return_issues.append(f'REVISION_GAP:{row.revision}')
        if row.supersedes!=return_previous:
            return_issues.append(f'SUPERSEDES_MISMATCH:{row.revision}')
        if row.fingerprint!=return_fingerprint(row.payload):
            return_issues.append(f'PAYLOAD_MISMATCH:{row.revision}')
        return_previous = row.fingerprint
    return {'healthy':len(return_issues)==0,'versions':len(return_index),'last':return_previous,'violations':return_issues}


def return_signed_batch_totals(store,revision):
    from collections import defaultdict
    row = store.revision(revision)
    if row is None:
        return None
    if not {'queue','summary'} <= row.payload.keys():
        raise ValueError('签发回执没有方案清单')
    return_numbers = defaultdict(int)
    return_state_count = defaultdict(int)
    return_references = set()
    for return_item in row.payload['queue']:
        if return_item['reference'] in return_references:
            raise ValueError('签发快照含同号单据')
        return_references.add(return_item['reference'])
        return_numbers[return_item['area']] += return_item['units']
        return_state_count[return_item['state']] += 1
    source = row.payload['summary']
    return_cons = source['used']==sum(return_numbers.values()) and len(return_references)==source['total']
    return {'revision':revision,'fingerprint':row.fingerprint,'cleared':return_cons,
            'by_area':dict(return_numbers),'states':dict(return_state_count),'total':len(return_references),
            'capacity':source['capacity'],'remaining':source['remaining']}


def return_signed_review_queue(store,revision):
    return_signed = store.revision(revision)
    if return_signed is None:
        return None
    return sorted((return_entry for return_entry in return_signed.payload['queue'] if return_entry['state']=='manual'),
                  key=lambda return_item:(return_item['deadline'],return_item['area'],return_item['reference']))
