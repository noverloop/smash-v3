# Layout EE notes

Maintained by hand in the repo root (`LAYOUT_EE_NOTES.md`); `export_unrouted.py`
copies it into every `Unrouted/<date>/` export with the export date and commit.
Footprint provenance (what to check before fab) is in **FOOTPRINT_REVIEW.md**
next to this file, generated from the design at export time.

## 0. Before you start — open design decisions

- **Nose USB-C (usb_nose, J_USB_C)** will change from the Same Sky UJ20
  (China origin) to **Hirose CX80B2-24P** (vertical, 24-pin, ~6.5 mm) once the
  Hirose drawing is in. Route the USB nose last / keep the connector area flexible.
- RF matching values on the S4 transverter (LO pad, PA supply choke, LNA match,
  4.4-5.0 GHz BPF + L-match) and the LR2021 HF match are **placeholders**: lay
  out the topology with 0402 pads; values come from bench tuning.

## 1. What is in this package

- `Smash.kicad_pro / .kicad_sch / .kicad_pcb` — the whole tower as one KiCad
  project: every board is a tile on one panel ("twin" of the stack). Open this.
- `footprints/`, `stackup.kicad_sym`, `3dmodels/`, `datasheets/` — project-local
  libraries (`${KIPRJMOD}` paths), so the folder is self-contained.
