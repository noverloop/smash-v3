"""Potted-tower thermal model (thermal audit, 2026-11-27).

The legacy modules next to this one (topology / evaluate / housing) model the
retired flex-snake in a Ø50 housing with 2651MM potting; this one models the
tower as built today:

  geometry   the setback FEA's own r-z cross-section (fea.tower_axisym
             .stack_layers): aft cap (7075 disc + PEEK-LDS crown), aft_end_board,
             floor plate, battery holder + cells, the boards with their gap
             rings (7075 / PEEK GF30) and potting, the PEEK-LDS sleeve, the
             potting spill and the sleeve neck. So the thermal and the
             mechanical model can't drift apart.
  solver     axisymmetric finite volumes on that grid (one node per cell),
             steady state or implicit-Euler transient; outer faces couple to
             one sink temperature through a film coefficient h.
  heat       per board, from the battery sim's power tree (smash.sim.battery):
             every load at its board plus every converter's loss at the
             converter's board, plus cell + iso-resistor + wiring I²R. Smeared
             over the board disc (axisymmetric).
  hot spots  each dissipating part adds a local rise on top of its board:
             P × (θ_spread + θ_jb). θ_spread = heat spreading from the package
             footprint into the board (disc-source formula); θ_jb from the
             datasheet where known, else a package-class estimate.

Every result is a rise ABOVE THE SINK (the system is linear), so the
allowed sink / ambient temperature of a part = its limit − its rise.

Units inside: SI (m, W, J, K).
"""
from __future__ import annotations

import dataclasses
import math

import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla

from smash.sim.fea import tower_axisym as TA
from smash.sim.battery import loads as BL
from smash.sim.battery.cells import PACK_3X_1520HPM
from smash.sim.battery.mission import R_WIRING
from smash.sim.battery.power_tree import CONVERTERS, Load, solve_tree

# ── materials: κ [W/(m·K)] (r, z), ρ [kg/m³], c [J/(kg·K)] ────────────────
# Board: 8L 2+N+2 HDI, 0.87 mm (STANDARD_BOARD_THICKNESS_MM). In-plane κ from
# the copper: 2 inner GND planes (½ oz, full) + 2 pour layers (½ oz, 60 %)
# + 4 signal layers (25 %) ≈ 78 µm of Cu in 0.87 mm → 400·0.078/0.87 ≈ 36.
# Through-plane: FR-4 + microvias ≈ 0.6. Re-check after routing (Cu fill).
K_BOARD_R, K_BOARD_Z = 36.0, 0.6
RHO_C_BOARD = 2.3e6                  # J/(m³·K): FR-4 + Cu + smeared parts
BOARD_T_M = TA.BOARD_T * 1e-3
BOARD_R_M = TA.R_BOARD * 1e-3

MATERIALS = {
    # name: (k_r, k_z, rho, c)
    "al7075":       (130.0, 130.0, 2810.0, 960.0),
    "peek_gf30":    (0.43, 0.43, 1510.0, 1100.0),
    "peek_lds":     (0.29, 0.29, 1600.0, 1100.0),
    # 7075 web (≈ 42 % of the section) + 3 Li-SOCl2 bobbin cells, homogenised;
    # radial κ held low (the web is interrupted by the bores)
    "holder_cells": (30.0, 55.0, 2500.0, 1000.0),
    "screwlink":    (130.0, 130.0, 2810.0, 960.0),
    # Henkel LOCTITE STYCAST 1090 SI + CAT 23LV (TDS 2023-05): 0.17 W/(m·K),
    # SG 0.72, operating −65…+105 °C. c not in the TDS: epoxy ≈ 1.1, glass
    # bubbles ≈ 0.85 kJ/(kg·K) → 1000 assumed.
    "POT":          (0.17, 0.17, 720.0, 1000.0),
}
POTTING_T_MAX_C = 105.0              # 1090 SI CAT 23LV TDS operating range

# Film coefficients to the sink [W/(m²·K)]
H_FREE_AIR = 12.0      # tower alone on a bench: ~6 natural convection + ~6 radiation (ε 0.9)
H_IN_BARREL = 30.0     # loaded round: ~1 mm air gap to the chamber wall (k_air/gap) + radiation
H_DESCENT = 120.0      # falling / under canopy, ~30-60 m/s forced convection (est)


@dataclasses.dataclass(frozen=True)
class Site:
    board: str
    ref: str | None = None          # the dissipating part (for the hot-spot check)


# Where each battery-sim load dissipates. Keys are prefixes of Load.name.
LOAD_SITES: dict[str, Site] = {
    "WBA55": Site("wakeup_board", "U_WBA"),
    "IMU x3": Site("activation_interface", "U_IMU1"),
    "fin MCU": Site("activation_interface", "U_FIN_MCU"),
    "LR2021 + XV chain off": Site("wakeup_board", "U_LR"),
    "LR2021 IF drive": Site("wakeup_board", "U_LR"),
    "LR2021 TCXO": Site("wakeup_board", "Y_LR_TCXO_MEMS"),
    "XV LO": Site("wakeup_board", "U_XV_LO"),
    "XV mixer": Site("wakeup_board", "U_XV_MIX"),
    "XV PA": Site("wakeup_board", "U_XV_PA"),
    "MP25": Site("companion_compute", "U_MPU"),
    "DDR3L": Site("companion_compute", "U_DDR"),
    "camera": Site("camera_module", "U_CAM"),
    "QPD + NAND": Site("companion_compute", "U_NAND_A"),
    "AWR1843": Site("radar_module", "U_AWR"),
    "fins": Site("activation_interface", "U_FIN1"),
    "one fin driver step": Site("activation_interface", "U_FIN1"),
    "health coil": Site("activation_interface", None),
    "parachute cutter": Site("aft_end_board", None),   # the wire heat is outside the tower; driver losses only (below)
}

