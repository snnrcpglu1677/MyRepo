"""Bounded chained planner simulation. Successful worker effects are modeled."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
import catalog_chain_support as g
import test_v21_rotation_planner as support
import test_relocate_v23_planner_draft as relocate


P_CATALOG = {
    (1, 4): (200, 0), (2, 3): (200, 0), (2, 4): (200, 0),
    (4, 1): (40, 0), (4, 2): (40, 0), (4, 3): (40, 0), (4, 4): (40, 0),
    (4, 5): (100, 0), (4, 6): (100, 0), (4, 7): (100, 1), (4, 8): (100, 2),
}
D_CATALOG = {
    (1, 1): 40, (1, 2): 40, (2, 1): 100,
    (2, 2): 100, (3, 2): 200, (3, 3): 200,
}
# (name, Z, width, rotation, horn); name is the configured drawer name.
PROGRAMS = [
    ([("P", 250, 40, 0, 0), ("P", 350, 100, 0, 1), ("P200", 600, 200, 0, 0)],
     [("D40", 250, 40), ("D100", 350, 100), ("D200", 600, 200)]),
    ([("P", 250, 40, 0, 0), ("P", 350, 100, 0, 1),
      ("P", 450, 100, 0, 2), ("P200", 600, 200, 0, 0)],
     [("D40", 250, 40), ("D100", 350, 100),
      ("D40", 430, 40), ("D200", 600, 200)]),
    ([("P", 250, 40, 0, 0), ("P", 350, 100, 1, 1),
      ("P", 450, 100, 0, 2), ("P200", 600, 200, 0, 0)],
     [("D40", 250, 40), ("D100", 350, 100),
      ("D40", 430, 40), ("D200", 600, 200)]),
    ([("P", 250, 40, 0, 0), ("P", 350, 100, 1, 1),
      ("P", 450, 100, 0, 0), ("P200", 600, 200, 0, 0)],
     [("D40", 250, 40), ("D100", 350, 100), ("D200", 600, 200)]),
    ([("P200", 120, 200, 0, 0), ("P", 250, 40, 0, 0),
      ("P", 350, 100, 1, 1), ("P", 450, 100, 0, 0),
      ("P200", 600, 200, 0, 0)],
     [("D200", 120, 200), ("D40", 250, 40), ("D100", 350, 100),
      ("D200", 600, 200)]),
    ([("P200", 120, 200, 0, 0), ("P", 250, 40, 0, 0),
      ("P", 350, 100, 1, 1), ("P200", 600, 200, 0, 0),
      ("P200", 820, 200, 0, 0)],
     [("D200", 120, 200), ("D40", 250, 40), ("D100", 350, 100),
      ("D200", 600, 200)]),
]


def new_envs():
    p, d = g.punch_changer.fixture(), g.die_changer_fixture()
    for drawer in (1, 2):
        p["pDrawerName"][drawer] = "P200"
    p["pDrawerName"][4] = "P"
    for (drawer, slot), (width, horn) in P_CATALOG.items():
        p["PunchLength"][drawer, slot] = width
        p["PunchHorn"][drawer, slot] = horn
        p["PunchPosition"][drawer, slot] = -100
    for (drawer, slot), width in D_CATALOG.items():
        d["DDrawerName"][drawer] = f"D{width}"
        d["DieLength"][drawer, slot] = width
        d["DiePosition"][drawer, slot] = -100
    return p, d


def fill(env, key, program, punch):
    env[key] = support.Matrix(15, 12)
    last_right = -1
    for row, item in enumerate(program, 1):
        name, z, width = item[:3]
        assert z - width / 2 >= last_right, ("overlap", program)
        last_right = z + width / 2
        data = [(3, name), (6, z), (7, width)]
        if punch:
            data += [(8, item[3]), (9, item[4])]
        for column, value in data:
            env[key][row, column] = str(value)


def rows(matrix):
    return [i for i in range(1, 16) if matrix[i, 3]]


def label(mat, row, punch):
    width = mat[row, 7]
    horn = f", horn {mat[row, 9]}" if punch else ""
    drawer = mat[row, 10]
    slot = mat[row, 11]
    storage = f", çekmece {drawer}/slot {slot}" if drawer and slot else ""
    return f"{mat[row, 3]} ({width} mm{horn}{storage})"


def remove(env, kind, i, out):
    matrix = env[f"Retain_Unload{kind}List"]
    old = env["PFields_Old" if kind == "Punch" else "DFields_Old"]
    used = env["PunchUsed" if kind == "Punch" else "DieUsed"]
    row = int(matrix[i, 12])
    assert old[row, 3] == matrix[i, 3], (kind, row, old[row, 3], matrix[i, 3])
    drawer, slot = int(old[row, 10]), int(old[row, 11])
    assert used[drawer, slot]
    mode = "Direct" if kind == "Die" or drawer == 4 else "Drag"
    out.append(f"{label(old, row, kind == 'Punch')} {mode} yöntemle Z={old[row, 6]} konumundan sökülür ve deposuna alınır.")
    for col in range(1, 13):
        old[row, col] = ""
    used[drawer, slot] = False


def commit_load(env, kind, index, out, insertion=None):
    punch = kind == "Punch"
    load = env[f"Retain_Load{kind}List"]
    atc = env[f"Retain_ATCLoad{kind}List"]
    target = env["PFields" if punch else "DFields"]
    old = env["PFields_Old" if punch else "DFields_Old"]
    used = env["PunchUsed" if punch else "DieUsed"]
    row = int(load[index, 12])
    drawer, slot = int(atc[index, 2]), int(atc[index, 3])
    assert not old[row, 3] and not used[drawer, slot], (kind, row, drawer, slot)
    for col in range(1, 13):
        old[row, col] = target[row, col]
    old[row, 10], old[row, 11] = str(drawer), str(slot)
    used[drawer, slot] = True
    mode = "Direct" if not punch or drawer == 4 else "Drag"
    target_z = float(old[row, 6])
    if insertion is not None and abs(insertion - target_z) > 1e-9:
        action = f"Z={insertion:g} konumuna eklenir, ardından Z={target_z:g} konumuna alınır"
    else:
        action = f"Z={target_z:g} konumuna yüklenir"
    out.append(f"{label(old, row, punch)} {mode} yöntemle {action}.")


def remap_keeps(env, kind):
    punch = kind == "Punch"
    old_key, wanted_key = ("PFields_Old", "PFields") if punch else ("DFields_Old", "DFields")
    old, wanted = env[old_key], env[wanted_key]
    keep_old = env[f"Retain_Keep{kind}List"]
    keep_new = env[f"Retain_Keep{kind}ListNew"]
    result = support.Matrix(15, 12)
    for i in rows(keep_old):
        source, target = int(keep_old[i, 12]), int(keep_new[i, 12])
        assert old[source, 3] == keep_old[i, 3], (kind, source)
        for col in range(1, 13):
            result[target, col] = wanted[target, col]
        result[target, 10], result[target, 11] = old[source, 10], old[source, 11]
    env[old_key] = result


def direct_load(p, out):
    pending = {i for i in rows(p["Retain_LoadPunchList"]) if p["Retain_LoadPunchList"][i, 2] == "0"}
    while pending:
        e = g.punch_loading.fixture()
        for k in ("Retain_LoadPunchList", "Retain_ATCLoadPunchList", "PFields", "PFields_Old", "PunchUsed", "PunchHoleOffset"):
            e[k] = p[k]
        e.update(LoadedPunchCount=len(rows(p["Retain_LoadPunchList"])),
                 DirectPending=[False] + [i in pending for i in range(1, 16)],
                 DirectSelectPending=True, Current_PunchIndex=0, SelectPhase=0)
        g.punch_loading.select(e)
        if e["LoadError"]:
            raise RuntimeError(f"Direct Punch seçim hatası: {e.get('ClearanceErrorText')}")
        index = e["Current_PunchIndex"]
        assert index in pending
        e["Current_PunchIndex"] = index
        g.punch_loading.plan(e)
        if e["LoadError"]:
            raise RuntimeError(f"Direct Punch plan hatası: {e.get('ClearanceErrorText')}")
        count = e.get("ClearanceShiftCount", 0)
        shift_rows = [e["ClearanceShiftRow"][j] for j in range(1, count + 1)]
        for row in reversed(shift_rows):
            old_z = float(p["PFields_Old"][row, 6])
            shifted_z = old_z + e["ClearanceShiftDirection"] * 5
            out.append(f"{label(p['PFields_Old'], row, True)} yer açmak için Z={old_z:g} konumundan Z={shifted_z:g} konumuna geçici kaydırılır.")
        commit_load(p, "Punch", index, out, e["ClearanceInsertZ"])
        for row in shift_rows:
            out.append(f"{label(p['PFields_Old'], row, True)} Z={float(p['PFields_Old'][row, 6]):g} konumuna geri kaydırılır.")
        pending.remove(index)


def die_load(d, out):
    loads = rows(d["Retain_LoadDieList"])
    targets = [(float(d["Retain_LoadDieList"][i, 6]), float(d["Retain_LoadDieList"][i, 7])) for i in loads]
    done = set()
    while len(done) < len(loads):
        e = g.die_order.setup(targets, positions=(), row_offset=0)
        for k in ("DFields_Old", "DFields", "Retain_LoadDieList", "Retain_ATCLoadDieList", "DieUsed"):
            e[k] = d[k]
        e.update(LoadedDieCount=len(loads), LoadCompleted=[False] + [i in done for i in range(1, 16)],
                 CompletedCount=len(done), SelectionPending=True, SelectSnapshotReady=False, Current_DieIndex=0)
        index = g.die_order.select(e)
        if e["LoadError"]:
            raise RuntimeError(f"Die yükleme seçimi: {e.get('ClearanceErrorText')}")
        assert index in loads and index not in done
        w = g.die_loading.fixture([])
        for k in ("DFields_Old", "DFields", "Retain_LoadDieList", "Retain_ATCLoadDieList", "DieUsed"):
            w[k] = d[k]
        w.update(Current_DieIndex=index, LoadedDieCount=len(loads))
        w.update(g.die_loading.DieClearanceTests.controller(w))
        if w["LoadError"]:
            raise RuntimeError(f"Die yükleme planı: {w.get('ClearanceErrorText')}")
        if w.get("ShiftCount", 0):
            out.append(f"Die yüklemesi için {w['ShiftCount']} komşu Die geçici kaydırılıp geri alınır.")
        commit_load(d, "Die", index, out, w["InsertCenter"])
        done.add(index)


def punch_relocate(p, out):
    old, target = p["PFields_Old"], p["PFields"]
    keep = p["Retain_KeepPunchList"]
    keep_new = p["Retain_KeepPunchListNew"]
    matched = {int(keep[i, 12]): int(keep_new[i, 12]) for i in rows(keep)}
    tools, rotating, physical_rows = [], [], []
    desired_rotations = []
    for row in rows(old):
        drawer, slot = int(old[row, 10]), int(old[row, 11])
        new_row = matched.get(row)
        tools.append(support.Tool(label(old, row, True), drawer, slot,
                                  float(old[row, 7]), float(old[row, 6]),
                                  float(target[new_row, 6]) if new_row else None))
        physical_rows.append(row)
        desired_rotations.append(target[new_row, 8] if new_row else None)
        if new_row and old[row, 8] != target[new_row, 8]:
            rotating.append(len(tools))
    for i in rows(p["Retain_LoadPunchList"]):
        load = p["Retain_LoadPunchList"]
        if load[i, 2] != "1":
            continue
        drawer, slot = int(load[i, 10]), int(load[i, 11])
        tools.append(support.Tool(label(load, i, True), drawer, slot, float(load[i, 7]),
                                  None, float(load[i, 6])))
        physical_rows.append(None)
        desired_rotations.append(load[i, 8])
    env = support.fixture(tools, {pair for pair in P_CATALOG if not p["PunchUsed"][pair]})
    env["VRotationNeeded"] = [False] * 31
    for i in rotating:
        env["VRotationNeeded"][i] = True
    env["CValid"], env["CCount"] = [False] * 3, [0] * 3
    env["CChain"] = support.Matrix(2, 30, 0)
    for name in ("VOpKind", "VOpTool", "VOpZ", "VOpInsertZ", "CBaseKind", "CBaseTool", "CBaseZ"):
        env[name] = [0] * 91
    env["CTestLeft"], env["CTestRight"] = [0] * 31, [0] * 31
    env.update(relocate.full_scope["preflight"](env))
    if not env["VValid"]:
        details = [(t.drawer, t.slot, t.old_z, t.new_z) for t in tools]
        raise RuntimeError(
            "Punch relocate planı VValid=FALSE; sonraki programa geçilmedi. "
            f"Planner girdileri (çekmece, slot, eski Z, yeni Z): {details}. "
            f"Geçici alan alt sınırı: {env['VBarrier']:g}; "
            f"planın ret anındaki geçici yer başlangıcı: {env['VCursor']:g}."
        )
    descriptions = {
        1: "geçici Direct konuma taşınır", 2: "geçici Drag unload edilir",
        3: "kalıcı Drag unload edilir", 4: "Drag yöntemle yüklenir",
        5: "Direct yöntemle nihai konuma alınır", 6: "Drag yöntemle kaydırılır",
        7: "döndürülerek yerine alınır", 8: "yer açmak için kaydırılır",
        9: "eski konumuna geri kaydırılır", 10: "yer açmak için Drag kaydırılır",
        11: "Drag ile geri kaydırılır",
    }
    positions = [t.old_z for t in tools]
    rotations = [
        old[row, 8] if row is not None else None for row in physical_rows
    ]
    for i in range(1, env["VOpCount"] + 1):
        op, tool = env["VOpKind"][i], env["VOpTool"][i]
        index = tool - 1
        if op in (2, 3):
            assert positions[index] is not None, ("unload absent", tool)
            positions[index] = None
        elif op == 4:
            assert positions[index] is None, ("load present", tool)
            positions[index] = env["VOpZ"][i]
            rotations[index] = desired_rotations[index]
        else:
            assert positions[index] is not None, ("move absent", tool)
            positions[index] = env["VOpZ"][i]
            if op == 7:
                rotations[index] = desired_rotations[index]
        desc = f"{tools[tool-1].identity} {descriptions[op]}"
        if op not in (2, 3):
            desc += f"; hedef Z={env['VOpZ'][i]:g}"
            if env["VOpInsertZ"][i] != env["VOpZ"][i]:
                desc += f", ekleme Z={env['VOpInsertZ'][i]:g}"
        out.append(desc + ".")
    for index, tool in enumerate(tools):
        assert positions[index] == tool.new_z, ("wrong final position", tool, positions[index])
        if tool.new_z is not None:
            assert rotations[index] == desired_rotations[index], ("wrong final rotation", tool)
    # Successful worker operations are explicitly modeled; no state claims beyond the planner.
    for i in rows(p["Retain_LoadPunchList"]):
        if p["Retain_LoadPunchList"][i, 2] == "1":
            drawer, slot = int(p["Retain_LoadPunchList"][i, 10]), int(p["Retain_LoadPunchList"][i, 11])
            assert not p["PunchUsed"][drawer, slot]
            p["PunchUsed"][drawer, slot] = True
    for row in rows(old):
        if row not in matched:
            p["PunchUsed"][int(old[row, 10]), int(old[row, 11])] = False
    result = support.Matrix(15, 12)
    for source, dest in matched.items():
        for col in range(1, 13):
            result[dest, col] = target[dest, col]
        result[dest, 10], result[dest, 11] = old[source, 10], old[source, 11]
    for i in rows(p["Retain_LoadPunchList"]):
        load = p["Retain_LoadPunchList"]
        if load[i, 2] == "1":
            dest = int(load[i, 12])
            for col in range(1, 13):
                result[dest, col] = target[dest, col]
            result[dest, 10], result[dest, 11] = load[i, 10], load[i, 11]
    p["PFields_Old"] = result
    # Model consumed drag lists and completed rotations for the parent state machine.
    for name in ("Retain_UnloadPunchList", "Retain_LoadPunchList"):
        matrix = p[name]
        for i in rows(matrix):
            if matrix[i, 2] == "1":
                for col in range(1, 13):
                    matrix[i, col] = ""
    for i in rows(keep):
        keep[i, 8] = keep_new[i, 8]


def die_keep(d, out):
    if not rows(d["Retain_KeepDieList"]):
        return
    env = g.die_keeping.fixture()
    env["Retain_ZParameters"][19] = 0
    for key in ("DFields_Old", "DFields", "Retain_KeepDieList", "Retain_KeepDieListNew"):
        env[key] = g.copy_matrix(d[key])
    env["DieUsed"] = d["DieUsed"]
    g.die_keeping.run_search(env)
    if env["KeepError"]:
        raise RuntimeError(f"Die keep: {env.get('PlanErrorText')}")
    operations = g.die_keeping.dispatch_operations(env)
    names = {"DIRECT_SLIDE": "doğrudan kaydırılır", "PICK_PLACE": "alınıp yerleştirilir",
             "BUFFER": "geçici yere alınır", "OPEN": "yer açmak için kaydırılır",
             "RESTORE": "geri kaydırılır"}
    for kind, row, z, insert in operations:
        name = label(d["DFields_Old"], row, False)
        desc = f"{name} {names[kind]}, hedef Z={z:g}"
        if insert is not None and insert != z:
            desc += f", ekleme Z={insert:g}"
        out.append(desc + ".")
    if env is not None:
        # Planner helper models each worker update.
        d["DFields_Old"] = env["DFields_Old"]


def check_final(env, kind):
    punch = kind == "Punch"
    old = env["PFields_Old" if punch else "DFields_Old"]
    wanted = env["PFields" if punch else "DFields"]
    used = env["PunchUsed" if punch else "DieUsed"]
    for row in range(1, 16):
        for col in ((3, 6, 7, 8, 9) if punch else (3, 6, 7)):
            assert old[row, col] == wanted[row, col], (kind, row, col, old[row, col], wanted[row, col])
        if old[row, 3]:
            drawer, slot = int(old[row, 10]), int(old[row, 11])
            assert used[drawer, slot]
            if punch:
                assert P_CATALOG[drawer, slot] == (int(old[row, 7]), int(old[row, 9]))
            else:
                assert D_CATALOG[drawer, slot] == int(old[row, 7])
    expected = {(int(old[i, 10]), int(old[i, 11])) for i in rows(old)}
    catalog = P_CATALOG if punch else D_CATALOG
    assert {pair for pair in catalog if used[pair]} == expected


def run():
    g.die_loading.DieClearanceTests.setUpClass()
    p, d = new_envs()
    names = {v: k for k, v in vars(g.state_machine.states).items()}
    lines = []
    for n, (pp, dp) in enumerate(PROGRAMS, 1):
        out = []
        fill(p, "PFields", pp, True)
        fill(d, "DFields", dp, False)
        pr, dr = g.punch_changer.RUN(p), g.RUN_DIE_CHANGER(d)
        if pr["Error"] or dr["Error"]:
            lines += [f"PROGRAM {n}: CHANGER ENGELİ: {pr.get('ErrorText')} {dr.get('ErrorText')}"]
            break
        s = g.state_machine.fixture()
        s["Current_Rack_Type"], s["Trigger"] = 1, True
        for key in ("Retain_KeepPunchList", "Retain_KeepPunchListNew",
                    "Retain_UnloadPunchList", "Retain_LoadPunchList"):
            s[key] = p[key]
        for key in ("Retain_KeepDieList", "Retain_KeepDieListNew",
                    "Retain_UnloadDieList", "Retain_LoadDieList"):
            s[key] = d[key]
        g.state_machine.step(s)
        done_fields = {
            "M_RUN_PUNLOAD_DIRECT": "PUnloadDirectDone", "M_RUN_PRELOCATE": "PRelocateDone",
            "M_RUN_PDRAGGING": "PDraggingDone", "M_RUN_PDRAGGING_LOAD": "PDraggingLoadDone",
            "M_RUN_PKEEP": "PKeepDone", "M_RUN_PLOAD": "PLoadDone",
            "M_RUN_DUNLOAD": "DUnloadDone", "M_RUN_DKEEP": "DKeepDone", "M_RUN_DLOAD": "DLoadDone",
        }
        try:
            for _ in range(15):
                phase = names[s["CurrentPhase"]]
                if phase == "M_DONE":
                    break
                if phase == "M_RUN_PUNLOAD_DIRECT":
                    for i in rows(p["Retain_UnloadPunchList"]):
                        if p["Retain_UnloadPunchList"][i, 2] != "1":
                            remove(p, "Punch", i, out)
                elif phase == "M_RUN_PDRAGGING":
                    for i in rows(p["Retain_UnloadPunchList"]):
                        if p["Retain_UnloadPunchList"][i, 2] == "1":
                            remove(p, "Punch", i, out)
                elif phase == "M_RUN_PDRAGGING_LOAD":
                    for i in rows(p["Retain_LoadPunchList"]):
                        if p["Retain_LoadPunchList"][i, 2] == "1":
                            commit_load(p, "Punch", i, out)
                elif phase == "M_RUN_PRELOCATE":
                    punch_relocate(p, out)
                elif phase == "M_RUN_PKEEP":
                    for i in rows(p["Retain_KeepPunchList"]):
                        a, b = p["Retain_KeepPunchList"], p["Retain_KeepPunchListNew"]
                        assert a[i, 6] == b[i, 6] and a[i, 8] == b[i, 8], "nontrivial punch keep not modeled"
                    remap_keeps(p, "Punch")
                elif phase == "M_RUN_PLOAD":
                    direct_load(p, out)
                elif phase == "M_RUN_DUNLOAD":
                    for i in rows(d["Retain_UnloadDieList"]):
                        remove(d, "Die", i, out)
                elif phase == "M_RUN_DKEEP":
                    die_keep(d, out)
                elif phase == "M_RUN_DLOAD":
                    die_load(d, out)
                else:
                    raise RuntimeError(f"Bilinmeyen StateMachine fazı: {phase}")
                s[done_fields[phase]] = True
                g.state_machine.step(s)
                s[done_fields[phase]] = False
                if s["Error"]:
                    raise RuntimeError(f"StateMachine: {s.get('ErrorText')}")
            else:
                raise RuntimeError("StateMachine tamamlanmadı")
            check_final(p, "Punch")
            check_final(d, "Die")
        except (RuntimeError, AssertionError) as error:
            lines += [f"PROGRAM {n}: ENGELLENDİ: {error}", *out]
            break
        lines += [f"PROGRAM {n}: TAMAMLANDI", *out]
        lines.append("Son Punch: " + "; ".join(label(p["PFields_Old"], i, True) + f" Z={p['PFields_Old'][i, 6]} yön={p['PFields_Old'][i, 8]}" for i in rows(p["PFields_Old"])))
        lines.append("Son Die: " + "; ".join(label(d["DFields_Old"], i, False) + f" Z={d['DFields_Old'][i, 6]}" for i in rows(d["DFields_Old"])))
    print("\n".join(lines))


if __name__ == "__main__":
    run()