- `step/` — every board STEP (+ `_layered`), the spacer rings with their
  `_cam.md` (material / finish), battery holder + floor plate, sleeve, potting
  mould, and the full component stack (`stackup_components.step.zip`, zipped
  for GitHub's 100 MB limit).
- `FOOTPRINT_REVIEW.md` — footprint provenance list (see §4).
- `dev_board/` — the **dev board** KiCad project (`dev_board.kicad_pro`): the
  whole tower schematic on one flat 285 × 102 mm 8-layer board + the USB
  diagnostic section; its footprints, `fab/` (dev + production gerbers),
  `PANEL_NOTES.md`, the fixture collar STEP and its own `3dmodels/`. Its datasheet
  links point at the shared `../datasheets` (keep the folder structure when copying).
- The same folder is also next to it as `<date>.zip`.

### Importing into Altium (3D models)

Altium imports the KiCad files with **File » Import Wizard » KiCad Design
Files**, but its KiCad importer **does not bring footprint 3D models along** (two
dev-board imports, `${KIPRJMOD}` and plain relative paths: no models, and the
import log never mentions them). Add them with the script in this package:

1. Import the project, open the imported PcbDoc and **Design » Make PCB Library**.
2. With that PcbLib active: **File » Run Script… » `Attach3DModels.pas` »
   `RunAttach3DModels`** (the .pas is next to each project: export root for the
   tower, `dev_board/` for the dev board).
3. Pick that project's **`3D_MODEL_MAP_altium.txt`** — footprint → STEP in
   `3dmodels/` + KiCad's offset and rotation. The script embeds each STEP as a
   3D body (skips footprints that already have one) and reports attached /
   missing / unmatched (details in `Attach3DModels_log.txt`).
4. Save the PcbLib, then **Tools » Update PCB With All**.

⚠ First run is the test: check a few parts in 3D (key 3). If parts lie on their
side or upside down, flip `ROT_SIGN` at the top of the script (KiCad stores
model rotations with negated angles; the script assumes that), delete the added
bodies and run again. Footprints rotated about two axes are listed in the
summary — check those. Footprints with no STEP never had a vendor model
(FOOTPRINT_REVIEW.md); `3D_MODEL_MAP.csv` has the same data for manual
**Place » 3D Body**.

Stack (bottom → top): A aft_end_board · B-G battery spacers · H
activation_interface · I spacer · J wakeup_board · K spacer · L power_board ·
M spacer · N companion_compute · O spacer · P radar_module (or camera / QPD /
USB nose). Tiles are Ø34, 8-layer 2+4+2 HDI, 0.868 mm. Stack 39.2 mm (core /
radar / QPD), 39.7 mm with the camera nose.

## 2. Conventions (information, not enforced)

- **Antenna keep-outs are SILKSCREEN** ("ANT … KEEPOUT: NO COPPER r > …, all
  layers") on the boards next to the sleeve slot antennas — not copper
  keep-out zones. Please honour them in copper on every layer.
- **Spacer cut-outs are drawn on the silkscreen** of both neighbouring tiles
  (fold-mirrored). Keep face parts inside the drawn window and the spacer needs
  no re-mill. Gap heights are set by the tallest part pair across each gap,
  with a 3.0 mm minimum.
- **Matched height zone, power_board top ↔ companion_compute bottom** (drawn on
  **User.Comments**, both faces: the band r 9.0–14.5 mm). The power↔compute gap
  is 3.0 mm only if every facing pair of parts totals ≤ 2.7 mm. Inside the
  band, power_board top may carry parts up to 2.1 mm (L_BOOST_COMP,
  L_BOOST_COMP_B, L_ACTIVATE 2.1) and
  companion_compute bottom keeps to ≤ 0.6 mm. Outside the band, power_board top
  stays ≤ 1.75 mm (the compute bottom's 0.95 mm MPU/DDR decoupling sits within
  r 8.6). **The spacer is designed to 3.0 mm**: the parts as delivered still sit
  near the centre, over the compute decoupling — move them into the band.
- **MP25 JTDI (W3), dev board only, is pre-routed**: in the tower W3 is open. On the dev
  board its escape stub runs to a through via, then straight out on an inner layer through a
  castellation-free gap (clear of the break tabs) past the rout slot, a second via, and a short
  F.Cu track to the pogo pad TP_DEV_JTDI on the panel (boundary scan, FIRMWARE_RULES #43).
  Keep it; from TP_DEV_JTDI the net continues to U_DEV_FLATSW3 pin 2B.
- **BGA escapes (MP25 on companion_compute, WBA55 on wakeup_board, U545 on
  activation_interface)** are generated, with **no via in any ball pad**
  (no VIPPO, nothing copper-filled), at **100 µm track / 100 µm clearance**
  inside the ball fields: every ball leaves its ball field — the outer
  rings on the top layer (one 0.10 mm track between two MP25 balls, 0.125 mm
  stub just outside the courtyard); every other ball dog-bones — a short
  top-layer stub to a laser microvia at the diagonal site between four balls
  (F.Cu → In1). GND stops there on the In1 plane; signals and power jog back
  on In1 to the spot under the ball and take a second, staggered microvia
  onto In2 (never stacked), where signals escape and each power rail still
  needs its island and its buried drops to In4 / the bottom-face decoupling.
  One laser microvia everywhere: 0.10 mm drill / 0.20 mm land. Lands: U545
  0.28 mm and WBA55 0.30 mm (their datasheet lands); **MP25 0.20 mm NSMD**
  — the land that opens a 0.30 mm channel for a 0.10 mm track. That is 65 %
  of its 0.31 mm ball (ST AN5489 shows 0.25 mm): tell the assembler, and
  print it with a 0.25 mm paste aperture over the 0.20 mm land or a
  ≤ 0.07 mm stencil there (area ratio ≥ 0.66). Each ball takes the
  shortest route out to the courtyard; route onward from the stubs.
- **Land patterns follow the manufacturers' recommendations** where the
  library footprint differed (`smash/parts/lands.py`, one datasheet reference
  per part): AWR1843 Ø0.40 NSMD balls (0.40 mm between balls), SOT23 FETs,
  TPS62822, LP5907, LTC3124, MCP9808, ADF4351, DSC1001 3.2 × 2.5 and LR2021
  lands trimmed to the datasheet; PNS40010 lands enlarged to the datasheet.
- **Pre-routed copper is a starting point**: castellation escape stubs (0.4 mm
  on power nets), the LDS sleeve bus of signal lanes (power rails are NOT in
  the dev-board bus: route them as pours per their net class), and the
  activation_interface reference
  routing (an imported reference layout). ⚠ That reference routing came
  from Freerouting with ONE rule (100 µm / 75 µm, 0.45/0.20 via) — all nets at
  4 mil including ACTIVATE_HV (≤ 15.8 V) and BAT_RAW: **re-route those nets to
  their net class before fab.**
- **Net classes** (`NET_CLASSES.md`, also loaded in every `.kicad_pro` under
  Board Setup → Net Classes, assigned per net): layer plan (In1 / In3 / In6
  GND, In4 power), fab rules (100 µm clearance everywhere; tracks 0.125 mm
  outside the BGA ball fields, 0.10 mm only inside them; BGA lands NSMD; ENIG;
  microvias staggered, never stacked and never on a buried via — enforced by
  each project's `.kicad_dru`), controlled-impedance widths on the outer layers (50 Ω
  0.147 mm; DDR 55 Ω 0.125 mm; 100 Ω pairs 0.125 / 0.162 — closed-form targets,
  have the fab tune them; the inner layers give ≈ 39 Ω at 0.125 mm, so keep
  impedance-controlled runs outside), DDR length matching (DQ/DM to DQS ±1.42 mm, A/C to
  CK ±3.55 mm, DQS to CK ±12.07 mm), RF / clock / high-impedance analog / HV
  (0.13 mm, cutter rail ≤ 15.8 V) / pack-current classes. Inner copper is 18 µm: carry the
  pack path on outer-layer pours.
- **Decoupling map** (`DECOUPLING_MAP.csv`): every capacitor with the IC pin it
  serves and its distance rule (≤ 220 nF within 1.5 mm of the pin, ≤ 4.7 µF
  within 3 mm, bulk within 6 mm of the body; under-BGA on the opposite face
  counts). The column `status` is measured on the delivered placement, which
  packs by area and does not yet pull capacitors to their pins — treat every
  `far` row as a placement to fix. `DECOUPLING_GAPS.csv` lists IC supply rails
  with no assigned capacitor.
- **Peak currents for widths** (battery sim, 2.6 V end-of-mission pack): the pack
  path BAT_RAW → R_BAT*_ISO → Q_ISO → BAT_PROT → QMAIN → REG_IN_MAIN → LTC3124
  (all on power_board) carries 1.8 A in descent, 4.4 A for chirp + cutter, 6.5 A
  with fins stepping; keep it short, wide and on planes, and keep the 22 µF
  REG_IN_MAIN / COMP_5V_RAW caps at the LTC3124. Per cell (BAT_CELLx_POS): 0.6 A
  / 1.5 A / 2.2 A. BAT_PROT → radar_module: 1.2 A peak. 3V3 (U_PWR): 0.45 A.
- **Sleeve (LDS) lanes** are one 0.6 mm lane per power net and 4 GND lanes per
  board. Their copper thickness and current rating come from the LDS shop: the
  cell lanes (aft_end → power) and the GND return carry the currents above.
  Agree ≥ 15 µm Cu (+ Ni/Au) and a rating with the shop before fab.
- **Locked placements** (`application/src/smash/data/locked_placements.json`,
  each with a reason) are mechanical/thermal/RF constraints — talk to us before
  moving them. Notably: the launch piezo cluster and the crown ESD protection
  (U_ESD_AFT1-7, D_CAN_TVS) on aft_end top (they sit in the
  floor plate's underside pocket; each crown lane is clamped there before it
  runs up the stack, through its aft castellation), the cell − pin PTHs and + wire pads
  (P_CELL_PIN_NEG1-3, P_CELL_WIRE_POS1-3, under the bore grooves), radar AoP,
  MP25 reference placement on companion_compute.
- **Assembly datums + heat rib:** every board has a **plated GND half-slot at
  0°** (`J_RIB_<board>`: an oval PTH slot 2.0 × 3.4 mm centred on the outline,
  so the outline route leaves a 1.0 mm deep plated notch, 3.4 mm wide at the
  rim) — the sleeve's copper rib keys it and is soldered into it, so it is the
  board's main heat exit: tie it to the GND planes with a solid, wide
  connection (no thermal relief) and keep other copper, parts and silk clear
  of it. The castellations keep ±7.9° clear of 0°. The Ø3.0 potting hole at
  135°, r 13 (the assembly fixture's pin runs through it) stays; don't move
  either feature.
- **Castellations at the 0° rib**: BAT_PROT 8.1°, SYS_I2C_SCL 332.9°,
  SYS_I2C_SDA 24.4°, BOOT0 335.6°, COMP_OUT 27.1°; on aft_end_board also
  MP25_CONSOLE_RX 330.2° and NRST 29.8°. The routed wakeup_board /
  companion_compute / radar_module need these escapes re-routed.
- **Footprints that differ from the routed boards:**
  - companion_compute: U_NAND_A / U_NAND_B are Micron AAT T-PBGA-24 6 × 8
    (1.0 mm pitch, A1 depopulated; only B2-B4, C2, C4, D2-D4 are wired, the
    outer ring is NC, so every signal escapes between outer balls on the top
    layer). U_NAND_B is rotated 90° at (3.37, −9.35) so its courtyard clears
    U_DDR and U_MPU. Y_MPU_HSE is a Microchip CDFN 2.5 × 2.0 (portrait,
    Microchip land). Y_MPU_LSE (SiT1630AE-H6) uses SiTime's 2012 land: end
    pads 0.4 × 1.4 at ±0.8 mm, centre pads 0.2 × 0.4.
  - radar_module: Y_AWR_HSE (DNP) takes the Microchip 2520 land.
  - power_board: the cutter boost U_ACTIVATE_BOOST is a TPS61178 (TI RNW0013A
    VQFN-HR 3.0 × 3.5; pads 6-8 are solder-mask-defined bars, no exposed pad)
    with R_ACTIVATE_ILIM, R_ACTIVATE_FREQ, C_ACTIVATE_VCC (2.2 µF at pin 10),
    C_ACTIVATE_BST (BST to SW, at pins 13 / 7) and R_ACTIVATE_COMP +
    C_ACTIVATE_COMP; ACTIVATE_BST is in the HV class with ACTIVATE_SW.
    L_ACTIVATE (3.3 µH) is a Würth WE-MAPI 4020 on the L_BOOST_COMP land
    (4.1 × 4.1 × 2.1). Würth: no vias and no traces under L_ACTIVATE,
    L_BOOST_COMP or L_BOOST_COMP_B.
  - wakeup_board: U_AON_LDO is an STLQ020C33R in SC-70-5 (1.10 mm max).
  - power_board and aft_end_board: D_EXT_VIN_TVS and D_CAN_TVS are ROHM
    ESDCAN24YXAFHTRB in DFN1010-3W (1.0 × 1.0 × 0.45; pins 1-2 on one edge at
    0.65 mm, the common pad 3 on the other).
  - Same land as on the routed boards: U_DDR, U_AWR_FLASH (WSON 6×5 with
    exposed pad), Y_CAM_EXTCLK, Y_WBA_HSE, D_IR_TX*, and the 0603 4.7 µF /
    10 µF and 0805 22 µF caps.
- **Missing 3D models** are deliberately not faked (see FOOTPRINT_REVIEW.md):
  please pull them from the vendor site where needed.
- The aft_end **health-coil spiral** (In2.Cu / In3.Cu, r 13-15.5 mm) is
  generated copper added after placement — keep it, route around it.
- **DDR3L** (MT41K256M16TW, companion_compute): A/C + data mapping is ST's AL
  10×10 DDR3L template verbatim; route with ST's length template (CLK ±3.55 mm
  A/C window, DQS ±1.42 mm) — `Research/STM32MP25xxAx/STM32MP25xxAL/`.

## 3. Board-specific notes

- **Debug castellations (radar_module, activation_interface)**:
  board-local debug nets on castellation pads of their own board, numbered
  after the lane pads. No sleeve lane faces them (open in the tower); on the
  dev board each one's escape stub ends on a Ø2 test point (TP_DEV_DBG_<net>).
  Route each as a plain trace from the pin to its pad; short stubs are fine.
  wakeup_board, power_board and companion_compute have none (no free edge):
  probe their local nets on component pads (BRING_UP.md).

  | Board | Net | From | Sleeve angle |
  |---|---|---|---|
  | radar_module | AWR_TDI | U_AWR U9 | 211.1° |
  | radar_module | AWR_1V3 | U_AWR_BUCK13 output | 216.5° |
  | radar_module | AWR_SOP0 (= TDO) | U_AWR U10 | 224.7° |
  | radar_module | AWR_TCK | U_AWR T3 | 230.1° |
  | radar_module | AWR_1V8 | U_AWR_LDO18 output | 235.5° |
  | radar_module | AWR_DBG_GPIO | U_AWR M2 (GPIO_0) | 240.9° |
  | radar_module | AWR_1V2 | U_AWR_BUCK12 output | 249.0° |
  | radar_module | AWR_TMS | U_AWR U8 | 254.4° |
  | activation_interface | MAG_1V8 | U_MAG_LDO output | 235.5° |
  | activation_interface | TMR_VDD | U_TMR_LDO output | 240.9° |

- **power_board — U_ACTIVATE_DAC** (cutter-rail set point): its VDD is the DAC's
  reference; keep it next to the 3V3 buck's output caps COUT1_1/2 (they are the
  10 µF Microchip asks for beside the 0.1 µF C_ACTIVATE_DAC).
- **wakeup_board — antenna matches**: S1 (shared BLE / LR2021) has a fixed
  match between the owner switch U_ANTSW_S1 and the ANT_HF_S1 castellation:
  C_ANT_S1_DCBLK 2.7 pF in series right at the castellation, C_ANT_S1_SHUNT
  2.0 pF to GND on the switch side. S4: L_ANT_S4_SHUNT 3.9 nH to GND at the
  ANT_HF_S4 castellation, then C_ANT_S4_MATCH 0.9 pF in series toward the
  band-pass filter. All 0402 (caps C0G ±0.1 pF); keep them on the feed line
  with short GND vias (sub-pF and pF values: pad parasitics matter). Final
  values come from bring-up tuning on the u.FL.
- **power_board — LTC3124 (U_COMP_BOOST)**: 2-phase boost; keep both phase loops
  (SWA/L_BOOST_COMP, SWB/L_BOOST_COMP_B) symmetric and tight, VOUTA/VOUTB and
  PGNDA/PGNDB joined at the part; pin 14 (NC) tied to VOUT for copper. The
  SnapMagic land has **no paste on the exposed pad — add paste windows**.
- **radar_module — TPS62822 / TPS62088 bucks**: L_AWR_BUCK13 is 0.24 µH, Isat
  4.6 A vs the TPS62088's 5.0 A max switch limit — check at bring-up; small
  hot loops, CFF (120 pF) right at FB.
- **camera_module — VB1943 (OBGA-74, 0.8 mm)**: own 1.15 V core buck
  (U_CAM_BUCK_VCORE, TPS62822). Per DS Table 7: 470 nF on VCORE and 100 nF on
  VANA at the balls; CPNEG (10 µF), CPPOS (1 µF), VRT (2 × 2.2 µF) and LDO2V4
  (470 nF) caps close to their balls, AGND side. 2-lane MIPI CSI-2 (DATA1/2 +
  CLK) as 100 Ω differential pairs; lane order/polarity can be remapped in the
  sensor, so swap pairs if it routes better (tell firmware). Sensor is 2.2 mm.
- **aft_end_board — piezo pocket**: everything in the pocket (piezo disc,
  U_COMP_PZ MAX9064 + 0402s, D_ACT_WIRE diodes) sits under the 1.2 mm 7075 floor
  plate: 0.6 mm pocket, and a 1.8 mm-square **0.9 mm sub-pocket only over
  U_COMP_PZ at (7.8, 0)** (the UCSP is 0.69 mm). Moving U_COMP_PZ means
  re-milling the plate (spacer_step.BATT_PZ_COMP_POCKET_MM). The 0402s clear the
  plate by only 0.10-0.15 mm. PIEZO_P is a high-impedance charge node: keep it
  microscopically short. The disc is attached LAST (In52/Sn48 118 °C).
- **wakeup_board — BAT_SENSE** (R_BAT_SENSE_H/L 1 M / 1 M + 100 nF → WBA PA3):
  high-impedance; cap at the WBA pin, keep the node short and away from SW nodes.
- **wakeup_board — LoRa TCXO dual footprint**: Y_LR_TCXO_MEMS (SiT5356) is
  fitted; the quartz Y_LR_TCXO (TG2016) footprint is unfitted (shock rule) —
  keep both, overlapping as drawn.

## 4. Footprints to check (summary — full list in FOOTPRINT_REVIEW.md)

- **Self-drawn from datasheets / project scripts** (never built): TI RNW0013A
  VQFN-HR-13 (TPS61178, U_ACTIVATE_BOOST), Microchip CDFN 2.5 × 2.0 (DSC1001DL2,
  Y_MPU_HSE / Y_AWR_HSE), ROHM DFN1010-3W (ESDCAN24YXAFHTRB, D_CAN_TVS /
  D_EXT_VIN_TVS) and ROHM RB550ASA-30 (D_ACT_WIRE_* and the other RB550ASA
  diodes) — ROHM gives no land for either, both drawn from the package
  outline; ABLIC HSNT-4 (S-1318, U_MAG_LDO / U_TMR_LDO),
  Infineon TSLP-2-1 (BAS40-02L), VSMB1940 0805 IR emitter (VSMB1940ITX01),
  GRF5126 QFN16 / GRF2073W DFN8, MT03-092 QPD (TO-8), piezo disc, cell lead
  PTHs (Ø0.8 pin is a placeholder until Tadiran confirms), clamp tabs, pogo pads.
- **Vendor lands we changed**: 3D models rotated by us (LTC3124, VB1943,
  BUK6D120 / PMPB15XP (shared SOT1220 model), S-1318, GRF5126, GRF2073W, H3LIS331 — check pin 1 in the 3D
  viewer against the land's pin 1), and lands taken
  from a sibling part or named after one (STM32MP255F land for the MP257F,
  LTC5549 land for the LTC5552, PE64904C for D, SST26 SON-8 for the IS25LP080D,
  SiT5356 20 MHz for 32 MHz, DSC1001 family, SiT1630 on the SiT1533 2012 land,
  WE-MAPI 4020 74438356047 land for the 74438356033, H3LIS331 on a LIS3DH LGA-16
  land, SSM3K35 on SSM3J64, BLM18PG / BLM18SG on BLM18SP).

## 5. Dev board (`dev_board/` in this package)

- Programmer strip: USB-C (CC1/CC2 5.1 k to GND at the connector) → ESD →
  probe MCU U_DEV_MCU (USB FS on PA12/PA11, no hub). J_DEV_LA = logic-analyzer
  header (20 inter-tile bus signals on odd pins, GND on even pins).
  S_DEV_MP25_BOOT / probe PB13 pull the MP25 BOOT0/BOOT2 net low (UART/USB
  serial boot; the tower's 10 k pull-up selects serial-NAND boot) through
  U_DEV_BUSSW3 / U_DEV_FLATSW3.
- Debug test points TP_DEV_DBG_* sit just outside the tiles at the end of
  their castellation's escape stub (pre-routed on F.Cu); keep them clear.
- J_DEV_HF_S1 / J_DEV_HF_S4 (u.FL) are on the slot side of the feed matches:
  conducted S1 levels read ≈ 3.3 dB low at 2.44 GHz, S4 ≈ 0.7 dB.
- J_DEV_USB is the Hirose CX90B-16P (Korea), a top-mount USB-C 2.0
  receptacle: no board cutout, its "PCB EDGE" line on the strip's left edge,
  the shell 0.9 mm past it. Land per Hirose drawing EDC3-632698: shell posts
  in 0.6 × 2.0 mm (1.10 × 2.60 land) and 0.6 × 1.7 mm (1.20 × 2.30 land)
  plated slots, SH5/SH6 SMT shell pads, two Ø0.45 mid-plate holes; SBU open.
- P_DEV_FIX pogo pads: 4 courtyard overlaps (tight fixture pitch) — confirm.
- ERC "power pin not driven" on 3V3 / GND = missing power flags only.

## 6. Known DRC state

- Configuration panels (generator run 2026-11-23): core_radar, core_qpd and
  core_camera clean; core has 2 annular-width errors. Dev board: the items in §5.
- The combined `Smash.kicad_pcb` panel shows 188 errors (163 copper-to-edge,
  mostly the castellation escape stubs; 15 zone overlaps; 8 clearance; 2
  annular). Most are artefacts of showing every tile on one
  panel, but they have not been triaged one by one — run DRC per board as you go.