# Converter (power_tree ref) → (board, design ref)
CONVERTER_SITES: dict[str, Site] = {
    "U_AON_LDO": Site("wakeup_board", "U_AON_LDO"),
    "U_PWR": Site("power_board", "U_PWR"),
    "U_XV_PA_SW": Site("wakeup_board", "Q_XV_PA_SW"),
    "U_COMP_BOOST": Site("power_board", "U_COMP_BOOST"),
    "U_PMIC": Site("power_board", "U_PMIC"),
    "U_ACT_BOOST": Site("power_board", "U_ACTIVATE_BOOST"),
    "U_AWR_BUCK12": Site("radar_module", "U_AWR_BUCK12"),
    "U_AWR_BUCK13": Site("radar_module", "U_AWR_BUCK13"),
    "U_AWR_LDO18": Site("radar_module", "U_AWR_LDO18"),
    "U_CAM_BUCK_VCORE": Site("camera_module", "U_CAM_BUCK_VCORE"),
}

# Boards a payload config does not carry (their loads are dropped)
PAYLOADS = ("radar_module", "camera_module", "qpd_module")


# ── heat map from the power tree ──────────────────────────────────────────

@dataclasses.dataclass
class HeatMap:
    boards: dict          # board / "holder" → W
    parts: dict           # design ref → W (hot-spot sources)
    p_pack_w: float       # power out of the cells (incl. their own loss)
    v_bat: float
    i_bat: float


def _site_of(load: Load) -> Site:
    for k, s in LOAD_SITES.items():
        if load.name.startswith(k):
            return s
    raise KeyError(f"no thermal site for load {load.name!r} — add it to LOAD_SITES")


def heat_map(loads: list[Load], payload: str, q_mah: float = 150.0, t_c: float = 25.0,
             convs=CONVERTERS, cutter_eff: float = 1.0) -> HeatMap:
    """Per-board and per-part dissipation for a load set, with the pack
    voltage solved self-consistently (cells at q_mah consumed, t_c).
    Loads of payload boards other than `payload` are dropped."""
    keep = [ld for ld in loads
            if _site_of(ld).board not in PAYLOADS or _site_of(ld).board == payload]
    cell = PACK_3X_1520HPM
    v = 3.3
    for _ in range(30):
        tree = solve_tree(keep, v, convs=convs)
        v_new = cell.voltage(q_mah, tree.i_bat, t_c) - tree.i_bat * R_WIRING
        if abs(v_new - v) < 1e-4:
            break
        v = 0.5 * (v + max(v_new, 2.0))
    tree = solve_tree(keep, v, convs=convs)
    i = tree.i_bat
    boards: dict = {}
    parts: dict = {}

    def add(site: Site, w: float):
        if w <= 0:
            return
        boards[site.board] = boards.get(site.board, 0.0) + w
        if site.ref:
            parts[site.ref] = parts.get(site.ref, 0.0) + w

    from smash.sim.battery.power_tree import RAIL_V_NOM
    for ld in keep:
        s = _site_of(ld)
        w = ld.amps * (v if ld.rail == "BAT" else RAIL_V_NOM.get(ld.rail, 1.0))
        if ld.name.startswith("parachute cutter"):
            w *= 0.0          # nichrome heat leaves with the wire; converter loss counted below
        add(s, w)
    for st in tree.convs.values():
        if st.mode == "off":
            continue
        loss = st.i_in * st.v_in - st.i_out * st.v_out
        add(CONVERTER_SITES[st.conv.ref], loss)
    # cells: open-circuit minus loaded voltage (the iso resistors are in the
    # cell model's r_iso_ohm: R_BAT1..3_ISO on power_board)
    v_oc = cell.voltage(q_mah, 1e-4, t_c)
    v_cell = cell.voltage(q_mah, i, t_c)
    p_iso = (i / cell.n_parallel) ** 2 * cell.r_iso_ohm * cell.n_parallel
    p_cells = max(i * (v_oc - v_cell) - p_iso, 0.0)
    boards["holder"] = boards.get("holder", 0.0) + p_cells
    add(Site("power_board", "R_BAT1_ISO"), p_iso / cell.n_parallel)
    boards["power_board"] = boards.get("power_board", 0.0) + p_iso * (1 - 1 / cell.n_parallel)
    # wiring: QMAIN + Q_ISO on power_board (0.04 Ω of R_WIRING), rest in the sleeve lanes
    add(Site("power_board", "QMAIN"), i * i * 0.02)
    boards["power_board"] += i * i * 0.02          # Q_ISO
    boards["sleeve"] = boards.get("sleeve", 0.0) + i * i * (R_WIRING - 0.04)
    return HeatMap(boards, parts, i * v_oc, v, i)


