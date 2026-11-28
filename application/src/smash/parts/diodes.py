"""Discrete diode factories (Schottky, signal, TVS).

Every value transcribed from per-part ground-truth in
`parts/sources/<PN>/`.
"""

from __future__ import annotations

from smash.state import Chip, Pin, Pad, Footprint
from smash.parts._chip_mass import WEIGHT_G_SOT
from smash.parts._artifacts import (
    pads_from_kicad_mod, outline_polygon, build_pins, src, datasheet_ref,
)
from smash.parts._slug import canonical_id


# ═════════════════════════════════════════════════════════════════════════
# onsemi MBRS340T3G — 3 A, 40 V Schottky power rectifier, SMC package
# ═════════════════════════════════════════════════════════════════════════

_MBRS340T3G_NOTE = """\
Datasheet extras (onsemi MBRS320T3G/MBRS330T3G/MBRS340T3G family,
MBRS340T3/D, Aug 2021 rev 15).

Family voltage variants (datasheet p1 ordering table):
  MBRS320T3G   :  20 V (V_RRM)
  MBRS330T3G   :  30 V
  MBRS340T3G   :  40 V   <-- this factory
  SBRS8320T3G  :  20 V, AEC-Q101 + PPAP (automotive)
  SBRS8340T3G  :  40 V, AEC-Q101 + PPAP (automotive)
  NRVBS330T3G  :  30 V, AEC-Q101 + PPAP (automotive)
>>> For AEC-Q101 paths, use SBRS8340T3G — same die, automotive qual.

Maximum Ratings (p2):
  V_RRM peak repetitive reverse voltage : 40 V  (this is the 40R variant)
  I_F(AV) average rectified forward current : 3.0 A @ T_L=110 °C
                                              4.0 A @ T_L=105 °C
  I_FSM non-repetitive peak surge (half-wave, 60 Hz, 1 cycle) : 80 A
  T_J operating junction : -65 to +150 °C
  ISO 7637 Pulse #1 (100 V, 10 W) : 5000 pulses
  ESD MM : > 400 V (Class C)
  ESD HBM: > 8000 V (Class 3B)

Thermal:
  R_θJL junction-to-lead : 11 °C/W

Electrical (T_J=25 °C, p2):
  V_F forward voltage max : 0.50 V @ I_F=3.0 A
  I_R reverse current max : 2.0 mA @ rated V_R (25 °C)
                            20 mA @ rated V_R (100 °C)
  Typical capacitance @ V_R=0 : 658 pF (datasheet p3 Fig 5)

Mechanical (p1):
  Package : SMC 2-LEAD (Case 403AC, JEDEC DO-214AB)
  Body : epoxy, molded; UL 94 V-0
  Weight : 217 mg (approximate)
  Polarity : polarity band on plastic body indicates CATHODE lead
  Cathode lead temp for soldering : 260 °C max for 10 s
  MSL : MSL 1
  ESD : MM Class C, HBM Class 3B (datasheet p1 Mechanical Char)
  Lead finish : Pb-Free, Halogen Free/BFR Free, RoHS Compliant
  >>> WEIGHT IS STATED in datasheet — 217 mg / 0.217 g
"""


def _mbrs340_smc_footprint() -> Footprint:
    """SMC 2-LEAD package per SamacSys DIOM8059X261N.kicad_mod.

    Pads at (±3.45, 0), 2.25 × 3.15 mm each. Body 7.95 × 5.9 ×
    2.61 mm. The SamacSys IPC naming DIOM8059X261N translates to
    DIO (diode), Molded (M), body 8059 (8.0×5.9 mm), X261N (2.61 mm
    height).
    """
    return Footprint(
        name="DIOM8059X261N",
        package_class="SMC (DO-214AB)",
        pads=[
            # Pinmap: pin 1=K, pin 2=A.
            Pad(num="1", position_mm=(-3.45, 0.0),
                size_mm=(2.25, 3.15), shape="rect", layer="F.Cu"),
            Pad(num="2", position_mm=(+3.45, 0.0),
                size_mm=(2.25, 3.15), shape="rect", layer="F.Cu"),
        ],
        body_outline=[
            (-3.975, -2.95), (3.975, -2.95),
            (3.975, 2.95), (-3.975, 2.95),
        ],
        courtyard=[
            (-4.825, -3.375), (4.825, -3.375),
            (4.825, 3.375), (-4.825, 3.375),
        ],
        pitch_mm=None,                # 2-lead, no array pitch
        size_mm=(7.95, 5.90),
        height_mm=2.61,
        model_3d_path="application/src/smash/parts/sources/MBRS340T3G/MBRS340T3G.stp",
        source="samacsys",
        note=(
            "SMC package, JEDEC DO-214AB. Polarity band on body marks "
            "cathode = pin 1."
        ),
    )


