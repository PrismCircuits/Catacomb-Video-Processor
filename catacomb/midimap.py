"""Default MIDI CC map: every parameter has a fixed channel + CC.

Channels group modules so one controller page covers one module. The three
processing strips (channels 3, 4 and 5) list their controls in the same order,
so the same CC number moves the same control on each strip.
Run `python3 -m catacomb.midimap` to print the chart.
"""
CC_POOL = [c for c in range(1, 120) if c not in (6, 32, 38) + tuple(range(96, 102))
           and not 33 <= c <= 63]   # skip data entry, bank LSB, 14-bit LSB range, NRPN/RPN

CHANNEL_PAGES = {
    1: ["osc A", "osc B"],
    2: ["osc mix + color", "mixer"],
    3: ["strip cam A"],
    4: ["strip cam B"],
    5: ["strip feedback"],
    6: ["feedback", "output"],
    7: ["lfo 1", "lfo 2", "lfo 3", "lfo 4", "env + clock + seq", "macros"],
    8: ["mod matrix"],
    9: ["web sources", "web patch"],
}


ADDED_LATER = ("color_b_offset", "out_black", "out_black_time",
               "sa_x", "sa_y", "sa_zoom", "sa_mirror", "sa_mirstyle",
               "sb_x", "sb_y", "sb_zoom", "sb_mirror", "sb_mirstyle")


def default_map(bank):
    """Returns {(channel 1-16, cc): param name}."""
    m = {}
    for ch, pages in CHANNEL_PAGES.items():
        names = [n for pg in pages for n in bank.by_page[pg]]
        # params added after the first release go last, so existing CC numbers never move
        names = [n for n in names if n not in ADDED_LATER] + [n for n in names if n in ADDED_LATER]
        assert len(names) <= len(CC_POOL), (ch, len(names))
        for cc, n in zip(CC_POOL, names):
            m[(ch, cc)] = n
    return m


def chart(bank):
    m = default_map(bank)
    lines = ["# Default MIDI CC map", "",
             "Every parameter has a CC. Your own mappings (MAP button or Enter on the control screen)",
             "override any entry. They are saved in ~/.local/share/catacomb/midi_map.json and stay the",
             "same when you load a scene. Shift+M on the control screen goes back to this chart.", ""]
    for ch, pages in CHANNEL_PAGES.items():
        lines += [f"## Channel {ch}: {', '.join(pages)}", "", "| CC | Parameter | Range |", "| --- | --- | --- |"]
        for (c, cc), n in sorted(m.items()):
            if c == ch:
                p = bank.defs[n]
                rng = " / ".join(p.labels) if p.labels and len(p.labels) <= 8 else f"{p.fmt(p.lo)} to {p.fmt(p.hi)}"
                lines.append(f"| {cc} | {n} | {rng} |")
        lines.append("")
    lines += ["## Other MIDI messages", "",
              "| Message | Action |", "| --- | --- |",
              "| Note on (any channel) | Fires the envelope, velocity sets its level |",
              "| Program change 0 to 7 | Loads scene 1 to 8 |",
              "| Clock | Sets tempo for synced LFOs and the sequencer |",
              "| Start / Stop | Resets / pauses the sequencer |", ""]
    return "\n".join(lines)


if __name__ == "__main__":
    from .params import ParamBank
    print(chart(ParamBank()))