# ── scenarios ─────────────────────────────────────────────────────────────

def ready_loads() -> list[Load]:
    return list(BL.READY) + [Load("health coil avg", "BAT", BL.HEALTH_COIL.amps * BL.HEALTH_COIL_DUTY)]


def descent_loads(xv_tx: bool = False, fins: bool = False) -> list[Load]:
    return [ld for ld in BL.DESCENT
            if (xv_tx or not ld.name.startswith("XV")) and (fins or not ld.name.startswith("fins"))]


def radar_boot_loads() -> list[Load]:
    return ready_loads() + list(BL.RADAR_BOOT_EXTRA)


# ── the copper alignment / heat rib (as built) ────────────────────────────

@dataclasses.dataclass(frozen=True)
class Rib:
    """The sleeve's COPPER alignment / heat rib (cavities.ALIGN_NOTCH_ANGLE_DEG,
    sleeve_step.align_rib_body): every board's plated GND notch soldered to it
    (castellations.place_rib_joints), the 7075 ring ends and the battery
    holder's groove bearing on its flanks through thermal paste, and an
    outside plate (the rib flush with the sleeve OD) for a bench heatsink.

    Modelled as a 1-D chain beside the axisymmetric grid. Per board the joint
    is the board-side constriction into the notch,
    ln(2R/w) / (π κ_r t) (all of the board's heat funnels to one rim spot),
    plus `joint_r` (solder ≈ 1 K/W; thermal paste ≈ 7; a 0.1 mm potting
    clearance ≈ 160 — useless). A ring bond costs the ring's own loop
    (uniform input, one collection point: πr / (6 κ A)) plus `ring_joint_r`;
    the holder couples over its groove through a 0.1 mm film of κ
    `holder_film_k`."""
    width_mm: float = 2.4            # rib width (cavities.ALIGN_RIB_W_MM)
    radial_mm: float = 2.0           # effective: the 1.6 mm bar (r 16.3 → OD) + the wall flanges
    r_mm: float = 16.5
    k: float = 390.0                 # copper
    joint_r: float = 1.0             # K/W per board notch joint (solder)
    ring_bond: bool = True
    ring_joint_r: float = 7.0        # K/W per 7075 ring (ends on the rib, thermal paste)
    into_holder: bool = True
    holder_film_k: float = 3.0       # W/(m·K), thermal paste in the holder groove
    plate_ext_r: float | None = None # K/W, outside plate → heatsink → sink (bench); None = no plate

    @property
    def area_m2(self) -> float:
        return self.width_mm * self.radial_mm * 1e-6

    def board_joint_r(self) -> float:
        w = self.width_mm * 1e-3
        return math.log(2 * BOARD_R_M / w) / (math.pi * K_BOARD_R * BOARD_T_M) + self.joint_r


RIB_COPPER = Rib()                   # AS BUILT: soldered notches, pasted rings + holder
RIB_VARIANTS = {
    "as built: Cu rib 2.4 mm, soldered notches, pasted rings": RIB_COPPER,
    "Cu rib, everything soldered (rings tabbed, 1 K/W)": dataclasses.replace(RIB_COPPER, ring_joint_r=1.0),
    "Cu rib, thermal-paste notches (7 K/W)": dataclasses.replace(RIB_COPPER, joint_r=7.0),
    "Cu rib, 0.1 mm potting clearance (not joined)": dataclasses.replace(
        RIB_COPPER, joint_r=160.0, ring_joint_r=160.0, holder_film_k=MATERIALS["POT"][0]),
    "Cu rib + plate, clip sink (10 K/W)": dataclasses.replace(RIB_COPPER, plate_ext_r=10.0),
    "Cu rib + plate, clamped sink (5 K/W)": dataclasses.replace(RIB_COPPER, plate_ext_r=5.0),
    "no rib (OLD: PEEK rib at 285°)": None,
}


