from dataclasses import dataclass

# 区内条件漂移证据线：与全局 PSI 报警线保持同一尺度。
return_GATE_PSI_LIMIT = .25
# 单凭一个高 PSI 不足以停班，需要更强证据才允许单独触发。
return_GATE_PSI_STRONG = .5
# 证据充分性门槛：两侧样本都达到该量才允许据漂移停自动排班。
return_GATE_MIN_PAIR = 8
# 至少两列条件漂移同时越线，才算“证实”区内过程漂移。
return_GATE_MIN_BREACHES = 2

# 分区自动排班裁决：保持自动 / 转人工（缺可比历史）/ 暂停自动排班（证实漂移）。
return_GATE_AUTO = 'AUTO_SCHEDULE'
return_GATE_NO_COMPARABLE = 'MANUAL_NO_HISTORY'
return_GATE_DRIFT = 'HOLD_DRIFT'


@dataclass(frozen=True, slots=True)
class return_AreaGate:
    area: str
    verdict: str
    reference_count: int
    present_count: int
    sufficient: bool
    breaches: tuple[dict, ...]
    reason: str

    def public(self):
        return {'area': self.area, 'verdict': self.verdict,
                'reference_count': self.reference_count, 'present_count': self.present_count,
                'sufficient_evidence': self.sufficient, 'breaches': list(self.breaches),
                'reason': self.reason}


@dataclass(frozen=True, slots=True)
class return_FeatureShift:
    column: str
    divergence: float
    training_count: int
    live_count: int
    reference_buckets: tuple[int, ...]
    current_buckets: tuple[int, ...]
    cuts: tuple[float, ...]

    def public(self):
        return {'feature': self.column, 'psi': self.divergence, 'training_count': self.training_count,
                'live_count': self.live_count, 'reference_buckets': self.reference_buckets,
                'current_buckets': self.current_buckets, 'cuts': self.cuts}

@dataclass(frozen=True, slots=True)
class return_ShiftReport:
    features: tuple[return_FeatureShift, ...]
    areas: tuple[dict, ...]
    level: str
    reviewed: int
    abnormal: int

    def public(self):
        return {'features': [shift.public() for shift in self.features], 'areas': self.areas,
                'level': self.level, 'live_count': self.reviewed, 'outside': self.abnormal}