def add_mbrs340t3g(design, ref: str, **overrides) -> Chip:
    """onsemi MBRS340T3G — Schottky power rectifier, V_RRM=40 V,
    I_F(AV)=3 A @ T_L=110 °C, V_F=0.50 V max @ 3 A, SMC (DO-214AB)
    package.

    For automotive use, switch to SBRS8340T3G (same die, AEC-Q101 + PPAP).
    """
    fields = dict(
        manf="onsemi",
        manf_pn="MBRS340T3G",
        canonical_id="mbrs340t3g",
        name="MBRS340T3G",
        value="MBRS340T3G",
        description=(
            "Schottky power rectifier, V_RRM=40 V, I_F(AV)=3 A "
            "@ T_L=110 °C, V_F=0.50 V max @ 3 A, SMC"
        ),
        datasheet="application/src/smash/parts/sources/MBRS340T3G/MBRS340T3G.pdf",
        fab_country=None, currency=None, price_1pc=None, price_20kpc=None,
        # Weight is stated in this datasheet — populate.
        weight_g=0.217,
        standards=[
            "RoHS",
            "Pb-Free",
            "Halogen-Free",
            "BFR-Free",
            "UL 94 V-0",
            "MSL 1",
            "ISO 7637 Pulse #1 (5000 pulses)",
            "ESD MM Class C (>400 V)",
            "ESD HBM Class 3B (>8000 V)",
        ],
        eccn=None, itar=None,
        package="SMC (DO-214AB)",
        size_mm=(7.95, 5.90),
        height_mm=2.61,
        temp_range_c=(-65, 150),    # T_J operating
        body_material="epoxy mold compound (UL 94 V-0)",
        lead_material=None,         # not stated, "corrosion-resistant external surfaces"
        voltage_rating_v=40.0,      # V_RRM
        i_rms_a=3.0,                # I_F(AV) @ T_L=110 °C
        power_rating_w=None,        # see datasheet Fig 6 (depends on duty)
        rth_jc_cw=None,
        rth_ja_cw=None,             # only R_θJL stated (11 °C/W)
        tj_max_c=150.0,
        pins=[
            # Pinmap.txt + datasheet polarity band: pin 1=K (cathode), pin 2=A
            Pin(num="1", name="K", aliases=["Cathode"], type="io"),
            Pin(num="2", name="A", aliases=["Anode"],   type="io"),
        ],
        footprint=_mbrs340_smc_footprint(),
        note=_MBRS340T3G_NOTE,
    )
    fields.update(overrides)
    return design.add_chip(ref=ref, **fields)