def _add_rib(rib: Rib, rs, zs, idx, cells, rows, cols, vals, C, g_ext) -> tuple:
    """Append the rib chain to the assembled lists. Returns (C, g_ext) extended."""
    rr = rib.r_mm * 1e-3
    i_r = int(np.searchsorted(rs, rr) - 1)
    i_sl = int(np.searchsorted(rs, (TA.R_GAP + TA.R_SLEEVE) / 2 * 1e-3) - 1)
    A = rib.area_m2
    js = [j for j in range(len(zs) - 1) if (i_r, j) in idx]
    js = [j for j in js if zs[j] >= -1e-9]              # from the aft_end board up
    assert all(b == a + 1 for a, b in zip(js, js[1:])), "rib chain not contiguous"
    n0 = len(cells)
    C = np.concatenate([C, np.zeros(len(js))])
    g_ext = np.concatenate([g_ext, np.zeros(len(js))])

    def link(a, b, g):
        rows.extend([a, b, a, b]); cols.extend([a, b, b, a]); vals.extend([g, g, -g, -g])

    def run_of(pred):
        return [k for k, j in enumerate(js) if pred(cells[idx[(i_r, j)]])]

    for k, j in enumerate(js):
        rn, dz = n0 + k, zs[j + 1] - zs[j]
        C[rn] = A * dz * 8930.0 * 385.0
        if k:
            link(rn - 1, rn, rib.k * A / dz)
        a = idx[(i_r, j)]
        m, tag = cells[a][2], cells[a][3]
        if m.startswith("board_"):
            nb = len(run_of(lambda c, m=m: c[2] == m))
            link(rn, a, 1 / (rib.board_joint_r() * nb))
        elif m == "al7075" and tag.startswith("gap above") and rib.ring_bond:
            ring = run_of(lambda c, tag=tag: c[3] == tag)
            r_in = min(rs[i] for (i, jj, mm, tt) in cells if tt == tag and mm == "al7075")
            a_ring = (TA.R_BOARD * 1e-3 - r_in) * (zs[js[ring[-1]] + 1] - zs[js[ring[0]]])
            r_loop = math.pi * rr / (6 * MATERIALS["al7075"][0] * a_ring)
            link(rn, a, 1 / ((r_loop + rib.ring_joint_r) * len(ring)))
        elif m == "holder_cells" and rib.into_holder:
            link(rn, a, rib.holder_film_k * (2 * 1.0e-3 + rib.width_mm * 1e-3) * dz / 0.1e-3)
        elif m == "POT":
            link(rn, a, MATERIALS["POT"][0] * 2 * rib.radial_mm * 1e-3 * dz / 0.2e-3)
        # through the sleeve wall: PEEK either side of the rib
        b = idx.get((i_sl, j))
        if b is not None and cells[b][2] == "peek_lds":
            link(rn, b, MATERIALS["peek_lds"][0] * 2 * 0.8e-3 * dz / 0.5e-3)
    if rib.plate_ext_r:
        z_plate0 = max(zs[j] for (i, j, m, t) in cells if m == "holder_cells")
        sel = [k for k, j in enumerate(js) if zs[j] >= z_plate0]
        for k in sel:
            g_ext[n0 + k] += 1 / (rib.plate_ext_r * len(sel))
    return C, g_ext


# ── the finite-volume model ───────────────────────────────────────────────

@dataclasses.dataclass
class Grid:
    rs: np.ndarray        # cell edges (m)
    zs: np.ndarray
    idx: dict             # (i, j) → node
    cells: list           # node → (i, j, material, tag)
    G: sp.csr_matrix      # conductance, external film folded into the diagonal
    g_ext: np.ndarray     # node → conductance to the sink (W/K)
    C: np.ndarray         # node → heat capacity (J/K)
    vol: np.ndarray


def _props(mat: str) -> tuple:
    if mat.startswith("board_"):
        return (K_BOARD_R, K_BOARD_Z, RHO_C_BOARD, 1.0)
    return MATERIALS[mat]


def build_grid(payload: str = "radar_module", h_side: float = H_IN_BARREL,
               h_end: float | None = None, h_top: float | None = None,
               dr_mm: float = 0.25, dz_mm: float = 0.2, rib: Rib | None = None) -> Grid:
    """Assemble the conductance matrix on the FEA cross-section. h_side on the
    sleeve OD, h_end on the aft cap's aft face, h_top on the nose-ward faces
    (the potting spill under the PEEK cap and the neck top). Defaults: the
    ends see the same h as the side, the top a third (behind the PEEK cap)."""
    h_end = h_side if h_end is None else h_end
    h_top = h_side / 3 if h_top is None else h_top
    layers, _ = TA.stack_layers({}, payload=payload)
    rs_mm, zs_mm, elems = TA.build_mesh(layers, dr=dr_mm, dz=dz_mm)
    rs, zs = np.array(rs_mm) * 1e-3, np.array(zs_mm) * 1e-3
    idx, cells = {}, []
    for i, j, m, tag in elems:
        idx[(i, j)] = len(cells)
        cells.append((i, j, m, tag))
    n = len(cells)
    C = np.zeros(n)
    vol = np.zeros(n)
    rows, cols, vals = [], [], []
    g_ext = np.zeros(n)

    def k_of(node, axis):
        kr, kz, *_ = _props(cells[node][2])
        return kr if axis == 0 else kz

    for a, (i, j, m, tag) in enumerate(cells):
        r0, r1, z0, z1 = rs[i], rs[i + 1], zs[j], zs[j + 1]
        dr, dz = r1 - r0, z1 - z0
        v = math.pi * (r1 * r1 - r0 * r0) * dz
        kr, kz, rho, c = _props(m)
        vol[a] = v
        C[a] = v * rho * c
        # +r neighbour
        area_r = 2 * math.pi * r1 * dz
        b = idx.get((i + 1, j))
        if b is not None:
            dr_b = rs[i + 2] - rs[i + 1]
            g = area_r / (dr / 2 / kr + dr_b / 2 / k_of(b, 0))
            rows += [a, b, a, b]; cols += [a, b, b, a]; vals += [g, g, -g, -g]
        elif r1 > TA.R_BOARD * 1e-3:          # outer surface (sleeve / neck OD)
            g_ext[a] += 1 / (1 / (h_side * area_r) + dr / 2 / (kr * area_r))
        # +z neighbour
        area_z = math.pi * (r1 * r1 - r0 * r0)
        b = idx.get((i, j + 1))
        if b is not None:
            dz_b = zs[j + 2] - zs[j + 1]
            g = area_z / (dz / 2 / kz + dz_b / 2 / k_of(b, 1))
            rows += [a, b, a, b]; cols += [a, b, b, a]; vals += [g, g, -g, -g]
        else:                                  # nose-ward face open
            g_ext[a] += 1 / (1 / (h_top * area_z) + dz / 2 / (kz * area_z))
        # −z face open (aft cap's aft face, or any downward-facing step)
        if (i, j - 1) not in idx:
            g_ext[a] += 1 / (1 / (h_end * area_z) + dz / 2 / (kz * area_z))
    if rib is not None:
        C, g_ext = _add_rib(rib, rs, zs, idx, cells, rows, cols, vals, C, g_ext)
        vol = np.concatenate([vol, np.zeros(len(C) - n)])
    N = len(C)
    G = sp.coo_matrix((vals, (rows, cols)), shape=(N, N)).tocsr()
    G = G + sp.diags(g_ext)
    return Grid(rs, zs, idx, cells, G.tocsr(), g_ext, C, vol)


