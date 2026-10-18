# 源码证据索引

以下链接固定提交，避免后续代码变化导致讨论错位。简写工作区路径可按此表定位。

| 证据 | 固定版本链接 |
| --- | --- |
| 共同MWIS模型 | [docs/MODEL_AND_PSEUDOCODE.md:7](https://github.com/Mister-Ryder/AAMAS-CIPHEUR-C05/blob/d03e1634832335899a1b91e679cd820b844a720f/docs/MODEL_AND_PSEUDOCODE.md#L7) |
| C05历史最优档案 | [native_v04/backend.cpp:118](https://github.com/Mister-Ryder/AAMAS-CIPHEUR-C05/blob/d03e1634832335899a1b91e679cd820b844a720f/native_v04/backend.cpp#L118) |
| 非负精确交换 | [native_v04/backend.cpp:229](https://github.com/Mister-Ryder/AAMAS-CIPHEUR-C05/blob/d03e1634832335899a1b91e679cd820b844a720f/native_v04/backend.cpp#L229) |
| C05完整状态复制 | [native_v05/backend.cpp:10](https://github.com/Mister-Ryder/AAMAS-CIPHEUR-C05/blob/d03e1634832335899a1b91e679cd820b844a720f/native_v05/backend.cpp#L10) |
| C05 kick固定损失接受 | [native_v05/backend.cpp:85](https://github.com/Mister-Ryder/AAMAS-CIPHEUR-C05/blob/d03e1634832335899a1b91e679cd820b844a720f/native_v05/backend.cpp#L85) |
| kick动作的5%阈值 | [cipheur_v06/actions.py:128](https://github.com/Mister-Ryder/AAMAS-CIPHEUR-C05/blob/d03e1634832335899a1b91e679cd820b844a720f/cipheur_v06/actions.py#L128) |
| AAP规模阈值 | [third_party/CHILS/src/local_search.c:10](https://github.com/Mister-Ryder/AAMAS-CIPHEUR-C05/blob/d03e1634832335899a1b91e679cd820b844a720f/third_party/CHILS/src/local_search.c#L10) |
| AAP两处调用条件 | [third_party/CHILS/src/local_search.c:431](https://github.com/Mister-Ryder/AAMAS-CIPHEUR-C05/blob/d03e1634832335899a1b91e679cd820b844a720f/third_party/CHILS/src/local_search.c#L431) |
| 固定绝对尺度噪声 | [third_party/CHILS/src/local_search.c:248](https://github.com/Mister-Ryder/AAMAS-CIPHEUR-C05/blob/d03e1634832335899a1b91e679cd820b844a720f/third_party/CHILS/src/local_search.c#L248) |
| ILS回滚规则 | [third_party/CHILS/src/local_search.c:539](https://github.com/Mister-Ryder/AAMAS-CIPHEUR-C05/blob/d03e1634832335899a1b91e679cd820b844a720f/third_party/CHILS/src/local_search.c#L539) |
| CHILS d-core较差替换 | [third_party/CHILS/src/chils_internal.c:261](https://github.com/Mister-Ryder/AAMAS-CIPHEUR-C05/blob/d03e1634832335899a1b91e679cd820b844a720f/third_party/CHILS/src/chils_internal.c#L261) |
| CHILS小core无回滚扰动 | [third_party/CHILS/src/chils_internal.c:277](https://github.com/Mister-Ryder/AAMAS-CIPHEUR-C05/blob/d03e1634832335899a1b91e679cd820b844a720f/third_party/CHILS/src/chils_internal.c#L277) |
| C05反馈与奖励 | [cipheur_v06/plan_solver.py:65](https://github.com/Mister-Ryder/AAMAS-CIPHEUR-C05/blob/d03e1634832335899a1b91e679cd820b844a720f/cipheur_v06/plan_solver.py#L65) |

本仓库新增原始证据：

- [SA换入/驱逐与降温](../archive/sa_v2/plain_sa.cpp#L130)
- [SA冻结协议](../archive/sa_v2/preregistration.json)
- [原始完整位置审计](../archive/sa_v2/independent_audit.json)
- [此次最终证书复核](../results/sa_v2/certificate_reaudit.json)
- [CHILS编译回执](../archive/build_receipts/chils_build_receipt.json)
- [C05原生编译回执](../archive/build_receipts/c05_native_build_receipt.json)
- [旧混合SA资源审计](../archive/legacy_resource_audit/README.md)

