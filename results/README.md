# 结果

每次运行的结论和证据摘要，按阶段分目录。原始逐帧数据和调用模拟器的脚本不进仓库。

- `phase0/`：15 条密封预测（`predictions.md`）、揭晓（`reveal.md`）、汇总数据（`reveal_summary.json`）。
- `phase1/`：阶段报告（`report.md`）；三条契约各自的对拍统计（`<契约名>/summary.json`）；
  盲测的预测（`blind_predictions.md`）和揭晓（`blind_reveal.md`）。
- `m1/`：[历史细改与跨事件调时](m1/report.md)。已知答案对照，含未兑现的局部提前。
- `m2/`：[历史覆盖和跨冲刺调时](m2/report.md)。分开报告提交说明、章时标注和单房/双房模拟移植。
- `phase2/`：[状态窗口的求解与回放](phase2/report.md)。含局部耗时、零命中迁移、跨房误判和扩域复测。
- `intent/`：[1A 连续三房的验证后交接稿](intent/report.md)。含早出但失配、机关相位与保速恢复时刻。
- `calibration/`：[拉链块时序与跨房判卷校准](calibration/report.md)。已知机关正例、20 项交叉对照和双房回放。
- `parent_first/`：[7A 只读改前稿的五房试验](parent_first/report.md)。含零收益排序、历史差分与揭晓后的条件推导。