def heat_vector(grid: Grid, boards: dict) -> np.ndarray:
    """Smear each board's W over its disc; 'holder' over the holder cells;
    'sleeve' over the sleeve."""
    q = np.zeros(len(grid.C))            # (+ rib nodes, unheated)
    groups: dict = {}
    for a, (_i, _j, m, tag) in enumerate(grid.cells):
        if m.startswith("board_"):
            key = m.removeprefix("board_")
        elif m == "holder_cells":
            key = "holder"
        elif m == "peek_lds" and tag not in ("aft_cap", "sleeve neck"):
            key = "sleeve"
        else:
            continue
        groups.setdefault(key, []).append(a)
    for key, w in boards.items():
        nodes = groups.get(key)
        if not nodes:
            raise KeyError(f"no cells for heat group {key!r}")
        v = grid.vol[nodes]
        q[nodes] += w * v / v.sum()
    return q


def steady(grid: Grid, q: np.ndarray) -> np.ndarray:
    """Rise above the sink (K)."""
    return spla.spsolve(grid.G.tocsc(), q)


def transient(grid: Grid, q_of_t, t_end: float, dt: float = 0.5,
              t0: np.ndarray | None = None) -> np.ndarray:
    """Implicit Euler from rise t0 (default 0); q_of_t(t) → heat vector."""
    T = np.zeros(len(grid.C)) if t0 is None else t0.copy()
    A = (sp.diags(grid.C / dt) + grid.G).tocsc()
    lu = spla.splu(A)
    t = 0.0
    while t < t_end - 1e-9:
        h = min(dt, t_end - t)
        if abs(h - dt) > 1e-9:
            lu = spla.splu((sp.diags(grid.C / h) + grid.G).tocsc())
        T = lu.solve(grid.C / h * T + q_of_t(t + h))
        t += h
    return T


def group_stats(grid: Grid, T: np.ndarray) -> dict:
    """{board/holder/potting/...: (mean, max)} rise."""
    out: dict = {}
    for a, (_i, _j, m, tag) in enumerate(grid.cells):
        key = m.removeprefix("board_") if m.startswith("board_") else (
            "holder" if m == "holder_cells" else "potting" if m == "POT" else m)
        out.setdefault(key, []).append(a)
    res = {k: (float(np.average(T[v], weights=grid.vol[v])), float(T[v].max()))
           for k, v in out.items()}
    if len(grid.C) > len(grid.cells):
        rib = T[len(grid.cells):]
        res["rib"] = (float(rib.mean()), float(rib.max()))
    return res


def time_constant_s(grid: Grid, boards: dict) -> float:
    """Tower-level 63 % time of the step response (mean rise of the boards)."""
    q = heat_vector(grid, boards)
    ss = steady(grid, q)
    tot = sum(boards.values())
    target = 0.632 * float(np.average(ss, weights=grid.C))
    T = np.zeros_like(ss)
    A = (sp.diags(grid.C / 10.0) + grid.G).tocsc()
    lu = spla.splu(A)
    for k in range(1, 2000):
        T = lu.solve(grid.C / 10.0 * T + q)
        if float(np.average(T, weights=grid.C)) >= target:
            return k * 10.0
    return float("inf") if tot else 0.0


# ── hot spots ─────────────────────────────────────────────────────────────