def add_mbrs540t3g(design, ref: str, **overrides) -> Chip:
    """onsemi MBRS540T3G — Schottky power rectifier, V_RRM=40 V, I_F(AV)=5 A,
    V_F=0.50 V max @ 5 A (T_C=25 °C), SMC (DO-214AB). The 5 A sibling of the
    MBRS340 (same SMC package), sized to the battery/eFuse path so a depot USB-C
    can run the FULL unit by ORing VBUS into BAT_PROT.

    For automotive use, switch to NRVBS540T3G (same die, AEC-Q101)."""
    base = "MBRS540T3G"
    fp_mod = src(base, "DIOM7958X256N.kicad_mod")
    fields = dict(
        manf="onsemi", manf_pn="MBRS540T3G",
        canonical_id=canonical_id("MBRS540T3G"),
        name="MBRS540T3G", value="MBRS540T3G",
        description=(
            "Schottky power rectifier, V_RRM=40 V, I_F(AV)=5 A, "
            "V_F=0.50 V max @ 5 A, SMC"
        ),
        datasheet=datasheet_ref(base, f"{base}.pdf"),
        weight_g=0.217,            # datasheet: 217 mg
        standards=["RoHS", "Pb-Free", "Halogen-Free", "BFR-Free",
                   "UL 94 V-0", "MSL 1"],
        package="SMC (DO-214AB)",
        size_mm=(7.95, 5.90), height_mm=2.56,
        temp_range_c=(-65, 150),   # T_J operating
        body_material="epoxy mold compound (UL 94 V-0)",
        voltage_rating_v=40.0,     # V_RRM
        i_rms_a=5.0,               # I_F(AV)
        tj_max_c=150.0,
        pins=[
            Pin(num="1", name="K", aliases=["Cathode"], type="io"),
            Pin(num="2", name="A", aliases=["Anode"],   type="io"),
        ],
        footprint=Footprint(
            name="DIOM7958X256N", package_class="SMC (DO-214AB)",
            pads=pads_from_kicad_mod(fp_mod),
            body_outline=outline_polygon(fp_mod, "F.Fab"),
            courtyard=outline_polygon(fp_mod, "F.CrtYd"),
            # Height is load-bearing: spacer-gap sizing reads it from the
            # FOOTPRINT, and a two-terminal IPC name (…X256N, no pin-count
            # field) does not parse, so without this the chain silently
            # falls back to its 2.0 mm assumption for a 2.56 mm part.
            size_mm=(7.95, 5.90), height_mm=2.56,
            model_3d_path=datasheet_ref(base, f"{base}.stp"),
            source="samacsys",
        ),
        note=(
            "5 A sibling of the MBRS340 (same SMC package). The depot USB-C ORs "
            "VBUS into BAT_PROT through this diode (Q_ISO's ideal-diode reverse-"
            "blocks the primary cells), so it's rated to the pack limit to run the full unit. "
            "Automotive: NRVBS540T3G (AEC-Q101)."
        ),
    )
    fields.update(overrides)
    return design.add_chip(ref=ref, **fields)


_PMEG040V050EPE_QZ_NOTE = """\
Datasheet extras (Nexperia PMEG040V050EPE, product data sheet 15 July 2024).

Ordering: the "-QZ" suffix is Nexperia PACKING only — per their FAQ, "the
suffix at the end of the part number refers to the packing method. There is
no difference in function or material composition between the variants."
Same die, same CFP15B, same AEC-Q101 qualification as the bare type number.

Limiting values (Table 5):
  V_R   reverse voltage (Tj = 25 °C)                    : 40 V
  I_F   forward current (δ = 1; Tsp ≤ 171 °C)           : 7 A
  I_F(AV) average forward current
        (δ = 0.5; f = 20 kHz; square; Tsp ≤ 172 °C)     : 5 A
  I_FSM non-repetitive peak (half sine, tp = 8.3 ms)    : 120 A
  P_tot total power dissipation (Tamb ≤ 25 °C)          : 1.66 W standard
                                                          2.15 W (1 cm² cathode pad)
  T_j   junction temperature                            : 175 °C
  T_amb / T_stg                                         : -55…175 / -65…175 °C

Thermal (Table 6):
  Rth(j-a)  free air, standard footprint                : 90 K/W
            with a 1 cm² cathode mounting pad           : 70 K/W
  Rth(j-sp) junction to solder point                    : 3 K/W

Characteristics (Tj = 25 °C, pulsed):
  V_F @ I_F = 1 A                                       : 360 typ / 420 max mV
  V_F @ I_F = 3 A                                       : 425 typ / 490 max mV
  V_F @ I_F = 5 A                                       : 475 typ / 520 max mV
  I_R @ V_R = 40 V                                      : 30 typ / 120 max µA

Mechanical:
  Package : CFP15B (SOT1289B), a.k.a. TO-277 / 3-PowerDFN — clip-bond,
            thermally enhanced ULTRA-THIN SMD; 3 leads, 2.13 mm pitch
  Body    : 5.8 × 4.3 × 0.95 mm; overall height 1.1 mm max
  Pinning : 1 = A (anode), 2 = A (anode), 3 = K (cathode, the clip pad)

Why this part (2026-09-02): it replaced the MBRS540T3G as D_BOOST_COMP.
Same 40 V / 5 A envelope and essentially the same forward drop (520 vs
500 mV max at 5 A), but 1.1 mm tall instead of 2.56 mm — the SMC body was
the one part on power_board's top face that pushed the power↔companion
spacer past what the rest of the gap needs. Also lower reverse leakage
(120 µA vs 0.3 mA max at rated V_R), 175 °C T_j instead of 150 °C, and
AEC-Q101 out of the box (MBRS540T3G needs the NRVBS540T3G sibling for that).
Surge is lower (120 A vs 190 A I_FSM), which is irrelevant for a DC-DC
rectifier that never sees a mains half-cycle.
"""


