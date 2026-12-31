from core import summary, check

from copy import deepcopy
# 每次恢复同一基线，避免第一个错误掩盖第二个
for case in ("正常", "遗漏", "漂移", "过期"):
    item = deepcopy(summary)
    if case == "遗漏":
        item.constraints.clear()
    if case == "漂移":
        h = item.hypotheses.pop()
        item.facts.append(dict(source=h["source"], snapshot="v1",
                               content="已确认工具注册名称错误"))
    errors = check(item, "v2" if case == "过期" else "v1")
    print(case, errors)
    assert errors == ([] if case == "正常" else [case])
