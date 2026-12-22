# MyRepo

## Direct punch loading order

Before each direct load, the loader scores pending direct punches by the number
of neighbours that need temporary shifts. Ties use the cheapest next direct
load after restoration, then the original `PFields` row. Scoring uses current
`PFields_Old` and physical hole offsets; the selected load still passes the
clearance preflight before its movement. This is a greedy heuristic, not a
global optimum. Drag punch loading is unchanged.

Selection executes at most one clearance-cost trial per scan, holds axis
requests off, and aborts if its inputs change. Between loads it waits for the
rotation arm to return and lock before beginning selection.

The source-subset tests do not replace CODESYS compilation, PLC cycle-time
measurement, or machine commissioning.

## Die loading order

Before each Die load, the loader scores each remaining list entry using the
same clearance geometry as its motion planner. It minimizes immediate neighbor
shift count; ties use the minimum feasible next-load shift count after the
candidate is hypothetically placed at its final position. A missing feasible
next load scores worse than any feasible one; the last remaining die scores
zero. Remaining ties use the lowest original PFields row (list column 12),
then list order if the rows match. This is a greedy heuristic, not a global
optimum. List entries and their warehouse mappings are not moved.

Selection runs without worker motion, at most one clearance trial per PLC scan,
and is repeated after the committed die's neighbors have been restored. Input
changes during selection abort it. CODESYS compilation, PLC scan/watchdog
timing, and machine safety validation are required before use.