def add_pmeg040v050epe_qz(design, ref: str, **overrides) -> Chip:
    """Nexperia PMEG040V050EPE-QZ — low-V_F Schottky barrier rectifier,
    V_RRM=40 V, I_F(AV)=5 A, V_F=520 mV max @ 5 A, CFP15B (SOT1289B),
    1.1 mm max height. AEC-Q101.

    The flat, clip-bond alternative to the MBRS540T3G in the same 40 V/5 A
    envelope — see the note for why the height matters to spacer sizing."""
    pn = "PMEG040V050EPE-QZ"
    fp_mod = src(pn, "PMEG040V050EPEQZ.kicad_mod")
    fields = dict(
        manf="Nexperia", manf_pn=pn, canonical_id=canonical_id(pn),
        name=pn, value=pn,
        description=(
            "Schottky barrier rectifier, low V_F, V_RRM=40 V, "
            "I_F(AV)=5 A, V_F=520 mV max @ 5 A, CFP15B (1.1 mm)"
        ),
        datasheet=datasheet_ref(pn, f"{pn}.pdf"),
        standards=["AEC-Q101", "RoHS", "Pb-Free", "Halogen-Free"],
        package="CFP15B (SOT1289B)",
        size_mm=(5.80, 4.30), height_mm=1.10,
        temp_range_c=(-55, 175),      # T_j operating
        body_material="epoxy mold compound",
        voltage_rating_v=40.0,        # V_R
        i_rms_a=5.0,                  # I_F(AV)
        power_rating_w=1.66,          # P_tot, standard footprint, Tamb ≤ 25 °C
        tj_max_c=175.0,
        pins=build_pins(
            src(pn, f"{pn}.kicad_sym"),
            types={"A_1": "io", "A_2": "io", "K": "io"},
            aliases={"A_1": ["A", "Anode"], "A_2": ["A", "Anode"],
                     "K": ["Cathode"]},
        ),
        footprint=Footprint(
            name="PMEG040V050EPEQZ", package_class="CFP15B (SOT1289B)",
            pads=pads_from_kicad_mod(fp_mod),
            body_outline=outline_polygon(fp_mod, "F.Fab"),
            courtyard=outline_polygon(fp_mod, "F.CrtYd"),
            pitch_mm=2.13,
            # SamacSys names this footprint after the part, not IPC-7351,
            # so the name carries no height field — set it explicitly or
            # spacer sizing falls back to its 2.0 mm assumption.
            size_mm=(5.80, 4.30), height_mm=1.10,
            model_3d_path=datasheet_ref(pn, f"{pn}.stp"),
            source="samacsys",
        ),
        note=_PMEG040V050EPE_QZ_NOTE,
    )
    fields.update(overrides)
    return design.add_chip(ref=ref, **fields)


# ═════════════════════════════════════════════════════════════════════════
# Infineon BAT64-06-TP — dual Schottky diode, common-anode, SOT-23
# ═════════════════════════════════════════════════════════════════════════