# θ_jb / ψ_jb [K/W] (junction → board under the package). Datasheet where the
# value is given (source in the comment), else a package-class estimate.
THETA_JB: dict[str, tuple[float, str]] = {
    "U_MPU": (9.5, "DS14285 VFBGA361: θJB 9.5"),
    "U_DDR": (16.9, "MT41K rev P: θJB 16.9 (TC-rated: case ≈ junction here, conservative)"),
    "U_AWR": (10.9, "AWR1843AOP DS: θJB 10.9"),
    "U_PMIC": (6.0, "est: VFQFPN-56 with exposed pad"),
    "U_COMP_BOOST": (10.0, "est: DFN-16 5×3 with exposed pad"),
    "U_PWR": (43.4, "TPS62822 DLC: θJB 43.4"),
    "U_AWR_BUCK12": (43.4, "TPS62822 DLC: θJB 43.4"),
    "U_AWR_LDO18": (43.4, "TPS62822 DLC: θJB 43.4"),
    "U_CAM_BUCK_VCORE": (43.4, "TPS62822 DLC: θJB 43.4"),
    "U_AWR_BUCK13": (47.3, "TPS62088 YFP: θJB 47.3"),
    "U_CAM": (10.0, "est: OBGA-74 8.9×10.3"),
    "U_WBA": (39.4, "STM32WBA55 UFBGA59: θJB 39.4"),
    "U_LR": (15.0, "est: QFN-32 5×5 with EP"),
    "Y_LR_TCXO_MEMS": (40.0, "est: 5×3.2 ceramic QFN-10"),
    "U_XV_LO": (12.0, "est: LFCSP-32 5×5 with EP"),
    "U_XV_MIX": (20.0, "est: QFN-12 3×2"),
    "U_XV_PA": (15.0, "est: QFN-16 3×3 with EP"),
    "U_FIN_MCU": (33.0, "STM32U545 UFBGA64: θJB 33"),
    "U_IMU1": (40.0, "est: LGA-14"),
    "U_NAND_A": (15.0, "est: T-PBGA-24 6×8"),   # OLD: WSON-8 6×8
    "U_ACTIVATE_BOOST": (14.5, "TPS61178 RNW: θJB 14.5"),   # OLD: TPS61175 PWP θJB 30.1
    "U_AON_LDO": (80.0, "est: SC-70-5 (STLQ020C33R)"),   # OLD: HSNT-4 1×1 est 60
    "QMAIN": (20.0, "est: DFN2020MD-6"),
    "R_BAT1_ISO": (60.0, "est: 0603/0805 thick film"),
    "Q_XV_PA_SW": (40.0, "est: SOT-23F"),
    "U_FIN1": (15.0, "est: QFN with EP"),
}
# Package footprint (mm × mm) for the spreading term
FOOTPRINT_MM: dict[str, tuple[float, float]] = {
    "U_MPU": (10, 10), "U_DDR": (8, 14), "U_AWR": (15, 15), "U_PMIC": (6.5, 6.5),
    "U_COMP_BOOST": (5, 3), "U_PWR": (2, 1.5), "U_AWR_BUCK12": (2, 1.5),
    "U_AWR_LDO18": (2, 1.5), "U_CAM_BUCK_VCORE": (2, 1.5), "U_AWR_BUCK13": (0.8, 1.2),
    "U_CAM": (8.9, 10.3), "U_WBA": (4, 4), "U_LR": (5, 5), "Y_LR_TCXO_MEMS": (5, 3.2),
    "U_XV_LO": (5, 5), "U_XV_MIX": (3, 2), "U_XV_PA": (3, 3), "U_FIN_MCU": (5, 5),
    "U_IMU1": (2.5, 3), "U_NAND_A": (6, 8), "U_ACTIVATE_BOOST": (3, 3.5), "U_AON_LDO": (2, 1.25),
    "QMAIN": (2, 2), "R_BAT1_ISO": (1.6, 0.8), "Q_XV_PA_SW": (2.9, 1.6), "U_FIN1": (4, 4),
}


def theta_spread(ref: str) -> float:
    """Footprint → board spreading resistance (K/W): a disc source of the
    package's equivalent radius on the tile (κ_r · t), edge at R_BOARD.
    P/(2π k t) · (ln(R/a) − ½) — the board's own mean rise comes from the FV
    model, this is the extra under the part."""
    w, h = FOOTPRINT_MM.get(ref, (2.0, 2.0))
    a = math.sqrt(w * h / math.pi) * 1e-3
    return max(math.log(BOARD_R_M / a) - 0.5, 0.0) / (2 * math.pi * K_BOARD_R * BOARD_T_M)


def hot_spots(board_rise: dict, parts: dict) -> list:
    """[(ref, P, board, board_max_rise, local_rise, total_rise)] — total is the
    junction (or, for a case-rated part, the case ≈ junction here) rise."""
    out = []
    for ref, p in sorted(parts.items(), key=lambda kv: -kv[1]):
        board = _BOARD_OF_PART.get(ref)
        b = board_rise.get(board, (0.0, 0.0))[1]
        th = THETA_JB.get(ref, (30.0, "default"))[0] + theta_spread(ref)
        out.append((ref, p, board, b, p * th, b + p * th))
    return out


_BOARD_OF_PART = {s.ref: s.board for s in (*LOAD_SITES.values(), *CONVERTER_SITES.values()) if s.ref}
_BOARD_OF_PART.update({"R_BAT1_ISO": "power_board", "QMAIN": "power_board"})


# ── limits + the audit ─────────────────────────────────────────────────────

