"""Potted-tower thermal model (smash.sim.thermal.tower): solver physics, the
load → board bookkeeping, and the audit's headline margins."""
from __future__ import annotations

import contextlib
import io
import sys

import numpy as np
import pytest

from smash.roots import git_repo_root
from smash.sim.battery import loads as BL
from smash.sim.battery.power_tree import CONVERTERS
from smash.sim.thermal import tower as T


@pytest.fixture(scope="module")
def grid():
    return T.build_grid("radar_module", h_side=T.H_IN_BARREL)


def test_steady_state_energy_balance(grid):
    """Everything injected leaves through the outer film (no sinks inside)."""
    hm = T.heat_map(T.descent_loads(), "radar_module")
    q = T.heat_vector(grid, hm.boards)
    rise = T.steady(grid, q)
    assert q.sum() == pytest.approx(sum(hm.boards.values()), rel=1e-9)
    assert float(grid.g_ext @ rise) == pytest.approx(q.sum(), rel=1e-6)
    assert rise.min() > 0


def test_linear_in_heat(grid):
    hm = T.heat_map(T.ready_loads(), "radar_module")
    q = T.heat_vector(grid, hm.boards)
    assert T.steady(grid, 2 * q) == pytest.approx(2 * T.steady(grid, q), rel=1e-9)


def test_transient_converges_to_steady(grid):
    hm = T.heat_map(T.ready_loads(), "radar_module")
    q = T.heat_vector(grid, hm.boards)
    ss = T.steady(grid, q)
    late = T.transient(grid, lambda t: q, 6 * 3600.0, dt=60.0)
    assert np.max(np.abs(late - ss)) < 0.02 * ss.max()


def test_heat_map_conserves_pack_power():
    """Board heat (+ the cells' own loss) = what the cells deliver."""
    for loads in (T.ready_loads(), T.descent_loads(), T.radar_boot_loads()):
        hm = T.heat_map(loads, "radar_module")
        assert sum(hm.boards.values()) == pytest.approx(hm.p_pack_w, rel=0.02)


def test_every_load_and_converter_has_a_site():
    every = (list(BL.READY) + list(BL.DESCENT) + list(BL.RADAR_BOOT_EXTRA)
             + [BL.HEALTH_COIL, BL.RADAR_CHIRP_EXTRA, BL.FIN_STEP_EXTRA, BL.cutter()])
    for ld in every:
        T._site_of(ld)
    assert {c.ref for c in CONVERTERS} <= set(T.CONVERTER_SITES)


def test_sites_match_the_design():
    """Every hot-spot ref exists on the board the model puts its heat on."""
    root = str(git_repo_root())
    if root not in sys.path:
        sys.path.insert(0, root)
    import generate_devboard as GD
    with contextlib.redirect_stdout(io.StringIO()):
        d, _r, _l = GD.build_design()
    board = {c.ref: c.board_tag for c in d.chips}
    for ref, b in T._BOARD_OF_PART.items():
        assert board.get(ref) == b, f"{ref}: model {b}, design {board.get(ref)}"
    for ref, (_t, kind, b, _s) in T.LIMITS.items():
        if kind == "MAT":
            continue
        assert board.get(ref) == b, f"LIMITS {ref}: model {b}, design {board.get(ref)}"


def test_ready_hold_is_benign():
    """Ready (1 h, steady state) stays within a few kelvin of the sink."""
    r = T.audit()
    ready = r["scenarios"]["radar_module"]["ready_in_barrel"]
    assert max(v for _, v in ready["boards"].values()) < 12.0


def test_audit_allowed_ambient_table():
    """The audit names, per scenario, the part that sets the hottest allowed
    sink temperature, and that number is below every part's own limit."""
    r = T.audit()
    for payload, sc in r["scenarios"].items():
        for name, res in sc.items():
            ref, t_allow = res["binding"]
            assert ref in T.LIMITS
            assert t_allow < T.LIMITS[ref][0]


# ── copper alignment / heat rib (as built) ────────────────────────────────

def test_stack_matches_the_generated_board_levels():
    """The FEA cross-section the thermal model runs on puts every board at the
    generated stack's height (sim.antenna.geometry.BOARD_MID_Z_MM, itself
    checked against the generator by test_antenna_sim_stack)."""
    from smash.sim.antenna.geometry import BOARD_MID_Z_MM
    from smash.sim.fea import tower_axisym as TA
    layers, _ = TA.stack_layers({}, payload="radar_module")
    mid = {l.tag: 0.5 * (l.z0 + l.z1) for l in layers}
    for b, z in BOARD_MID_Z_MM.items():
        assert mid[b] == pytest.approx(z, abs=0.01), b


def test_rib_joint_is_dominated_by_the_board_constriction():
    """All of a board's heat funnels into one rim notch: ~27 K/W at 2.4 mm,
    more at a 1.2 mm notch; the solder joint itself is small."""
    import dataclasses
    r24 = T.RIB_COPPER.board_joint_r()
    r12 = dataclasses.replace(T.RIB_COPPER, width_mm=1.2).board_joint_r()
    assert 20.0 < r24 < 35.0
    assert r12 > r24


def test_rib_matches_the_drawn_rib():
    from smash.layout import cavities as CAV
    assert T.RIB_COPPER.width_mm == CAV.ALIGN_RIB_W_MM


def test_rib_with_plate_conserves_energy():
    import dataclasses
    rib = dataclasses.replace(T.RIB_COPPER, plate_ext_r=5.0)
    g = T.build_grid("radar_module", h_side=T.H_FREE_AIR, rib=rib)
    hm = T.heat_map(T.descent_loads(), "radar_module")
    q = T.heat_vector(g, hm.boards)
    rise = T.steady(g, q)
    assert len(g.C) > len(g.cells)
    assert float(g.g_ext @ rise) == pytest.approx(q.sum(), rel=1e-6)
    out_plate = float(g.g_ext[len(g.cells):] @ rise[len(g.cells):])
    assert out_plate > 0.5 * q.sum()          # the clamped sink takes most of the heat


def test_rib_helps_descent_and_bench():
    """The as-built default carries the rib; without it the compute board
    (the rib's main beneficiary) and the bench are worse; the plate's sink is
    a bench fixture only. Since the heat-sourcing swaps (2026-11-28) the hot
    end itself is set by the wakeup board's 85 °C radio parts, which the rib
    helps less — so the rib is judged on the compute-board parts."""
    no_rib = T.run_scenario("radar_module", "descent_90s", rib=None)
    with_rib = T.run_scenario("radar_module", "descent_90s")
    for ref in ("U_MPU", "U_DDR", "U_NAND_A"):
        assert with_rib["allowed"][ref] > no_rib["allowed"][ref] + 1.0, ref
    rib = with_rib["binding"][1]
    assert rib >= no_rib["binding"][1]
    import dataclasses
    plate = dataclasses.replace(T.RIB_COPPER, plate_ext_r=10.0)
    bench = T.run_scenario("radar_module", "bench_full_load", plate)["binding"][1]
    assert bench > 25.0                        # continuous at room temperature with a clip sink
    assert T.run_scenario("radar_module", "descent_90s", plate)["binding"][1] == pytest.approx(rib)