def add_bat64_06_tp(design, ref: str, **overrides) -> Chip:
    """Infineon BAT64-06-TP — dual Si Schottky diode, common-anode
    configuration, V_R=40 V, I_F=250 mA, AEC-Q101 qualified, SOT-23.

    The '-TP' suffix indicates Tape & Pack (loose ammunition-pack
    packing, vs '-TR' tape-and-reel). Same die / footprint as -TR."""
    pn = "BAT64-06-TP"
    fp_mod = src(pn, "SOT95P237X125-3N.kicad_mod")
    fields = dict(
        manf="Infineon", manf_pn=pn, canonical_id=canonical_id(pn), name=pn, value=pn,
        description=(
            "Dual Si Schottky diode, common anode, V_R=40 V, "
            "I_F=250 mA, AEC-Q101, SOT-23 (Tape & Pack)"
        ),
        datasheet=datasheet_ref(pn, "BAT64-04_06(SOT-23).pdf"),
        package="SOT-23",
        weight_g=WEIGHT_G_SOT["SOT-23"],  # SOT-23 typical (3.0×1.4×1.0 epoxy)
        temp_range_c=(-55, 150),
        voltage_rating_v=40.0,        # V_R per datasheet
        i_rms_a=0.250,                # I_F continuous
        standards=[
            "AEC-Q101",
            "RoHS", "Pb-Free",
        ],
        pins=build_pins(src(pn, f"{pn}.kicad_sym")),
        footprint=Footprint(
            name="SOT95P237X125-3N", package_class="SOT-23",
            pads=pads_from_kicad_mod(fp_mod),
            body_outline=outline_polygon(fp_mod, "F.Fab"),
            courtyard=outline_polygon(fp_mod, "F.CrtYd"),
            pitch_mm=0.95,
            model_3d_path=datasheet_ref(pn, f"{pn}.stp"),
            source="samacsys",
        ),
        note=(
            "Infineon BAT64-06 = dual Schottky, common-anode "
            "configuration. Pin 3 is the common anode; pins 1, 2 are "
            "separate cathodes (K1, K2). Used for bias isolation, "
            "polarity protection, and clamping. The -TP variant uses "
            "Tape & Pack (loose pack) packaging; switch to -TR for "
            "tape-and-reel.\n\n"
            "Same datasheet covers BAT64, BAT64-02, BAT64-04, BAT64-05, "
            "and BAT64-06 (different diode configurations in identical "
            "SOT-23 packages — see datasheet p1 marking table)."
        ),
    )
    fields.update(overrides)
    return design.add_chip(ref=ref, **fields)


# ═════════════════════════════════════════════════════════════════════════
# Infineon BAS40-02L — 40 V / 120 mA Schottky, TSLP-2-1 (1.0 × 0.6 × 0.39)
# ═════════════════════════════════════════════════════════════════════════

def add_bas40_02l(design, ref: str, **overrides) -> Chip:
    """Infineon BAS40-02L (BAS4002LE6327XTMA1) — Si Schottky, V_R = 40 V,
    I_F = 120 mA, I_FSM = 200 mA (t ≤ 10 ms), V_F ≤ 1.0 V @ 40 mA, I_R ≤ 1 µA
    @ 30 V, P_tot 250 mW, leadless TSLP-2-1 (1.0 × 0.6 × 0.4 (+0.1) mm),
    marking "FF". Not AEC-Q101 (datasheet BAS40.../BAS140W, 2013-01-11).

    (2026-11-20) Steering diode of the 4 × 4 parachute-restraint MATRIX: one in
    series with each nichrome wire (anode = its row line, cathode = its wire
    tab), on aft_end_board's TOP face in the holder floor's annular pocket.
    A wire draws ~20–120 mA for ~5 ms (≤ I_F, ≤ I_FSM); unselected columns
    float up to the 33 V rail (< V_R 40 V).

    Footprint = the datasheet's TSLP-2-1 recommended land pattern (p.14):
    two 0.6 × 0.35 mm copper pads, 0.3 mm gap (0.65 mm pitch); solder mask
    0.6 × 1.0 mm over both. Pin 1 = CATHODE (cathode marking at pin 1)."""
    pn = "BAS40-02L"
    pads = [Pad(num="1", position_mm=(-0.325, 0.0), size_mm=(0.35, 0.6), shape="rect", layer="F.Cu"),
            Pad(num="2", position_mm=(0.325, 0.0), size_mm=(0.35, 0.6), shape="rect", layer="F.Cu")]
    fp = Footprint(name="Infineon_TSLP-2-1", package_class="TSLP-2-1 (1.0 × 0.6 mm)",
                   pads=pads, size_mm=(1.0, 0.6), height_mm=0.5, pitch_mm=0.65,
                   source="Infineon BAS40 datasheet p.14 (TSLP-2-1 recommended footprint)")
    fp.ensure_courtyard_clearance()
    fields = dict(
        manf="Infineon", manf_pn="BAS4002LE6327XTMA1", canonical_id=canonical_id(pn),
        name=pn, value=pn,
        description="Schottky diode, V_R=40 V, I_F=120 mA, I_FSM=200 mA (≤10 ms), TSLP-2-1",
        datasheet=datasheet_ref(pn, f"{pn}.pdf"),
        standards=["RoHS", "Pb-Free"],
        package="TSLP-2-1", size_mm=(1.0, 0.6), height_mm=0.5,
        temp_range_c=(-55, 150),
        voltage_rating_v=40.0, i_rms_a=0.12, power_rating_w=0.25, tj_max_c=150.0,
        pins=[Pin(num="1", name="K", type="passive"), Pin(num="2", name="A", type="passive")],
        footprint=fp,
        note="Parachute-matrix steering diode. Pin 1 = cathode (datasheet p.14).",
    )
    fields.update(overrides)
    return design.add_chip(ref=ref, **fields)