# ref → (T max °C, kind, board, source). kind: "TJ" junction (compared with the
# part's own hot-spot rise), "TC" case (≈ junction here: conservative),
# "TA" ambient (compared with the hottest point of its board: inside potting
# the part's ambient is the board / potting around it), "MAT" a material
# group ("potting", "holder"). Filled from the datasheets (thermal audit
# 2026-11-27); parts not listed are rated above every rise found.
LIMITS: dict[str, tuple[float, str, str, str]] = {
    # materials
    "potting": (POTTING_T_MAX_C, "MAT", "potting", "Henkel 1090 SI CAT 23LV TDS: operating −65…+105 °C"),
    "cells": (85.0, "MAT", "holder", "TLM-1520HPM Rev A: operating −40…+85 °C"),
    # junction / case rated
    "U_MPU": (125.0, "TJ", "companion_compute", "DS14285: '3' = −40 < TJ < +125 °C"),
    "U_DDR": (105.0, "TC", "companion_compute", "MT41K AAT: TC −40…105 °C; > 85 °C needs 2× refresh"),
    "U_AWR": (125.0, "TJ", "radar_module", "AWR1843AOP DS: TJ 125 °C"),
    "U_CAM": (85.0, "TJ", "camera_module", "VB1943 DS: TJ −30…+85 °C (functional)"),
    "U_COMP_BOOST": (125.0, "TJ", "power_board", "LTC3124E: TJ 125 °C"),
    "U_ACTIVATE_BOOST": (125.0, "TJ", "power_board", "TPS61178: TJ −40…125 °C recommended"),
    "U_PWR": (125.0, "TJ", "power_board", "TPS62822: TJ 125 °C"),
    "U_AWR_BUCK12": (125.0, "TJ", "radar_module", "TPS62822: TJ 125 °C"),
    "U_AWR_BUCK13": (125.0, "TJ", "radar_module", "TPS62088: TJ 125 °C"),
    "U_CAM_BUCK_VCORE": (125.0, "TJ", "camera_module", "TPS62822: TJ 125 °C"),
    # ambient rated: 105 °C
    "U_PMIC": (105.0, "TA", "power_board", "STPMIC25: TA −40…105 °C"),
    "U_WBA": (105.0, "TA", "wakeup_board", "STM32WBA55..I7: TA 105 °C"),
    "Y_LR_TCXO_MEMS": (105.0, "TA", "wakeup_board", "SiT5356 'E': −40…105 °C"),
    # heat sourcing 2026-11-28 (rounds 36-39, availability/decisions.csv)
    "U_NAND_A": (105.0, "TA", "companion_compute", "MT29F4G01..AAT (T-PBGA-24): TA −40…105 °C"),
    "Y_MPU_HSE": (105.0, "TA", "companion_compute", "DSC1001DL2: L = −40…105 °C"),
    "Y_MPU_LSE": (105.0, "TA", "companion_compute", "SiT1630AE: E = −40…105 °C"),
    "Y_WBA_HSE": (105.0, "TA", "wakeup_board", "DSC1001CL5: L = −40…105 °C"),
    "Y_CAM_EXTCLK": (105.0, "TA", "camera_module", "DSC1001CL1: L = −40…105 °C"),
    "D_IR_TX": (105.0, "TA", "radar_module", "VSMB1940ITX01: −40…105 °C (Tj 110)"),
    "CBAT1_1": (105.0, "TA", "power_board", "C2012X6S1A226M X6S: −55…105 °C"),
    "U_AON_LDO": (125.0, "TA", "wakeup_board", "STLQ020C33R: −40…125 °C"),
    "U_AWR_FLASH": (105.0, "TA", "radar_module", "IS25LP080D-JKLE: E = −40…105 °C"),   # OLD: MX25V8035FM1Q 125
    "COUT1_1": (125.0, "TA", "power_board", "C1608X7T1A106M X7T: −55…125 °C"),
    # ambient rated: 85 °C
    "U_LR": (85.0, "TA", "wakeup_board", "LR2021: TA −40…85 °C (TJ 105)"),
    "U_ANTSW_S1": (85.0, "TA", "wakeup_board", "BGS12P2L6: TA −40…85 °C"),
    "U_LR_DTC1": (85.0, "TA", "wakeup_board", "PE64904: −40…85 °C"),
    "U_IMU1": (85.0, "TA", "activation_interface", "ISM330DLC: −40…85 °C"),
    "U_HACC": (85.0, "TA", "activation_interface", "H3LIS331DL: −40…85 °C"),
    "U_MAG": (85.0, "TA", "activation_interface", "BMM350: −40…85 °C"),
    "U_FIN_MCU": (85.0, "TA", "activation_interface", "STM32U545..6: TA −40…85 °C"),
    "U_MAG_WAKE": (85.0, "TA", "activation_interface", "DRV5032AJ: TA −40…85 °C"),
    "U_MAG_SHELF": (85.0, "TA", "activation_interface", "RR123: −40…85 °C"),
    "U_COMP_PZ": (85.0, "TA", "aft_end_board", "MAX9064: −40…85 °C"),
    "T_XV_IF": (85.0, "TA", "wakeup_board", "NCS1-292+: −40…85 °C"),
    "U_XV_LO": (85.0, "TA", "wakeup_board", "ADF4351: −40…85 °C"),
    "U_QPD": (85.0, "TA", "qpd_module", "MT03-092: −40…85 °C (QP50-6 obsolete)"),
}


def _rise_of(ref: str, kind: str, board: str, stats: dict, spots: dict) -> float:
    if kind == "MAT":
        return stats[board][1]
    if kind in ("TJ", "TC") and ref in spots:
        return spots[ref]
    return stats.get(board, (0.0, 0.0))[1]


