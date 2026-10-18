# 旧模拟退火 40 次实验：资源、计时与算法协议审计

本目录只审计 2026-10-08 原批次 `simulated_annealing` 的 8 视图 × 5 随机种子。**这 40 次不作为传统模拟退火基线；新实验汇总、排名和曲线均不得混入这些结果。**其整数解本身通过了独立可行性核查，排除原因是算法协议含额外强化，而非发现解值损坏。

可重算材料：[`build_audit.py`](build_audit.py) 只读取冻结镜像，生成 [`sa_40_positions.csv`](sa_40_positions.csv)（40 条逐次回执与并发量）、[`arm_comparison.csv`](arm_comparison.csv)（仅比较资源/计时，不汇总目标值）、[`audit.json`](audit.json)（原始证据 SHA-256、公式、分布）。从工作区根目录运行 `python experiments/sa_legacy_resource_audit_20261009/build_audit.py` 即可重建。

## 证据与核算方法

- 旧实验注册文件 `experiments/classical_wmis_900s_20261009/preregistration.json:36-85`：8 视图、种子 67/71/73/79/83、SA 40 次、每次 900 秒、单线程、至多 24 个并发位置、每个位置 `RLIMIT_AS=3 GiB`。`preregistration.json:90-97` 说明 NPZ→DIMACS/METIS 是预先冻结的格式转换。
- 实际发射器 `experiments/classical_wmis_900s_20261009/run_cloud_batch.py:45-64,118-164`：104 个不同方法位置统一打乱后由 24 worker 共跑；空闲 worker 从 CPU ID 0–23 取一个 ID；Python 包装进程启动前设 `RLIMIT_AS=3 GiB`，原生子进程继承；线程环境变量设为 1。源代码中 `24 workers` 不是 `24 个 SA 同时运行`。
- 实际作业时间戳来自 `experiments/classical_wmis_900s_20261009/local_mirror_900s/batch_progress.json` 的 96 个 completed 和 8 个 failed 条目。按半开区间 `I_i=[started_at_utc,finished_at_utc)` 还原活动数。每次位置的平均总并发为 `Σ_j |I_i∩I_j|/|I_i|`；同臂平均并发仅对同方法 `j` 求和；满 24 并发比例为 `|{t∈I_i:N_all(t)=24}|/|I_i|`。由启动时间戳计算的并发含包装进程启动/收尾，不等同搜索内部每毫秒的活跃 CPU 数。
- 旧 SA 原始回执是 `experiments/classical_wmis_900s_20261009/local_mirror_900s/results/simulated_annealing/*.json`。`build_audit.py` 检查 40/40 状态、种子/视图覆盖、协议哈希、单 CPU 亲和、原生退出码、原生/包装解值相等。独立审计 `experiments/classical_wmis_900s_20261009/audit_classical_900s.py:202-215` 从源 NPZ 重算独立集冲突和权重；其冻结输出 `experiments/classical_wmis_900s_20261009/analysis/classical_900s_independent_audit.json` 记录 SA 40/40 有效、8 个原图与转换图完全等价。此处的“有效”仅指证书，不表示是有效的普通 SA 算法对照。
- C05 与 CHILS 的 160 个原始结果来自 `研究二-正式方法探索版本/v0.6.0/experiments/c05_900s_codex_20261009/local_mirror_900s/results/{codex,knn,linucb}` 和同镜像 `chils_p4/results`。按每份回执的开始/结束时间用同一半开区间公式复算并发。C05 云环境样本在同镜像 `evidence/environment_midrun_2.json`；经典批次云环境回执在旧镜像 `environment_receipt.json`。

## 40 条旧 SA 的实测分布

