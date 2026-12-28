"""调换两行顺序，代码还能正确提取城市和日期吗？"""
import guard
import re

samples = ["查询城市：成都、北京\n查询日期：明天",
           "用户希望查询成都和北京明天的天气。",
           "查询日期：明天\n查询城市：成都、北京"]
rows = []
for text in samples:
    lines = text.splitlines()
    try:
        # 故意依赖行号，保留失败结果以便对照。
        pair = (lines[0].split("：", 1)[1].split("、"), lines[1].split("：", 1)[1])
    except IndexError:
        pair = None
    match = re.search(r"查询城市[：:]([^\n]+)", text)
    cities = match.group(1).strip().split("、") if match else None
    rows.append((pair, cities))
    print(text, "→ 按行号", pair, "按标签找城市", cities)
assert rows == [((["成都", "北京"], "明天"), ["成都", "北京"]), (None, None),
                ((["明天"], "成都、北京"), ["成都", "北京"])]
print("通过 · 第三份没有抛异常，却把日期读成了城市。")