def add_bas3005s_02lrh(design, ref: str, **overrides) -> Chip:
    """Infineon BAS3005S-02LRH — low-VF Si Schottky, V_R = 30 V, I_F = 0.5 A
    (T_S ≤ 132 °C), I_FSM = 2 A (t ≤ 10 ms), V_F ≤ 420 mV @ 200 mA, Tj 150 °C,
    C_T 10 pF, leadless TSLP-2-17 (1.0 × 0.6 × < 0.4 mm), marking "5A"
    (datasheet 2011-06-20).

    Steering diode of the 4 × 4 parachute-restraint MATRIX: one in series with
    each nichrome wire (anode = its row line, cathode = its wire tab), on
    aft_end_board's TOP face in the holder floor's pocket. A wire draws
    0.12–0.24 A (firmware-set cutter rail 7.8–15.8 V on ≈ 67 Ω) for ≈ 0.1–0.5 s
    — under I_F; unselected columns float up to ≤ 15.8 V (< V_R 30 V).
    OLD: 7.9–15.9 V (TPS61175 rail).

    Footprint = the datasheet's TSLP-2-17 foot print (p.5): two 0.6 × 0.35 mm
    copper pads, 0.3 mm gap (0.65 mm pitch). Pin 1 = CATHODE (cathode marking
    at pin 1) — the same land as the BAS40-02L's TSLP-2-1."""
    pn = "BAS3005S-02LRH"
    pads = [Pad(num="1", position_mm=(-0.325, 0.0), size_mm=(0.35, 0.6), shape="rect", layer="F.Cu"),
            Pad(num="2", position_mm=(0.325, 0.0), size_mm=(0.35, 0.6), shape="rect", layer="F.Cu")]
    fp = Footprint(name="Infineon_TSLP-2-17", package_class="TSLP-2-17 (1.0 × 0.6 mm)",
                   pads=pads, size_mm=(1.0, 0.6), height_mm=0.4, pitch_mm=0.65,
                   source="Infineon BAS3005S-02LRH datasheet p.5 (TSLP-2-17 foot print)")
    fp.ensure_courtyard_clearance()
    fields = dict(
        manf="Infineon", manf_pn=pn, canonical_id=canonical_id(pn), name=pn, value=pn,
        description="Schottky diode, V_R=30 V, I_F=0.5 A, I_FSM=2 A (≤10 ms), low V_F, TSLP-2-17",
        datasheet=datasheet_ref(pn, f"{pn}.pdf"),
        standards=["RoHS", "Pb-Free"],
        package="TSLP-2-17", size_mm=(1.0, 0.6), height_mm=0.4,
        temp_range_c=(-55, 150),
        voltage_rating_v=30.0, i_rms_a=0.5, tj_max_c=150.0,
        pins=[Pin(num="1", name="K", type="passive"), Pin(num="2", name="A", type="passive")],
        footprint=fp,
        note="Parachute-matrix steering diode. Pin 1 = cathode (datasheet p.5).",
    )
    fields.update(overrides)
    return design.add_chip(ref=ref, **fields)


