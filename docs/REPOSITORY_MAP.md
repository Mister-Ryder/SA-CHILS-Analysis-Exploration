# 已有仓库与补充材料地图

本仓库仅新增尚未管理的分析代码与证据。固定版本见 [references.lock.json](../references.lock.json)。

| 材料 | 原位置与固定版本 | 本仓库处理 |
| --- | --- | --- |
| C05与CHILS实际900秒对照、8个NPZ、经典方法和轨迹 | [C05 controls@2ac87a0](https://github.com/Mister-Ryder/AAMAS-CIPHEUR-C05/tree/2ac87a0aa93904e0c8e9dc8e2193ec16718be7fb/) | 直接读Git对象，未复制源码或输入 |
| C05模型、LLM控制、原生内核 | [C05 main@d03e163](https://github.com/Mister-Ryder/AAMAS-CIPHEUR-C05/tree/d03e1634832335899a1b91e679cd820b844a720f) | 仅固定链接 |
| 旧混合SA及方法纠正 | [历史提交@0591175](https://github.com/Mister-Ryder/AAMAS-CIPHEUR-C05/tree/0591175e85de7af90b22f564ced3a2da2fc4428e/experiments/900s-20261009/classical_wmis) | 不重复上传源码 |
| 原NPZ转换程序 | [controls转换程序](https://github.com/Mister-Ryder/AAMAS-CIPHEUR-C05/tree/2ac87a0aa93904e0c8e9dc8e2193ec16718be7fb/experiments/900s-20261009/classical_baselines/methods/convert_npz_to_metis.py) | 原字节SHA与SA注册完全相同，仅引用 |
| 既有消融与L003扩展 | [消融证据固定版本](https://github.com/Mister-Ryder/AAMAS-CIPHEUR-C05/tree/324d6779b2c29c78f0433a41c2f08e34e691747f/releases/cipheur-ablation-v1-20261009/evidence) | 后续跨源试验可复用，本轮未跑 |
| 独立CHILS复现包 | [AAMAS-CHILS-Paper2-CIPHEUR](https://github.com/Mister-Ryder/AAMAS-CHILS-Paper2-CIPHEUR/tree/a8c9a7a9a10fad13145f6f998ad45604f9cd8fef) | 关联背景，非本轮主要对照框架 |
| JointRecovery BARR | [AAMAS-JointRecovery-BARR](https://github.com/Mister-Ryder/AAMAS-JointRecovery-BARR/tree/f5994278886117c8ad911319698801a0ed9037b5) | 关联研究，本轮不依赖 |
| 纯SA v2、40最终证书和完整轨迹 | [archive/sa_v2](../archive/sa_v2) | 新补充 |
| 原C05逐运行incumbent字段投影 | [archive/c05_incumbents](../archive/c05_incumbents) | 新补充；原全回执不复制 |
| 当前分析与专家讨论 | [scripts](../scripts)、[结果](../results)、[讨论](EXPERT_DISCUSSION.md) | 新增 |

已有私有仓库的访问权需由仓库所有者授予专家。本次没有添加协作者，也没有发送讨论邀请。

## 原始字节与许可

归档SA文件保留原始字节，哈希由导入清单和完整性清单核验。已有第三方CHILS及相关实现的许可和署名随原仓库管理；本仓库通过版本引用使用，没有重新授权或改变其许可。新仓库为私有研究材料，未声明新的公开许可。
