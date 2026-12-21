def ensure_trace(env):
    for name in ("TraceOpKind", "TraceOpTool", "TraceOpZ",
                 "TraceOpDrawer", "TraceOpSlot", "TraceOpMethod"):
        env.setdefault(name, [0] * 33)
    for name in ("TraceMainMode", "TraceOpCount", "TraceOpIndex",
                 "TraceOpStatus", "TraceRow"):
        env.setdefault(name, 0)
    return env
