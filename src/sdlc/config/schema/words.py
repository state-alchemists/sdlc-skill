"""Default word lists for the naming gate."""

# SPEC: .sdlc/specs/cli-engine/spec.md
# IMPLEMENTS: CLI:REQ-003

DEFAULT_BOOL_PREFIXES = (
    "is", "has", "should", "can", "needs", "was", "are", "does", "will",
)
DEFAULT_BOOL_SUFFIXES = ("enabled", "active", "valid", "ready", "allowed")
DEFAULT_ALLOWED_ACTIONS = (
    "get", "set", "reset", "add", "append", "prepend", "create", "build", "make",
    "remove", "delete", "update", "put", "patch", "fetch", "load", "read", "write",
    "save", "parse", "format", "render", "emit", "print", "log", "check", "validate",
    "verify", "assert", "ensure", "enforce", "find", "search", "lookup", "resolve",
    "detect", "discover", "collect", "extract", "scan", "walk", "count", "compute",
    "calculate", "measure", "map", "filter", "sort", "group", "merge", "split",
    "normalize", "convert", "transform", "encode", "decode", "serialize", "deserialize",
    "run", "execute", "invoke", "call", "dispatch", "handle", "start", "stop", "close",
    "open", "init", "initialize", "register", "unregister", "bind", "connect", "send",
    "receive", "publish", "subscribe", "apply", "promote", "claim", "revert", "install",
    "uninstall", "copy", "move", "sync", "enable", "disable", "toggle", "show", "hide",
    "list", "describe", "explain", "summarize", "report", "notify", "ask", "confirm",
    "approve", "reject", "allow", "deny", "guard", "protect", "strip", "clean", "clear",
    "trim", "fix", "repair", "migrate", "adopt", "tend", "prune", "main", "new", "serve",
    "test", "case", "iter", "to", "from", "insert", "mark", "raise", "warn", "fail",
)
DEFAULT_DENIED_FILE_STEMS = (
    "utils", "util", "helpers", "helper", "misc", "common", "stuff", "temp", "tmp",
)
DEFAULT_DENIED_NAMES = (
    "do_stuff", "doStuff", "process", "handle", "data", "tmp", "temp", "foo", "bar", "baz",
)
DEFAULT_DENIED_CONTRACTIONS = (
    "btn", "chk", "clk", "cnt", "curr", "elem", "itm", "mgr", "msg", "num",
    "obj", "param", "prev", "proc", "resp", "ret", "svc", "tbl", "usr", "val",
)
DEFAULT_ALLOWED_SHORT_NAMES = (
    "i", "j", "k", "n", "x", "y", "z", "e", "f", "p", "r", "w", "id", "ok", "io",
    "os", "db", "fs", "ui", "ip", "fd", "re", "fn", "ctx", "err", "url", "uri",
    "api", "cli", "cmd", "dir", "doc", "env", "git", "key", "log", "map", "max",
    "min", "opt", "out", "raw", "req", "res", "row", "run", "set", "src", "dst",
    "sub", "tag", "utc", "ast", "cfg", "rel", "sha", "ts",
)
