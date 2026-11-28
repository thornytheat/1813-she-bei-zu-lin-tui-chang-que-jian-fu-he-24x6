import pytest

from returnrental.accessory_signals.contracts import return_Signals
from returnrental.profile import return_AREA_NAMES
from returnrental.yard_mix.contracts import (
    return_GATE_AUTO, return_GATE_NO_COMPARABLE, return_GATE_DRIFT,
    return_GATE_MIN_PAIR,
)
from returnrental.yard_mix.service import (
    return_area_gates, return_gate_verdict_map, return_drift_gate_actions, return_watch,
)
from returnrental.recount_dispatch.service import return_build_plan
from returnrental.recount_dispatch.contracts import return_Candidate

N_FEATURES = 8
AREA_A, AREA_B, AREA_C = return_AREA_NAMES


def _signal(area, index, values):
    values = tuple(float(v) for v in values)
    return return_Signals(f'{area}-{index}', area, values, values[:4], None, False)


def _area_rows(area, center, count, *, shift=0.0, spread=0.04, seed=0):
    # 确定性伪随机，避免依赖全局随机状态，保证测试可回放。
    rows = []
    for index in range(count):
        jitter = (((index * 37 + seed * 13) % 11) - 5) * spread
        rows.append(_signal(area, index, [center + jitter + shift] * N_FEATURES))
    return rows


def _candidate(reference, area, *, prediction=0.9, request=10, reasons=()):
    return return_Candidate(reference, area, prediction, (0.1, 0.9), request, 0.5,
                            tuple(reasons), 0.3, (), 30, 1)


def test_missing_comparable_history_routes_manual_without_minutes():
    # 规则二：某区缺少可比历史 -> 转人工，且不占班组分钟。
    reference = _area_rows(AREA_A, 0.2, 20) + _area_rows(AREA_B, 0.8, 20)
    present = _area_rows(AREA_A, 0.2, 12) + _area_rows(AREA_B, 0.8, 12) + _area_rows(AREA_C, 0.5, 12)
    gates = return_area_gates(reference, present)
    by_area = return_gate_verdict_map(gates)
    assert by_area[AREA_C] == return_GATE_NO_COMPARABLE
    target = next(gate for gate in gates if gate.area == AREA_C)
    assert target.sufficient is False and target.breaches == ()

    actions = return_drift_gate_actions(gates)
    candidates = [_candidate('C-1', AREA_C), _candidate('A-1', AREA_A)]
    plan = return_build_plan(candidates, 5000, gates=actions.items())
    c_placement = next(item for item in plan.queue if item.candidate.reference == 'C-1')
    assert c_placement.state == 'manual'
    assert c_placement.units == 0
    assert c_placement.resolution == ('AREA_NO_COMPARABLE',)
    assert dict(plan.area_usage)[AREA_C] == 0


def test_sparse_evidence_never_stops_on_drift_alone():
    # 规则一的反例：单子少时 PSI 容易虚高，证据不足只能转人工，不能据此停自动排班。
    reference = _area_rows(AREA_A, 0.2, 20) + _area_rows(AREA_B, 0.8, 20)
    present = _area_rows(AREA_A, 0.2, return_GATE_MIN_PAIR - 1, shift=5.0) + _area_rows(AREA_B, 0.8, 12)
    gates = return_area_gates(reference, present)
    target = next(gate for gate in gates if gate.area == AREA_A)
    assert target.verdict == return_GATE_NO_COMPARABLE
    assert target.sufficient is False
    assert target.reference_count == 20 and target.present_count == return_GATE_MIN_PAIR - 1


def test_global_drift_from_mix_only_keeps_auto_schedule():
    # 规则一：全仓样本分布漂移若只来自分区占比变化，区内过程平稳 -> 照常自动排班。
    reference = _area_rows(AREA_A, 0.2, 20) + _area_rows(AREA_B, 0.8, 20)
    # 当前窗两区占比反转，但各自特征分布与参考窗一致（两侧样本均达到证据门槛）。
    present = _area_rows(AREA_A, 0.2, 16) + _area_rows(AREA_B, 0.8, 8)
    report = return_watch(reference, present, geometry=_geometry(reference))
    gates = return_area_gates(reference, present, report)
    by_area = return_gate_verdict_map(gates)
    assert by_area[AREA_A] == return_GATE_AUTO
    assert by_area[AREA_B] == return_GATE_AUTO
    actions = return_drift_gate_actions(gates)
    # 占比变化的两个可比分区均维持自动；无历史的 C 区按规则二转人工，不影响本断言。
    assert actions[AREA_A] is None and actions[AREA_B] is None


