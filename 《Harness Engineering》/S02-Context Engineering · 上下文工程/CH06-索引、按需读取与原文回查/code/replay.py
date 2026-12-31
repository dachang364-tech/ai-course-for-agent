"""6.4 的固定响应和只读控制器。"""

actions = [
    {
        "name": "read_file",
        "path": "weather.py",
        "start": 42,
        "end": 42
    },
    {
        "name": "read_file",
        "path": "weather.py",
        "start": 40,
        "end": 43
    },
    {
        "name": "search_code",
        "keyword": "tools",
        "scope": "weather.py"
    },
    {
        "name": "read_file",
        "path": "weather.py",
        "start": 27,
        "end": 29
    },
    {
        "name": "search_code",
        "keyword": "extra_tool",
        "scope": "entry_scripts"
    },
    {
        "name": "read_file",
        "path": "01_window.py",
        "start": 6,
        "end": 11
    }
]


def read_segment(lines, seen, path, start, end, limit):

    # 1. 文件必须属于当前只读快照
    if path not in lines:
        raise ValueError("文件不在允许读取的范围内")

    content = lines[path]

    # 2. 行号从 1 开始，包含结束行
    if (type(start) is not int or type(end) is not int
            or not 1 <= start <= end <= len(content)):
        raise ValueError("读取区间无效")

    # 3. 本次希望读取的全部位置
    requested = {
        (path, n)
        for n in range(start, end + 1)
    }

    # 4. 找出之前没有保留过的位置
    added = requested - seen

    # 5. 计算已使用的空间
    used = sum(
        len(lines[p][n - 1])
        for p, n in seen
    )

    # 6. 计算本次真正增加的空间
    extra = sum(
        len(lines[p][n - 1])
        for p, n in added
    )

    # 7. 超出预算时，保留原有状态
    if used + extra > limit:
        return {
            "status": "BUDGET_EXCEEDED",
            "required": extra,
            "remaining": limit - used
        }

    # 8. 通过检查后，更新已读位置
    seen.update(added)

    # 9. 返回请求区间的完整原文
    data = b"".join(content[start - 1:end])

    return {
        "status": "OK",
        "text": data.decode("utf-8"),
        "returned_bytes": len(data),
        "added_bytes": extra,
        "used_bytes": used + extra
    }


def search_code(lines, keyword, scope):

    if scope == "entry_scripts":
        paths = [
            path for path in lines
            if path[:2].isdigit()
            and path.endswith(".py")
        ]
    elif scope in lines:
        paths = [scope]
    else:
        raise ValueError("搜索范围无效")

    matches = []

    for path in paths:
        for number, data in enumerate(lines[path], 1):

            if keyword in data.decode("utf-8"):
                matches.append((path, number))

    return matches


def investigate(lines, actions, limit, max_steps=8):

    seen = set()
    observations = []

    for step, action in enumerate(actions, 1):

        # 限制调查操作次数
        if step > max_steps:
            return "STEP_LIMIT", observations, seen

        name = action["name"]

        if name == "search_code":

            matches = search_code(
                lines,
                action["keyword"],
                action["scope"]
            )

            result = {
                "status": "OK",
                "matches": matches
            }

        elif name == "read_file":

            result = read_segment(
                lines,
                seen,
                action["path"],
                action["start"],
                action["end"],
                limit
            )

        else:
            raise ValueError("未知工具")

        # 保存本轮操作和结果
        observations.append({
            "step": step,
            "action": action,
            "result": result
        })

        # 当前演示采用整段拒绝后停止的策略
        if result["status"] == "BUDGET_EXCEEDED":
            return "BUDGET_EXCEEDED", observations, seen

    return "REPLAY_FINISHED", observations, seen
