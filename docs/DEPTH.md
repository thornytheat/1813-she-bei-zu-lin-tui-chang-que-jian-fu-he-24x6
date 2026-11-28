# 深度登记 · AI/ML

## 功能模块

| 模块 ID | 职责 | 算法与约束 | 核心实现 | 独立测试 |
| --- | --- | --- | --- | --- |
| M1 | return_manifest · 单据规范校验、同版冲突隔离和来源对账 | 退场清点单 | `src/returnrental/return_manifest/service.py` | `tests/test_return_manifest.py` |
| M2 | renter_events · 按收件与标签成熟时点分别回放三套时间窗 | 退场清点单 | `src/returnrental/renter_events/service.py` | `tests/test_renter_events.py` |
| M3 | accessory_signals · 按工艺派生指标、锁定训练窗口尺度和异常边界 | 退场清点单 | `src/returnrental/accessory_signals/service.py` | `tests/test_accessory_signals.py` |
| M4 | shortage_isotonic · 训练主模型、逐单推断并留存可追溯参数 | 退场清点单 | `src/returnrental/shortage_isotonic/service.py` | `tests/test_shortage_isotonic.py` |
| M5 | return_audit · 使用独立校准与留出窗，报告区间覆盖和历史基线 | 退场清点单 | `src/returnrental/return_audit/service.py` | `tests/test_return_audit.py` |
| M6 | yard_mix · 按历史分桶和工位构成报告分布变化，并按分区漂移闸门裁决各分区能否自动排班 | 退场清点单 | `src/returnrental/yard_mix/service.py` | `tests/test_yard_mix.py`、`tests/test_area_drift_gates.py` |
| M7 | recount_dispatch · 按多条状态约束和可用容量形成处置单 | 退场清点单 | `src/returnrental/recount_dispatch/service.py` | `tests/test_recount_dispatch.py` |
| M8 | return_evidence · 原子签发、并发拦截和 CSV 守恒导出 | 退场清点单 | `src/returnrental/return_evidence/service.py` | `tests/test_return_evidence.py` |

## 陷阱登记

| TRAP | 输入情况 | 设计 | 实现 | 测试锚点 |
| --- | --- | --- | --- | --- |
| TRAP-14 | 同修订版本冲突 | 显式边界验证与可定位回执 | `src/returnrental/return_manifest/service.py` | `tests/test_return_manifest.py::test_revision_collision_quarantines_both` |
| TRAP-19 | 异常证据优先于容量条件 | 显式边界验证与可定位回执 | `src/returnrental/recount_dispatch/service.py` | `tests/test_recount_dispatch.py::test_rule_order_is_explicit_when_failures_overlap` |
| TRAP-23 | 迟到记录只有收件后才可见 | 显式边界验证与可定位回执 | `src/returnrental/renter_events/service.py` | `tests/test_renter_events.py::test_event_and_receipt_must_both_be_visible` |
| TRAP-24 | 分配总量与剩余容量守恒 | 显式边界验证与可定位回执 | `src/returnrental/recount_dispatch/service.py` | `tests/test_recount_dispatch.py::test_default_reservation_reconciles` |
| TRAP-32 | 恒定观测列稳健缩放 | 显式边界验证与可定位回执 | `src/returnrental/accessory_signals/service.py` | `tests/test_accessory_signals.py::test_zero_spread_is_well_defined` |
| TRAP-42 | 未来修订隔离 | 显式边界验证与可定位回执 | `src/returnrental/renter_events/service.py` | `tests/test_renter_events.py::test_future_correction_cannot_reach_training` |
| TRAP-43 | 空正例平均精确率 | 显式边界验证与可定位回执 | `src/returnrental/return_audit/service.py` | `tests/test_return_audit.py::test_class_prior_never_explodes` |
| TRAP-44 | 分布外警戒转人工 | 显式边界验证与可定位回执 | `src/returnrental/accessory_signals/service.py` | `tests/test_accessory_signals.py::test_ood_can_veto_a_high_point_forecast` |
| TRAP-53 | 逐笔与批量推断一致 | 显式边界验证与可定位回执 | `src/returnrental/shortage_isotonic/service.py` | `tests/test_shortage_isotonic.py::test_batch_and_singleton_agree` |
| TRAP-54 | 上游变化更新预览指纹 | 显式边界验证与可定位回执 | `src/returnrental/return_evidence/service.py` | `tests/test_return_evidence.py::test_changed_input_rejects_old_preview` |
| TRAP-61 | 全仓漂移只来自分区占比变化时误停班 | 区内条件 PSI 分区分算，占比变化不越线则照常自动排班 | `src/returnrental/yard_mix/service.py` | `tests/test_area_drift_gates.py::test_global_drift_from_mix_only_keeps_auto_schedule` |
| TRAP-62 | 小分区单子少时 PSI 虚高误停班 | 证据充分性门槛（两侧样本下限）+ 多列/强信号佐证，不足则转人工不占分钟 | `src/returnrental/yard_mix/service.py` | `tests/test_area_drift_gates.py::test_sparse_evidence_never_stops_on_drift_alone` |
| TRAP-63 | 全仓平稳但单区漂移却连带停整批 | 只对证实漂移的分区暂停自动排班，其余分区照常 | `src/returnrental/recount_dispatch/service.py` | `tests/test_area_drift_gates.py::test_stable_global_but_confirmed_area_drift_holds_only_that_area` |
| TRAP-64 | 上游改判后旧试算仍被签发 | 闸门裁决纳入预览指纹，改判即失效，签发前须重算 | `src/returnrental/workflow.py` | `tests/test_area_drift_gates.py::test_gate_redecision_invalidates_preview_fingerprint` |

## 对账与不变量规则

- 清点班组分钟 = 已预留量 + 剩余量。
- 缺可比历史转人工（`AREA_NO_COMPARABLE`）与证实漂移暂停（`AREA_DRIFT_HOLD`）均预留 0 分钟，不计入已预留量。
- 分区漂移闸门按区内条件 PSI 分算：仅占比变化不越线照常排班；证据不足不据漂移停班；只暂停证实漂移的分区。
- 预览绑定输入数据、建模结果、容量参数和分区闸门裁决。签发凭当前版本比较并返回可回放快照。
- 原始交付数量等于接收笔数和隔离笔数之和。