def test_stable_global_but_confirmed_area_drift_holds_only_that_area():
    # 规则三：全仓指标平稳但某区证实漂移 -> 只暂停该区，其他区照常。
    reference = _area_rows(AREA_A, 0.2, 20) + _area_rows(AREA_B, 0.5, 20)
    present = _area_rows(AREA_A, 0.2, 12, shift=2.0) + _area_rows(AREA_B, 0.5, 12)
    gates = return_area_gates(reference, present)
    by_area = return_gate_verdict_map(gates)
    assert by_area[AREA_A] == return_GATE_DRIFT
    assert by_area[AREA_B] == return_GATE_AUTO
    actions = return_drift_gate_actions(gates)
    assert actions[AREA_A] == 'AREA_DRIFT_HOLD' and actions[AREA_B] is None

    candidates = [_candidate('A-1', AREA_A), _candidate('B-1', AREA_B)]
    plan = return_build_plan(candidates, 5000, gates=actions.items())
    placed = {item.candidate.reference: item for item in plan.queue}
    assert placed['A-1'].state == 'held' and placed['A-1'].units == 0
    assert placed['A-1'].resolution == ('AREA_DRIFT_HOLD',)
    assert placed['B-1'].state == 'scheduled' and placed['B-1'].units == 10
    assert dict(plan.area_usage)[AREA_A] == 0 and dict(plan.area_usage)[AREA_B] == 10


def test_drift_hold_does_not_consume_capacity_and_reconciles():
    reference = _area_rows(AREA_A, 0.2, 20)
    present = _area_rows(AREA_A, 0.2, 12, shift=2.0)
    gates = return_area_gates(reference, present)
    actions = return_drift_gate_actions(gates)
    candidates = [_candidate('A-1', AREA_A, request=40), _candidate('A-2', AREA_A, request=60)]
    plan = return_build_plan(candidates, 100, gates=actions.items())
    assert plan.summary()['used'] == 0 and plan.remaining == 100
    assert all(item.state == 'held' and item.units == 0 for item in plan.queue)


def test_hard_review_reason_takes_precedence_over_drift_gate():
    # 与 TRAP-19 一致：单据自身的异常证据优先于分区闸门。
    reference = _area_rows(AREA_A, 0.2, 20)
    present = _area_rows(AREA_A, 0.2, 12, shift=2.0)
    actions = return_drift_gate_actions(return_area_gates(reference, present))
    candidate = _candidate('A-1', AREA_A, reasons=('DEPOSIT_DISPUTED',))
    plan = return_build_plan([candidate], 5000, gates=actions.items())
    item = plan.queue[0]
    assert item.state == 'manual' and item.resolution == ('DEPOSIT_DISPUTED',)


def test_invalid_gate_inputs_fail_closed():
    candidate = _candidate('A-1', AREA_A)
    with pytest.raises(ValueError, match='分区'):
        return_build_plan([candidate], 100, gates=[('不存在分区', 'AREA_DRIFT_HOLD')])
    with pytest.raises(ValueError, match='原因'):
        return_build_plan([candidate], 100, gates=[(AREA_A, 'UNKNOWN_CODE')])
    reference = _area_rows(AREA_A, 0.2, 20)
    with pytest.raises(ValueError, match='门槛'):
        return_area_gates(reference, present=reference, min_pair=0)
    with pytest.raises(ValueError, match='门槛'):
        return_area_gates(reference, present=reference, strong_limit=0.1, psi_limit=0.25)


def test_gate_report_is_complete_and_explains_evidence(session):
    gates = session.area_gates
    assert [gate.area for gate in gates] == list(return_AREA_NAMES)
    public = [gate.public() for gate in gates]
    assert all(set(row) == {'area', 'verdict', 'reference_count', 'present_count',
                            'sufficient_evidence', 'breaches', 'reason'} for row in public)
    for gate in gates:
        if gate.verdict == return_GATE_DRIFT:
            assert gate.sufficient is True and gate.breaches
        if gate.verdict == return_GATE_NO_COMPARABLE:
            assert gate.sufficient is False


def test_gate_redecision_invalidates_preview_fingerprint(session):
    # TRAP-54 在分区闸门上的延伸：上游数据更新导致分区改判时，旧试算指纹必须失效，签发前需重算。
    from returnrental.return_evidence.service import return_fingerprint
    scenario = {'capacity': 5000, 'unavailable': []}

    def fingerprint_for(gate_verdicts):
        return return_fingerprint({'source': session.data_key, 'scenario': scenario,
                                   'area_gates': dict(gate_verdicts)})

    before = return_gate_verdict_map(session.area_gates)
    redecided = dict(before)
    changed_area = next(area for area, verdict in before.items()
                        if verdict != return_GATE_DRIFT) if any(
        v != return_GATE_DRIFT for v in before.values()) else next(iter(before))
    redecided[changed_area] = (return_GATE_AUTO
                               if before[changed_area] == return_GATE_DRIFT else return_GATE_DRIFT)
    assert before != redecided
    assert fingerprint_for(before) != fingerprint_for(redecided)
    # 同一裁决重复试算指纹稳定，保证幂等。
    assert fingerprint_for(before) == fingerprint_for(before)


def _geometry(reference):
    from returnrental.accessory_signals.service import return_learn_geometry
    return return_learn_geometry(tuple(reference))
