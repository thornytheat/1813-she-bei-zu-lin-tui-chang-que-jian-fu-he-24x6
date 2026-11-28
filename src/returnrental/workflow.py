from dataclasses import asdict
from datetime import datetime
from pathlib import Path
import json
from .profile import return_CLASSIFICATION, return_BASE_CAPACITY
from .return_manifest.service import return_reconcile_delivery
from .renter_events.contracts import return_Clock
from .renter_events.service import return_for_decision, return_revision_chain, return_embargo_audit, return_clock_diagnostics, return_cutoff_comparison
from .accessory_signals.service import return_learn_geometry, return_signal_row, return_support_check, return_perturbation_paths, return_feature_quality, return_summarize_feature_flags
from .shortage_isotonic.service import return_fit, return_paired, return_local_sensitivity, return_measurement_uncertainty, return_grouped_fit_effects, return_attribution_breakdown, return_scored_revisions, return_low_high_accounts
from .return_audit.service import return_calibrate, return_evaluate, return_benchmark, return_audit_residuals, return_reliability_points, return_choose_operating_threshold
from .yard_mix.service import return_watch, return_conditional_population, return_isolate_mix, return_paired_historical_reasons, return_observable_shift_alerts, return_area_gates, return_gate_verdict_map, return_drift_gate_actions
from .recount_dispatch.service import return_build_plan, return_judge, return_affected, return_reserve_sensitivity, return_availability_impact
from .return_evidence.service import return_fingerprint

return_DATA = Path(__file__).resolve().parents[2]/'sample_data'
return_DEFAULT_INPUT = return_DATA/'returnrental-business-export.csv'
return_DEFAULT_CLOCK = return_DATA/'decision-window.json'


