# 退火性能提升：分析与探索

供专家讨论的补充代码与证据仓库。对应问题是：在 CP-SCALE-AU-L002 上，简化模拟退火为何稳定超过 CHILS-p4-custom 和 CIPHEUR C05，能否以较小改动复用这一机制？

**状态：历史实验的分析探索。SA 仍未恢复为正式论文基线；本仓库未实现新的退火混合算法，未运行新的求解实验。**

## 先读什么

1. [专家讨论说明](docs/EXPERT_DISCUSSION.md)：事实、机制候选、接入位置和拟议消融。
2. [结果摘要](results/sa_v2/summary.json)与[逐视图表](results/sa_v2/by_view.csv)：40 个运行的配对重算。
3. [材料与复现说明](docs/REPRODUCIBILITY.md)：原始证据、固定上游版本、审计范围和重算命令。
4. [CHILS 数据与预算背景](docs/CHILS_BENCHMARK_CONTEXT.md)：论文事实与本研究推断。
5. [已有仓库索引](docs/REPOSITORY_MAP.md)：配合原代码仓库核查，避免重复上传。

## 当前确认的现象

| 方法 | 平均接触秒 | SA v2 相对提升 |
| --- | ---: | ---: |
| Archived SA v2 | 1,146,909.05011125 | — |
| C05（原 codex 900 秒批次） | 1,138,760.36872255 | +0.7156% |
| CHILS-p4-custom | 1,134,942.785685025 | +1.0543% |

同一 graph/seed 索引下，SA 对 C05、CHILS、KNN、LinUCB 均为 40/40 胜；八个视图各自都有 min(SA)>max(C05/CHILS)。八个视图共享同一接触来源，不能解释为八个独立数据集。相同 seed 仅用于配对位置，不代表不同算法使用相同随机流。

![历史搜索过程](results/sa_v2/archived_sa_progress.png)

## 本仓库新增的内容

- `archive/sa_v2/`：原始 SA C++、运行和审计脚本、冻结协议、40 份结果、40 份原生输出、40 条完整改进轨迹；原样保留。
- `archive/c05_incumbents/`：原 C05 回执中未单独发布的逐运行 incumbent 投影，仅包含重算必需字段及原回执哈希，不含模型请求、响应或接入信息。
- `archive/legacy_resource_audit/`：旧混合 SA 的资源审计补充；旧算法源码引用已有 Git 历史。
- `scripts/`：可移植重算、图结构统计及证书/轨迹复核脚本。
- `results/`：本次分析输出；`provenance/`：原始材料来源与完整性清单。

原 C05、CHILS、旧混合 SA、原始 NPZ 与完全相同的格式转换代码由 [references.lock.json](references.lock.json) 固定引用，不重复管理。依赖库为私有时，专家需要相应访问权。

## 快速复现分析

需要 Python 3.10+、Git，以及 `requirements.txt` 中的依赖。先取得已有仓库的固定分支：

```bash
git clone --branch non-llm-controls https://github.com/Mister-Ryder/AAMAS-CIPHEUR-C05.git dependencies/c05-controls
git -C dependencies/c05-controls checkout --detach 2ac87a0aa93904e0c8e9dc8e2193ec16718be7fb
python -m pip install -r requirements.txt
python scripts/verify_manifest.py
python scripts/analyze_archived_sa.py --controls-repo dependencies/c05-controls
python scripts/plot_archived_progress.py
python scripts/audit_archived_sa.py --controls-repo dependencies/c05-controls
python scripts/analyze_graph_structure.py --graphs-dir dependencies/c05-controls/data/CP-SCALE-AU-L002 --output-dir results/graph_structure
```

归档重算和证书审计通过 `git show <固定commit>:<路径>` 读取上游数据，不切换或修改已有工作区。图结构程序读取指定目录并记录输入哈希；上面的 checkout 只作用于新克隆的依赖目录。以上命令重算历史数据，不启动新的 900 秒实验。原 SA 运行脚本为 Linux 专用历史材料；其完整运行条件另见复现说明。

## 结论边界

退火接受、连续保留暂降状态、低成本邻域吞吐、CHILS 参数/规模阈值、权重尺度与预算都有可能影响排名。当前没有同邻域温度消融，也没有完成跨来源 SA 验证，不能将全部差距归因于退火，更不能归因于 LLM。完整 CHILS 和 C05 已有允许恶化的机制。

本仓库没有向任何专家发送消息或授予访问权；材料整理日期为 2026-10-18。