| 指标 | 最小 | 中位 | 最大 | 40 次均值 |
|---|---:|---:|---:|---:|
| 每次包装内 wall 秒 | 898.537 | 898.565 | 898.600 | 898.565 |
| 每次 CPU 秒 | 896.960 | 897.725 | 898.414 | 897.756 |
| CPU 秒 / wall 秒 | 0.998202 | 0.999050 | 0.999862 | 0.999100 |
| 原生 `--seconds` | 898.476 | 898.486 | 898.490 | 898.485 |
| 原生加载前 `--offset-seconds` | 0.0102 | 0.0144 | 0.0241 | 0.0149 |
| 原生子进程 `ru_maxrss`，MiB | 15.352 | 15.516 | 21.535 | 16.454 |
| 同批全部方法的平均在场位置数 | 21.250 | 23.933 | 23.961 | 23.387 |
| 同批 SA 的平均在场位置数 | 7.000 | 10.778 | 12.011 | 10.361 |
| 同批总数恰好 24 的时间比例 | 0.217 | 0.944 | 0.972 | 0.763 |

40/40 回执 `status=ok`、`native_threads=1`、单 CPU ID 亲和，9 次重启 30 条、10 次重启 10 条。40 条原生代码、二进制、包装器及协议哈希分别各只有一种值；逐条和 SHA-256 清单在 CSV/JSON。总批次最多同时 24 个位置；**SA 同臂实际最多 13 个**，并非 24 个。原始批次云配额 `cpu.max=2400000 100000`，即 24 个 CPU 配额，内存 `memory.max=77309411328`（72 GiB），可用 CPU ID 集 0–255，宿主报告 AMD EPYC 9754。Linux ID 亲和可证，每个 ID 是否对应不同物理核心、频率/NUMA/缓存与单次节流日志不在回执中，不能从注册措辞代替实测。

## 与 C05/CHILS 的资源对照

| 实验臂 | 条数 | wall 均值，秒 | CPU 均值，秒 | 同臂最大并发 | 全方法平均并发 | 每次单 CPU ID |
|---|---:|---:|---:|---:|---:|---:|
| 旧 SA（已排除） | 40 | 898.565 | 897.756 | 13 | 23.387 | 40/40 |
| 同批 GRASP | 40 | 898.573 | 897.714 | 15 | 23.452 | 40/40 |
| 同批 StableSolver LNS | 8 | 895.841 | 877.058 | 4 | 23.390 | 8/8 |
| C05-Codex | 40 | 900.040 | 898.041 | 6 | 21.497 | 40/40 |
| C05-KNN | 40 | 900.013 | 897.779 | 6 | 22.544 | 40/40 |
| C05-LinUCB | 40 | 900.013 | 897.933 | 6 | 22.544 | 40/40 |
| CHILS-p4-custom | 40 | 900.011 | 899.585 | 6 | 22.279 | 40/40 |

两批同属云 24 CPU 配额、72 GiB 内存上限；C05 中途样本证据记录 `cgroup_cpu_max=2400000 100000`、`cgroup_memory_max_bytes=77309411328`。旧 SA 的同臂并发 13 与 C05 各臂 6 **确实不同**；但两批整体都达到 24 个在场位置，SA 每次平均总并发 23.387，而 C05 各臂 21.497–22.544。旧 SA 的每次 CPU 秒与 C05 KNN/LinUCB 接近；现有回执**不能证明旧 SA 每个位置取得超过 1 个 CPU 的额外资源**，也不能证明微架构执行环境完全一样。C05-Codex 使用云外 LLM 推理，其外部计算不计在本地 CPU 秒内；旧 SA C++ 路径无 LLM/GPU 调用。没有 GPU 使用率和整机其他租户的历史遥测，勿扩大这一断言。

同一旧批次的 **GRASP 同臂最大 15、时间加权均值 10.104**，也超过 C05 各臂最大 6；这是应在主比较中明确标注的资源配置差异。若以每种方法最多 6 个并发位置作为统一协议，GRASP 应重新按 6 worker 测 40 次。旧 LNS 最大 4、GWMIN 最大 2，未超过 6，但原始批次各只有 8 次，重复数问题应单独处理。上表中的同批 GWMIN 按自然停止计算，平均仅约 1.823 秒，不能当作耗满 900 秒的随机搜索。

