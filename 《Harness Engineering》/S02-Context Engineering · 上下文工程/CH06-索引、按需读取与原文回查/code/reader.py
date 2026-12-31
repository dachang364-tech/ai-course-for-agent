"""固定快照上的只读查询。"""
import ast
from dataclasses import dataclass
from hashlib import sha256
from types import MappingProxyType


@dataclass(frozen=True)
class Symbol:
    path: str
    name: str
    kind: str
    start: int
    end: int | None


class CodeIndexer:
    def __init__(self, files):
        self.paths = sorted(files)
        self.symbols = []
        self.errors = {}
        for path in self.paths:
            try:
                tree = ast.parse(files[path], filename=path)
            except (SyntaxError, ValueError) as exc:
                self.errors[path] = str(exc)
                continue
            self.collect(path, tree)

    def collect(self, path, parent):
        for node in ast.iter_child_nodes(parent):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                if isinstance(node, ast.ClassDef):
                    kind = "class"
                elif isinstance(parent, ast.ClassDef):
                    kind = "method"
                else:
                    kind = "function"
                self.symbols.append(Symbol(path, node.name, kind,
                                           node.lineno, node.end_lineno))
            self.collect(path, node)

    def find(self, name=None, path=None, line=None):
        return [s for s in self.symbols
                if (path is None or path == s.path)
                and (name is None or name == s.name)
                and (line is None or s.start <= line <= (s.end or s.start))]


def read_file(files, path, start_line, end_line):
    if path not in files:
        raise KeyError("UNKNOWN_PATH")
    lines = files[path].splitlines(keepends=True)
    if (type(start_line) is not int or type(end_line) is not int
            or not 1 <= start_line <= end_line <= len(lines)):
        raise ValueError("RANGE")
    return b"".join(lines[start_line - 1:end_line])


def merge_ranges(ranges):
    merged = []
    for start, end in sorted(ranges):
        if merged and start <= merged[-1][1] + 1:
            first, last = merged[-1]
            merged[-1] = (first, max(last, end))
        else:
            merged.append((start, end))
    return merged


@dataclass(frozen=True)
class Ref:
    snapshot: str
    path: str
    digest: str
    start: int
    end: int


class Snapshot:
    def __init__(self, label, files):
        self.label = label
        self.files = MappingProxyType(dict(files))

    def cite(self, path, start, end):
        read_file(self.files, path, start, end)
        digest = sha256(self.files[path]).hexdigest()
        return Ref(self.label, path, digest, start, end)

    def resolve(self, ref):
        if ref.path not in self.files:
            raise KeyError("UNKNOWN_PATH")
        digest = sha256(self.files[ref.path]).hexdigest()
        if self.label != ref.snapshot or digest != ref.digest:
            raise ValueError("STALE")
        return read_file(self.files, ref.path, ref.start, ref.end)
