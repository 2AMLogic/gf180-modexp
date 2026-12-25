"""Scratch copies of the routed GDS with one supply or tie fault each.

Imported by `run_checks.py` inside `.venv`, where the `klayout` package is.
Coordinates are in um in the top cell. Nothing here touches the committed GDS.
"""

from __future__ import annotations

from pathlib import Path

import klayout.db as kdb

PREFIX = "gf180mcu_fd_sc_mcu9t5v0__"
TAP_CELLS = (PREFIX + "filltie", PREFIX + "endcap")
NO_TAP_CELL = PREFIX + "fill_2"  # same width as both tap cells, no tap
ROW_UM = 5.04
CORE_BOTTOM_UM = 5.04


def _read(gds: Path) -> tuple[kdb.Layout, kdb.Cell]:
    layout = kdb.Layout()
    layout.read(str(gds))
    return layout, layout.cell("modexp")


def _write(layout: kdb.Layout, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    layout.write(str(path))


def _subtract(layout: kdb.Layout, top: kdb.Cell, layer: tuple[int, int], boxes: list[kdb.DBox]) -> None:
    """Cut `boxes` out of one layer of an already flattened top cell, labels kept."""
    index = layout.layer(*layer)
    shapes = top.shapes(index)
    cut = kdb.Region([box.to_itype(layout.dbu) for box in boxes])
    drawn = kdb.Region(top.begin_shapes_rec(index))
    labels = [shape.text for shape in shapes.each() if shape.is_text()]
    removed = drawn & cut
    if removed.is_empty():
        raise ValueError(f"the cut on {layer} removes nothing")
    kept = drawn - cut  # before the clear: `drawn` reads the shapes lazily
    shapes.clear()
    shapes.insert(kept)
    for text in labels:
        shapes.insert(text)


def remove_taps(gds: Path, out: Path, rows: tuple[int, ...]) -> dict:
    """Swap every tap and end cap of the given placement rows for a filler.

    An empty `rows` means every row.

    Cell abstraction keeps the hierarchy, so the fault is a change of instance,
    not of geometry. Three adjacent rows leave at least one n-well and one
    p-well with no tap at all.
    """
    layout, top = _read(gds)
    filler = layout.cell(NO_TAP_CELL)
    swapped = []
    for inst in top.each_inst():
        name = inst.cell.name
        if name not in TAP_CELLS:
            continue
        box = inst.dbbox()
        # the cell bbox overhangs its row, so its centre gives the row
        row = int((box.center().y - CORE_BOTTOM_UM) // ROW_UM)
        if not rows or row in rows:
            swapped.append((inst, name))
    if not swapped:
        raise ValueError(f"no tap cell in rows {rows}")
    for inst, _ in swapped:
        inst.cell_index = filler.cell_index()
    _write(layout, out)
    return {"rows": list(rows), "instances_swapped_for_fill_2": len(swapped)}


def cut_rail_vias(gds: Path, out: Path, rail_y_um: float) -> dict:
    """Delete the Metal1-to-Metal2 via arrays on one followpin rail.

    The rail keeps its cells but loses its only path to the straps.
    """
    layout, top = _read(gds)
    doomed = [
        inst for inst in top.each_inst()
        if inst.cell.name.startswith("VIA_via1_2") and abs(inst.dbbox().center().y - rail_y_um) < 0.5
    ]
    if not doomed:
        raise ValueError(f"no via array at y={rail_y_um}")
    for inst in doomed:
        inst.delete()
    _write(layout, out)
    return {"rail_y_um": rail_y_um, "via_arrays_deleted": len(doomed)}


def cut_metal(gds: Path, out: Path, layer: tuple[int, int], boxes_um: list[list[float]]) -> dict:
    """Cut gaps out of one metal, through cell geometry too."""
    layout, top = _read(gds)
    top.flatten(True)
    _subtract(layout, top, layer, [kdb.DBox(*box) for box in boxes_um])
    _write(layout, out)
    return {"layer": "/".join(map(str, layer)), "cut_boxes_um": boxes_um}


def draw_metal(gds: Path, out: Path, layer: tuple[int, int], box_um: list[float]) -> dict:
    layout, top = _read(gds)
    top.shapes(layout.layer(*layer)).insert(kdb.DBox(*box_um))
    _write(layout, out)
    return {"layer": "/".join(map(str, layer)), "drawn_box_um": box_um}


def remove_tap_contacts(gds: Path, out: Path, implant: tuple[int, int], band_um: list[float]) -> dict:
    """Delete the contacts on the taps of one well type inside a band.

    The taps stay drawn; only their connection to Metal1 goes.
    """
    layout, top = _read(gds)
    top.flatten(True)

    def region(layer: tuple[int, int]) -> kdb.Region:
        return kdb.Region(top.begin_shapes_rec(layout.layer(*layer)))

    well = region((21, 0)) if implant == (32, 0) else region((204, 0))
    taps = region((22, 0)) & region(implant) & well
    taps &= kdb.Region(kdb.DBox(*band_um).to_itype(layout.dbu))
    contacts = region((33, 0))
    doomed = contacts.interacting(taps)
    if doomed.is_empty():
        raise ValueError(f"no tap contact in {band_um}")
    kept, deleted = contacts - doomed, doomed.count()  # before the clear, as above
    shapes = top.shapes(layout.layer(33, 0))
    shapes.clear()
    shapes.insert(kept)
    _write(layout, out)
    return {"band_um": band_um, "contacts_deleted": deleted}