def add_rb550asa_30fht2rb(design, ref: str, **overrides) -> Chip:
    """ROHM RB550ASA-30FHT2RB — AEC-Q101 Schottky, V_R = 30 V, I_O = 0.5 A,
    I_FSM = 1 A (60 Hz half-sine, one cycle), V_F ≤ 0.59 V @ 0.5 A,
    I_R ≤ 35 µA @ 30 V, Tj 150 °C, SOD-882 / DFN1006-2W (1.0 × 0.6 × ≤ 0.4 mm)
    with side-wettable flanks, marking M (data sheet 2023/04/14 Rev.002).

    Steering diode of the 4 × 4 parachute-restraint MATRIX: one in series with
    each nichrome wire (anode = its row line, cathode = its wire tab), on
    aft_end_board's TOP face in the holder floor's pocket. A wire draws
    0.12–0.24 A (firmware-set cutter rail 7.8–15.8 V on ≈ 67 Ω) for ≈ 0.1–0.5 s
    — under I_O; unselected columns float up to ≤ 15.8 V (< V_R 30 V). A
    shorted wire is cut by firmware within ms (FIRMWARE_RULES #44; OLD: #18,
    7.9–15.9 V TPS61175 rail), inside the
    1 A one-cycle I_FSM.

    Land (ROHM gives none): terminals b 0.50 × L 0.25 mm on e = 0.65 mm
    (p.5) → two 0.35 × 0.60 mm pads at ±0.325 mm (0.30 mm gap; 0.05 mm past
    each terminal end, 0.05 mm each side) — the same land as the TSLP-2 parts
    it replaces, so the aft_end floor pocket keeps its spacing. Pin 1 =
    CATHODE (bar-marked end, p.1)."""
    pn = "RB550ASA-30FHT2RB"
    pads = [Pad(num="1", position_mm=(-0.325, 0.0), size_mm=(0.35, 0.6), shape="rect", layer="F.Cu"),
            Pad(num="2", position_mm=(0.325, 0.0), size_mm=(0.35, 0.6), shape="rect", layer="F.Cu")]
    fp = Footprint(name="ROHM_DFN1006-2W", package_class="SOD-882 / DFN1006-2W (1.0 × 0.6 mm)",
                   pads=pads, size_mm=(1.0, 0.6), height_mm=0.4, pitch_mm=0.65,
                   source="ROHM RB550ASA-30FH data sheet p.5 (dimensions; land derived)")
    fp.ensure_courtyard_clearance()
    fields = dict(
        manf="ROHM", manf_pn=pn, canonical_id=canonical_id(pn), name=pn, value=pn,
        description="Schottky diode, V_R=30 V, I_O=0.5 A, I_FSM=1 A, AEC-Q101, SOD-882 (DFN1006-2W)",
        datasheet=datasheet_ref(pn, f"{pn}.pdf"),
        standards=["RoHS", "AEC-Q101"],
        package="DFN1006-2W", size_mm=(1.0, 0.6), height_mm=0.4,
        temp_range_c=(-55, 150),
        voltage_rating_v=30.0, i_rms_a=0.5, tj_max_c=150.0,
        pins=[Pin(num="1", name="K", type="passive"), Pin(num="2", name="A", type="passive")],
        footprint=fp,
        note="Parachute-matrix steering diode. Pin 1 = cathode (bar-marked end, data sheet p.1).",
    )
    fields.update(overrides)
    return design.add_chip(ref=ref, **fields)


# ═════════════════════════════════════════════════════════════════════════
# ST STPS1L60ZF — 60 V / 1 A low-drop power Schottky, SOD-123Flat (1.10 mm)
# ═════════════════════════════════════════════════════════════════════════