旧批次 `run_classical.py:124-131` 为包装进程设置单 CPU 亲和，原生子进程继承。`run_classical.py:207-210` 的 `cpu_seconds` 是 Python 包装进程计时加 **原生子进程** `RUSAGE_CHILDREN` 的 user+system；`peak_rss_bytes` 则只来自子进程 `RUSAGE_CHILDREN.ru_maxrss`，**不含 Python 包装进程**，也不是同一作业父子峰值 RSS 之和。`run_cloud_batch.py:45-49,157-161` 的 `RLIMIT_AS` 是每个进程继承的**虚拟地址空间**上限，不是父子合计 RSS 3 GiB 上限。C05 40 条每臂结果没有对应的逐位置峰值 RSS 字段，也没有已登记的同等每进程 `RLIMIT_AS`，因此不能定量声称两边内存完全相同或旧 SA 在内存上受优待。

## 900 秒计时边界

旧 SA `run_classical.py:149-184` 在 Python 包装进程启动、代码/二进制/协议哈希及 CPU 亲和设置之后启钟；**计入** NPZ 与 DIMACS 输入哈希、原生读取 DIMACS、原生搜索、原生输出读取及对源 NPZ 的整数可行性复核；扣除约 1.5 秒给输出和复核。原生 `classical_mwis.cpp:401-409` 在自己的限时内加载 DIMACS。**预先**由 NPZ 转换为 DIMACS 的步骤不计入每次 900 秒；进程创建和最终 JSON 落盘也在外。注册文件 `preregistration.json:71,90-97` 显式声明此边界。

C05 KNN/LinUCB 的 `run_c05_controls_900s.py:82-95` 在进入 `solve` 前哈希源 NPZ；`cipheur_v06/plan_solver.py:26-31` 在 `solve` 内启 900 秒计时后加载原始 NPZ。C05 后处理/持久化边界与旧 SA 也不同。故共同的“900 秒”是相近但不完全相同的测量范围。旧 SA 的预转换图是搜索前已备好；两种输入解析、哈希和初始化耗时的净方向不能从总 wall/CPU 秒直接量化，不宜据此断言旧 SA 单次获得了多少额外搜索时间。C05-Codex 的外部模型等待和异步原生搜索属于另一执行路径。

## 旧 SA 的算法强化与失效判定

旧 `classical_mwis.cpp:319-353` 并非可直接命名为“普通/经典 SA”的最小实现：

1. `construct(s,1,1.0)` 以按 `log(weight)-log(1+degree)` 排序的确定性贪心独立集起步（构造逻辑 `:240-273`）。
2. 接受插入后调用 `insert_evict_and_repair`（`:196-218`），先驱逐冲突点，再按 `weight/sqrt(1+degree)` 分数（`:89-93`）对冲突点邻域候选进行贪心补全；候选可达所插入点的二跳邻域。
3. 在固定搜索时间内人为划分 10 个冷却周期，并在每个新周期从全局最优解重启（`:331-344`）。
4. Metropolis 概率使用补全前的 `weight[v]-blocker_weight[v]`（`:348-350`），实际执行的是驱逐并贪心补全后的状态；接受测试的 Δ 不等于执行后解值 Δ。

这些选择共同形成“SA + 加权贪心初值 + 局部贪心修复 + 精英重启”的混合方法。基于用户对传统基线的要求，旧 SA 40 次作为**普通 SA 对照无效**。如果保留，只能作为带上述组件、协议注明的历史探索档案；不得在替换 SA 的 40 次汇总中复用其值或轨迹。

## 仍未知的项目

- 每个 CPU ID 的实时物理核心映射、CPU 频率、NUMA/缓存干扰、位置级 cgroup 节流、其他进程负载未保存在这批位置回执中。
- 旧 SA 包装进程自身及包装+原生同时存在时的整条作业 RSS 峰值没有逐位置记录；只知道原生子进程的 `ru_maxrss` 和两个进程分别继承的虚拟地址空间限制。
- C05 的每位置 RSS 峰值及同等 `RLIMIT_AS` 不可从结果回执重建；云外 Codex 模型侧的实际计算量不可由服务器 CPU 秒重建。
- 已保存的时间戳足以还原**同时在场**的作业数，不足以还原每个位置实时 CPU 利用率或因内存/存储争用造成的性能损失。