def run_scenario(payload: str, name: str, rib: Rib | None = RIB_COPPER) -> dict:
    """One scenario → {boards, spots, allowed, binding}. Rises in K above the
    sink; allowed = limit − rise (the hottest sink the part tolerates)."""
    hr = heat_map(ready_loads(), payload)
    hd = heat_map(descent_loads(), payload)
    bench_rib = rib
    if rib is not None and not name.startswith("bench"):
        rib = dataclasses.replace(rib, plate_ext_r=None)     # the plate's heatsink is a bench fixture
    if name == "ready_in_barrel":
        g = build_grid(payload, h_side=H_IN_BARREL, rib=rib)
        rise, hm = steady(g, heat_vector(g, hr.boards)), hr
    elif name == "descent_90s":
        g0 = build_grid(payload, h_side=H_IN_BARREL, rib=rib)
        t0 = steady(g0, heat_vector(g0, hr.boards))
        g = build_grid(payload, h_side=H_DESCENT, rib=rib)
        q = heat_vector(g, hd.boards)
        rise, hm = transient(g, lambda t: q, 90.0, 0.5, t0), hd
    elif name == "bench_ready":
        g = build_grid(payload, h_side=H_FREE_AIR, rib=bench_rib)
        rise, hm = steady(g, heat_vector(g, hr.boards)), hr
    elif name == "bench_full_load":
        g = build_grid(payload, h_side=H_FREE_AIR, rib=bench_rib)
        rise, hm = steady(g, heat_vector(g, hd.boards)), hd
    else:
        raise KeyError(name)
    stats = group_stats(g, rise)
    spots = {ref: tot for ref, *_x, tot in hot_spots(stats, hm.parts)}
    allowed = {}
    for ref, (tmax, kind, board, _src) in LIMITS.items():
        if board in PAYLOADS and board != payload:
            continue
        allowed[ref] = tmax - _rise_of(ref, kind, board, stats, spots)
    binding = min(allowed.items(), key=lambda kv: kv[1])
    return dict(boards=stats, spots=spots, parts_w=hm.parts, p_pack_w=hm.p_pack_w,
                allowed=allowed, binding=binding)


SCENARIOS = ("ready_in_barrel", "descent_90s", "bench_ready", "bench_full_load")


def audit(payloads=PAYLOADS, rib: Rib | None = RIB_COPPER) -> dict:
    return {"scenarios": {p: {s: run_scenario(p, s, rib) for s in SCENARIOS} for p in payloads}}


def minutes_to_limit(payload: str = "radar_module", t_room_c: float = 25.0,
                     t_end_s: float = 7200.0, rib: Rib | None = RIB_COPPER) -> tuple[str, float] | None:
    """Bench, full (descent) load from cold in free air: the first part to hit
    its limit and when (s). None if nothing does within t_end_s."""
    hd = heat_map(descent_loads(), payload)
    g = build_grid(payload, h_side=H_FREE_AIR, rib=rib)
    q = heat_vector(g, hd.boards)
    T_ = np.zeros(len(g.C))
    dt = 5.0
    lu = spla.splu((sp.diags(g.C / dt) + g.G).tocsc())
    for k in range(1, int(t_end_s / dt) + 1):
        T_ = lu.solve(g.C / dt * T_ + q)
        stats = group_stats(g, T_)
        local = {ref: p * (THETA_JB.get(ref, (30.0, ""))[0] + theta_spread(ref))
                 for ref, p in hd.parts.items()}
        for ref, (tmax, kind, board, _s) in LIMITS.items():
            if board in PAYLOADS and board != payload:
                continue
            r = stats[board][1] if kind in ("MAT", "TA") or ref not in local else \
                stats.get(board, (0, 0))[1] + local[ref]
            if t_room_c + r >= tmax:
                return ref, k * dt
    return None


def main() -> None:
    r = audit()
    for payload, sc in r["scenarios"].items():
        print(f"\n######## {payload}")
        for name, res in sc.items():
            ref, ta = res["binding"]
            print(f"\n== {name}: {res['p_pack_w']:.2f} W from the cells; "
                  f"hottest allowed sink {ta:.0f} °C (set by {ref})")
            for k, (m, x) in sorted(res["boards"].items(), key=lambda kv: -kv[1][1])[:8]:
                print(f"   {k:22s} rise mean {m:6.1f}  max {x:6.1f} K")
            worst = sorted(res["allowed"].items(), key=lambda kv: kv[1])[:6]
            print("   tightest:", ", ".join(f"{k} {v:.0f} °C" for k, v in worst))
    hit = minutes_to_limit()
    if hit:
        print(f"\nbench, radar tower at full load from 25 °C: {hit[0]} reaches its limit after "
              f"{hit[1] / 60:.1f} min")
    print("\n######## copper alignment / heat rib variants")
    for label, rib in RIB_VARIANTS.items():
        for payload in ("radar_module", "camera_module"):
            d = run_scenario(payload, "descent_90s", rib)
            b = run_scenario(payload, "bench_full_load", rib)
            hit = minutes_to_limit(payload, rib=rib) if b["binding"][1] < 25.0 else None
            bench = (f"bench continuous to {b['binding'][1]:.0f} °C room" if b["binding"][1] >= 25.0
                     else f"bench limit after {hit[1] / 60:.0f} min at 25 °C" if hit else "bench > 2 h")
            print(f"   {label:44s} {payload[:6]}: descent hot end {d['binding'][1]:5.1f} °C "
                  f"({d['binding'][0]}); {bench}")


if __name__ == "__main__":
    main()