def add_stps1l60zf(design, ref: str, **overrides) -> Chip:
    """STMicroelectronics STPS1L60ZF — low-drop power Schottky rectifier,
    V_RRM = 60 V, I_F(AV) = 1 A, SOD-123Flat (3.5 × 1.6 mm, 1.10 mm max —
    IPC name SODFL3516X110N). Pin 1 = K, pin 2 = A (vendor symbol).

    (2026-11-20, user) Replaces the 2.56 mm MBRS540T3G (SMC) as the 33 V fire
    boost's rectifier D_ACTIVATE: 60 V gives the margin the 40 V flat parts
    lacked, 1 A ≫ the ≤ 0.28 A output, and it drops out of the tall-part
    group. ⚠ Confirm the assembly / test sites (no-Chinese-sites rule) and
    the repetitive peak current against the TPS61175 switch current."""
    pn = "STPS1L60ZF"
    fp_mod = src(pn, "SODFL3516X110N.kicad_mod")
    fields = dict(
        manf="STMicroelectronics", manf_pn=pn, canonical_id=canonical_id(pn),
        name=pn, value=pn,
        description="Low-drop power Schottky rectifier, V_RRM=60 V, I_F(AV)=1 A, SOD-123Flat (1.1 mm)",
        datasheet=None,
        standards=["RoHS", "Ecopack2"],
        package="SOD-123Flat", size_mm=(3.5, 1.6), height_mm=1.10,
        temp_range_c=(-40, 150),
        voltage_rating_v=60.0, i_rms_a=1.0,
        pins=build_pins(src(pn, f"{pn}.kicad_sym"),
                        types={"K": "io", "A": "io"},
                        aliases={"K": ["Cathode"], "A": ["Anode"]}),
        footprint=Footprint(
            name="SODFL3516X110N", package_class="SOD-123Flat",
            pads=pads_from_kicad_mod(fp_mod),
            body_outline=outline_polygon(fp_mod, "F.Fab"),
            courtyard=outline_polygon(fp_mod, "F.CrtYd"),
            pitch_mm=3.0, size_mm=(3.5, 1.6), height_mm=1.10,
            model_3d_path=datasheet_ref(pn, f"{pn}.stp"),
            source="samacsys",
        ),
        note="Fire-boost rectifier (D_ACTIVATE). Vendor library: SamacSys LIB_STPS1L60ZF (2021-11-04).",
    )
    fields.update(overrides)
    return design.add_chip(ref=ref, **fields)


# ═════════════════════════════════════════════════════════════════════════
# Nexperia PMEG6010CEJ — 60 V / 1 A Schottky, SOD323F (0.8 mm)
# ═════════════════════════════════════════════════════════════════════════

def add_pmeg6010cej(design, ref: str, **overrides) -> Chip:
    """Nexperia PMEG6010CEJ — 60 V / 1 A low-V_F Schottky rectifier, SOD323F
    (SC-90, 1.7 × 1.25 × 0.8 mm max — IPC SODFL2512X80N). Pin 1 = K, 2 = A.

    (2026-11-21, user) Drop-in for STPS1L60ZF (SOD-123Flat 3.5 × 1.6 × 1.1)
    at the same 60 V / 1 A rating: D_ACTIVATE (33 V boost, ≤ 0.28 A out) and
    the AWR buck catch diodes (0.35 A avg). ⚠ Nexperia assembly-site check."""
    pn = "PMEG6010CEJ"
    fp_mod = src(pn, "SODFL2512X80N.kicad_mod")
    fields = dict(
        manf="Nexperia", manf_pn=pn, canonical_id=canonical_id(pn), name=pn, value=pn,
        description="Schottky rectifier, V_R=60 V, I_F=1 A, low V_F, SOD323F (0.8 mm)",
        datasheet=None,
        standards=["RoHS"],
        package="SOD323F (SC-90)", size_mm=(1.7, 1.25), height_mm=0.80,
        temp_range_c=(-55, 150),
        voltage_rating_v=60.0, i_rms_a=1.0,
        pins=build_pins(src(pn, f"{pn}.kicad_sym"),
                        types={"K": "io", "A": "io"},
                        aliases={"K": ["Cathode"], "A": ["Anode"]}),
        footprint=Footprint(
            name="SODFL2512X80N", package_class="SOD323F",
            pads=pads_from_kicad_mod(fp_mod),
            body_outline=outline_polygon(fp_mod, "F.Fab"),
            courtyard=outline_polygon(fp_mod, "F.CrtYd"),
            pitch_mm=2.3, size_mm=(1.7, 1.25), height_mm=0.80,
            model_3d_path=datasheet_ref(pn, f"{pn}.stp"),
            source="samacsys",
        ),
        note="SamacSys LIB_PMEG6010CEJ v2.1 (2016-07-13).",
    )
    fields.update(overrides)
    return design.add_chip(ref=ref, **fields)