class Session:
    def __init__(self, source=return_DEFAULT_INPUT, specification=return_DEFAULT_CLOCK):
        payload = Path(source).read_bytes()
        raw_clock = json.loads(Path(specification).read_text(encoding='utf-8'))
        self.clock = return_Clock(*(datetime.fromisoformat(raw_clock[key]) for key in
                             ('opened','fit_end','calibration_end','scored')), raw_clock['embargo_hours'])
        self.source = return_reconcile_delivery(payload)
        self.replay = return_for_decision(self.source.rows,self.clock)
        return_training = tuple(return_signal_row(row) for row in self.replay.fit.booked)
        cal_rows = tuple(return_signal_row(row) for row in self.replay.calibration.booked)
        audit_rows = tuple(return_signal_row(row) for row in self.replay.audit.booked)
        self.training = return_training
        self.audit = audit_rows
        self.calibration_rows = cal_rows
        self.by_reference = {row.reference:row for row in self.replay.live}
        self.live_signals = {row.reference:return_signal_row(row) for row in self.replay.live}
        self.geometry = return_learn_geometry(return_training)
        self.model = return_fit(return_training)
        self.calibration = return_calibrate(return_paired(self.model,cal_rows),return_CLASSIFICATION)
        baseline = return_benchmark([row.target for row in return_training if not row.censored],return_CLASSIFICATION)
        self.validation = return_evaluate(return_paired(self.model,audit_rows),self.calibration,baseline,return_CLASSIFICATION)
        self.shift = return_watch(return_training,tuple(self.live_signals.values()),self.geometry)
        # 分区各算漂移：全仓混合会盖住小分区，闸门决定各分区还能否自动排班。
        self.area_gates = return_area_gates(return_training,tuple(self.live_signals.values()),self.shift)
        self.gate_actions = {area: action for area, action in return_drift_gate_actions(self.area_gates).items()
                             if action is not None}
        self.candidates = tuple(return_judge(ticket,self.live_signals[ticket.reference],self.calibration,
                                      return_support_check(self.live_signals[ticket.reference],self.geometry,
                                                    {row.area for row in return_training}),self.model)
                                for ticket in self.replay.live)
        self.data_key = return_fingerprint({'payload':self.source.digest,'window':raw_clock,
                                     'estimator':self.model.describe(),'policy':'returnrental-1'})

    def evidence(self):
        return {'source': {'delivered':self.source.delivery_count,'accepted':len(self.source.rows),
                            'rejected':len(self.source.rejected),'digest':self.source.digest},
                'replay':return_embargo_audit(self.replay),'validation':self.validation.public(),
                'model':self.model.describe(),'calibration':self.calibration.public(),
                'geometry':self.geometry.inspect(),'shift':self.shift.public(),
                'area_gates':[gate.public() for gate in self.area_gates],'as_of':self.clock.scored.isoformat()}

    def diagnostics(self):
        incoming = tuple(self.live_signals.values())
        evaluation = return_paired(self.model,self.audit)
        return {'timeline':return_clock_diagnostics(self.source.rows,self.replay,self.clock),
                'training_support':return_feature_quality(self.training,self.geometry),
                'training_residuals':return_grouped_fit_effects(self.model,self.training),
                'projection_boundaries':return_low_high_accounts(self.model,incoming),
                'shift_alerts':return_observable_shift_alerts(incoming,self.training,self.geometry),
                'flagged_signals':return_summarize_feature_flags(incoming,self.geometry,{row.area for row in self.training}),
                'residuals':return_audit_residuals(evaluation,self.calibration),
                'reliability':return_reliability_points(evaluation,self.calibration),
                'operating_threshold':return_choose_operating_threshold(return_paired(self.model,self.calibration_rows),self.calibration),
                'outlier_reasons':return_paired_historical_reasons(incoming,self.geometry,self.training),
                'audited_records':return_scored_revisions(self.model,self.audit),
                'conditional_drift':return_conditional_population(self.shift,self.training,incoming),
                'composition':return_isolate_mix(self.training,incoming),
                'area_gates':[gate.public() for gate in self.area_gates],
                'gate_actions':dict(self.gate_actions),
                'capacity_sensitivity':return_reserve_sensitivity(self.candidates,return_BASE_CAPACITY,()),
                'area_impact':return_availability_impact(self.candidates,return_BASE_CAPACITY)}

    def preview(self, capacity=return_BASE_CAPACITY, unavailable=()):
        scenario = {'capacity':capacity,'unavailable':sorted(set(unavailable))}
        # 闸门裁决绑定进指纹：上游数据更新导致分区改判时，旧试算指纹随之失效，签发前必须重算。
        gate_key = {area: verdict for area, verdict in return_gate_verdict_map(self.area_gates).items()}
        plan = return_build_plan(self.candidates,capacity,scenario['unavailable'],self.gate_actions.items())
        key = return_fingerprint({'source':self.data_key,'scenario':scenario,'area_gates':gate_key})
        return key, plan, scenario

    def document(self, capacity=return_BASE_CAPACITY, unavailable=()):
        key,plan,scenario = self.preview(capacity,unavailable)
        return {'scenario':scenario,'fingerprint':key,'summary':plan.summary(),
                'queue':[return_item.public() for return_item in plan.queue], 'evidence':self.evidence(),
                'area_gates':[gate.public() for gate in self.area_gates]}

    def explain(self, reference):
        source = self.by_reference[reference]
        ticket = next(return_item for return_item in self.candidates if return_item.reference==reference)
        return {**ticket.public(),'record':source.public(),
                'revisions':return_revision_chain(self.source.rows,reference,self.clock.scored),
                'sensitivity':return_local_sensitivity(self.model,self.live_signals[reference]),
                'measurement_bounds':return_measurement_uncertainty(self.model,return_perturbation_paths(source,self.geometry)),
                'importance':return_attribution_breakdown(self.model,self.live_signals[reference]),
                'cutoff_transition':return_cutoff_comparison(self.source.rows,reference,self.clock.calibration_end,self.clock.scored)}

    def rejection_manifest(self):
        return [asdict(return_item) for return_item in self.source.rejected]

    def difference(self, capacity, unavailable):
        before = self.preview()[1]
        after = self.preview(capacity,unavailable)[1]
        return {'before':before.summary(),'after':after.summary(),'changed':return_affected(before,after)}
