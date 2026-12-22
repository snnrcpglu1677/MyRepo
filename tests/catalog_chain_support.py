"""Reusable source-execution fixtures for the catalog chain simulation."""
import inspect
import re
from pathlib import Path
from types import SimpleNamespace

import test_die_keeping_integrated_planner as die_keeping
import test_die_loading_clearance_v2 as die_loading
import test_die_loading_order as die_order
import test_punch_loading_v8 as punch_loading
import test_punchchanger_v16_rotation as punch_changer
import test_state_machine_v4 as state_machine
import test_v21_rotation_planner as support

ROOT = Path(__file__).resolve().parents[1]


def build_die_changer_runner():
    source = (ROOT / "DieChanger.txt").read_text()
    compiler = inspect.getsource(support.compile_st_subset)
    compiler = compiler.replace(
        'if s in ("END_IF;", "END_FOR;"):',
        'if s in ("END_IF;", "END_FOR;", "END_WHILE;"):',
    ).replace(
        'expected = "if" if s == "END_IF;" else "for"',
        'expected = {"END_IF;": "if", "END_FOR;": "for", "END_WHILE;": "while"}[s]',
    ).replace(
        'elif s.startswith("FOR "):',
        'elif s.startswith("WHILE "):\n'
        '            result = "while " + expression(s[6:-3]) + ":"\n'
        '            control.append(["while"])\n'
        '        elif s.startswith("FOR "):',
    )
    namespace = {"re": re, "expression": support.expression}
    exec(compiler, namespace)
    body = source[source.index("(* Abort clears"):]
    body = re.sub(r"\(\*.*?\*\)|//[^\n]*", "", body, flags=re.S)
    scope = {
        "ABS": abs, "MIN": min, "MAX": max, "LEN": len,
        "MID": lambda value, n, start: value[start - 1:start - 1 + n],
        "STRING_TO_REAL": float, "REAL_TO_STRING": str,
        "STRING_TO_INT": int, "INT_TO_STRING": str,
        "CONCAT": lambda left, right: left + right,
        "PPackageState": SimpleNamespace(INVALID=0, PARTIAL_CHANGE=1),
        "PNextActionHint": SimpleNamespace(INVALID_ABORT=0, NO_ACTION=1, ACTION_REQUIRED=2),
        "PIndexStatus": SimpleNamespace(SAME=0, DIFF=1),
    }
    exec(namespace["compile_st_subset"](body), scope)
    return scope["preflight"], source


RUN_DIE_CHANGER, DIE_CHANGER_SOURCE = build_die_changer_runner()


def parse_value(value):
    value = value.strip().strip("()")
    if value.upper() in ("TRUE", "FALSE"):
        return value.upper() == "TRUE"
    if value.startswith("'"):
        return value[1:-1]
    return float(value) if any(char in value for char in ".eE") else int(value)


def die_changer_fixture():
    env = {"Trigger": True, "Unload": False, "Abbort": False}
    declarations = re.findall(
        r"^\s*(\w+)\s*:\s*ARRAY\s*\[\s*1\.\.(\d+)"
        r"(?:\s*,\s*1\.\.(\d+))?\s*\]\s+OF\s+([\w]+)",
        DIE_CHANGER_SOURCE, re.M | re.I,
    )
    for name, rows, columns, type_name in declarations:
        upper = type_name.upper()
        default = "" if upper.startswith("STRING") else False if upper == "BOOL" else 0
        env[name] = (
            support.Matrix(int(rows), int(columns), default)
            if columns else [default] * (int(rows) + 1)
        )
    declarations = re.findall(
        r"^\s*(\w+)\s*:\s*(BOOL|INT|REAL|LREAL|STRING(?:\(\d+\))?)"
        r"\s*(?::=\s*([^;]+))?;", DIE_CHANGER_SOURCE, re.M | re.I,
    )
    for name, type_name, initializer in declarations:
        upper = type_name.upper()
        default = False if upper == "BOOL" else "" if upper.startswith("STRING") else 0
        env.setdefault(name, parse_value(initializer) if initializer else default)
    env["DDrawerName"] = [""] * 21
    env["DieLength"] = support.Matrix(20, 15, 0.0)
    env["DiePosition"] = support.Matrix(20, 15, 0.0)
    env["DieUsed"] = support.Matrix(20, 15, False)
    env["DPunchDrawerNo"], env["DPunchIndex"] = [0] * 21, [0] * 21
    for name in (
        "DFields", "DFields_Old", "Retain_UnloadDieList", "Retain_ATCUnloadDieList",
        "Retain_LoadDieList", "Retain_ATCLoadDieList", "Retain_KeepDieList",
        "Retain_KeepDieListNew",
    ):
        env[name] = support.Matrix(15, 12)
    return env


def copy_matrix(matrix):
    duplicate = support.Matrix(15, 12)
    for row in range(1, 16):
        for column in range(1, 13):
            duplicate[row, column] = matrix[row, column]
    return duplicate
