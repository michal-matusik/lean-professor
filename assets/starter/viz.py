#!/usr/bin/env python3
"""Visual toolkit for the tutor: terminal (ASCII) diagrams and figures that open on the learner's screen.

Terminal (no dependencies):
    python viz.py shape 2,3,4                 # box diagram of a tensor shape
    python viz.py broadcast 3,1 1,4           # broadcasting alignment table, result or error
Figures (matplotlib; saved to visuals/ and opened automatically on macOS):
    python viz.py broadcast-fig 3,1 1,4       # operands stretched to the result shape
    python viz.py memory 3,4 --view "t[:, 1:3]"   # storage vs view: which elements a view touches
    python viz.py graph "a=2;b=-3;c=a*b;d=c+a;L=d*d"  # computation graph with values and gradients
From Python:
    import viz; viz.tensor_fig(x, "x"); viz.curves_fig({"train": losses, "val": val_losses})
"""

from __future__ import annotations

import argparse
import math
import re
import subprocess
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parent / "visuals"


# ------------------------------------------------------------- terminal ---
def ascii_shape(shape: tuple[int, ...]) -> str:
    """Box diagram: last two dims drawn as a grid, leading dims as a stack count."""
    shape = tuple(shape)
    if not shape:
        return "scalar  ( )  · one number, 0 dims"
    if len(shape) == 1:
        n = shape[0]
        cells = min(n, 8)
        row = "│" + "│".join(" ■ " for _ in range(cells)) + ("│ … " if n > cells else "") + "│"
        return f"shape ({n},)  · 1 dim, {n} elements\n  dim 0 →\n  {row}"
    rows, cols = shape[-2], shape[-1]
    r, c = min(rows, 5), min(cols, 8)
    top = "┌" + "┬".join("───" for _ in range(c)) + "┐"
    mid = "├" + "┼".join("───" for _ in range(c)) + "┤"
    bot = "└" + "┴".join("───" for _ in range(c)) + "┘"
    line = "│" + "│".join(" ■ " for _ in range(c)) + "│" + (" …" if cols > c else "")
    grid = [top]
    for i in range(r):
        grid.append(line)
        grid.append(mid if i < r - 1 else bot)
    if rows > r:
        grid.append("   ⋮")
    lead = shape[:-2]
    n = math.prod(shape)
    head = f"shape {shape}  · {len(shape)} dims, {n} elements"
    sub = f"  dim {len(shape) - 1} → (columns), dim {len(shape) - 2} ↓ (rows)"
    if lead:
        sub += "\n  stacked " + " × ".join(f"{d} (dim {i})" for i, d in enumerate(lead)) + " of these grids:"
    return "\n".join([head, sub] + ["  " + g for g in grid])


def broadcast_shape(a, b):
    n = max(len(a), len(b))
    A, B = (1,) * (n - len(a)) + tuple(a), (1,) * (n - len(b)) + tuple(b)
    out, bad = [], []
    for i, (x, y) in enumerate(zip(A, B)):
        if x != y and 1 not in (x, y):
            bad.append(i)
        out.append(max(x, y))
    return A, B, (None if bad else tuple(out)), bad


def ascii_broadcast(a, b) -> str:
    A, B, out, bad = broadcast_shape(a, b)
    n = len(A)
    w = 6
    hdr = "        " + "".join(f"{'dim ' + str(i):>{w}}" for i in range(n))
    def row(label, orig, padded):
        cells = []
        pad = n - len(orig)
        for i, v in enumerate(padded):
            mark = "·" if i < pad else ""
            cells.append(f"{(mark + str(v)):>{w}}")
        return f"{label:<8}" + "".join(cells)
    lines = ["Broadcasting aligns shapes from the RIGHT (· = dim added on the left):", hdr,
             row("a", a, A), row("b", b, B), "        " + "─" * (w * n)]
    if out is None:
        lines.append(f"{'result':<8}" + "".join(f"{('✗' if i in bad else '✓'):>{w}}" for i in range(n)))
        for i in bad:
            lines.append(f"✗ dim {i}: {A[i]} vs {B[i]}. Sizes must match or one of them must be 1.")
        lines.append("→ RuntimeError: shapes can't broadcast")
    else:
        lines.append(f"{'result':<8}" + "".join(f"{v:>{w}}" for v in out))
        notes = []
        for i, (x, y) in enumerate(zip(A, B)):
            if x != y:
                notes.append(f"dim {i}: {'a' if x == 1 else 'b'} is stretched 1 → {max(x, y)} (no copy is made)")
        lines += ["  " + s for s in notes] or ["  shapes already match"]
        lines.append(f"result shape {out}")
    return "\n".join(lines)


# --------------------------------------------------------------- figures ---
def _plt():
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        return plt
    except ImportError:
        sys.exit("matplotlib missing: pip install matplotlib")


def _np(x):
    import numpy as np
    if hasattr(x, "detach"):
        x = x.detach().cpu().numpy()
    return np.asarray(x)


def _save(fig, name: str, show: bool = True) -> Path:
    OUT.mkdir(exist_ok=True)
    path = OUT / f"{re.sub(r'[^A-Za-z0-9_.-]+', '_', name)}.png"
    fig.savefig(path, dpi=150, bbox_inches="tight")
    print(f"figure: {path}")
    if show and sys.platform == "darwin":
        subprocess.run(["open", str(path)], check=False)
    return path


def _grid(ax, arr, title, highlight=None, ghost=None, fmt="{:g}"):
    import numpy as np
    arr = np.atleast_2d(arr)
    rows, cols = arr.shape
    ax.set_xlim(0, cols)
    ax.set_ylim(rows, 0)
    ax.set_aspect("equal")
    ax.axis("off")
    for i in range(rows):
        for j in range(cols):
            g = ghost is not None and ghost[i, j]
            h = highlight is not None and highlight[i, j]
            face = "#f2c14e" if h else ("#eeeeee" if g else "#cfe3f5")
            ax.add_patch(__import__("matplotlib").patches.Rectangle((j, i), 1, 1, facecolor=face, edgecolor="#333", lw=1))
            if rows * cols <= 120:
                ax.text(j + 0.5, i + 0.5, fmt.format(arr[i, j]), ha="center", va="center",
                        fontsize=9, color="#888" if g else "#111")
    ax.set_title(title, fontsize=10)


def tensor_fig(x, name="tensor", show=True) -> Path:
    """Grid of values; 3-D tensors drawn as a row of slices along dim 0."""
    plt = _plt()
    arr = _np(x)
    if arr.ndim <= 2:
        fig, ax = plt.subplots(figsize=(max(2, arr.shape[-1] * 0.6), max(1.5, (arr.shape[0] if arr.ndim == 2 else 1) * 0.6)))
        _grid(ax, arr if arr.ndim == 2 else arr[None], f"{name}  shape {tuple(arr.shape)}")
    else:
        flat = arr.reshape(-1, *arr.shape[-2:])
        k = min(len(flat), 6)
        fig, axes = plt.subplots(1, k, figsize=(k * max(2, arr.shape[-1] * 0.5), max(1.6, arr.shape[-2] * 0.5)))
        for i, ax in enumerate(sum([], list(axes)) if k > 1 else [axes]):
            _grid(ax, flat[i], f"[{i}]")
        fig.suptitle(f"{name}  shape {tuple(arr.shape)} (slices over leading dims)", fontsize=10)
    return _save(fig, name, show)


def broadcast_fig(a, b, show=True) -> Path:
    """Draw a and b (2-D view of their last two dims) stretched to the result; grey cells are virtual copies."""
    import numpy as np
    plt = _plt()
    A, B, out, bad = broadcast_shape(a, b)
    if out is None:
        print(ascii_broadcast(a, b))
        sys.exit(1)
    last2 = lambda s: ((1,) * 2 + tuple(s))[-2:]
    R = last2(out)
    fig, axes = plt.subplots(1, 3, figsize=(3 * max(2.2, R[1] * 0.6), max(2, R[0] * 0.6)))
    fulls = []
    for ax, shp, label, base in ((axes[0], A, "a", 1), (axes[1], B, "b", 10)):
        s = last2(shp)
        real = np.zeros(R, bool)
        real[: s[0], : s[1]] = True
        vals = base * np.arange(1, s[0] * s[1] + 1).reshape(s)
        full = np.broadcast_to(vals, R)
        fulls.append(full)
        _grid(ax, full, f"{label} {tuple(shp)} → {tuple(R)}", ghost=~real)
    _grid(axes[2], fulls[0] + fulls[1], f"a + b  {tuple(out)}")
    fig.suptitle("Broadcasting: blue = real stored values, grey = virtual repeats (nothing is copied)", fontsize=10)
    return _save(fig, f"broadcast_{'x'.join(map(str, a))}_{'x'.join(map(str, b))}", show)


def memory_fig(shape, view_expr: str, show=True) -> Path:
    """Show the flat storage of a contiguous tensor and which cells a view/indexing expression touches."""
    import numpy as np
    plt = _plt()
    t = np.arange(math.prod(shape)).reshape(shape)
    sel = eval(view_expr, {"t": t, "np": np})               # expression written by the tutor, e.g. "t[:, 1:3]"
    shares = np.shares_memory(sel, t)
    used = np.zeros(t.size, bool)
    used[np.asarray(sel).ravel()] = True
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(max(4, t.size * 0.45), 3.2), gridspec_kw={"height_ratios": [1, 2]})
    _grid(ax1, t.ravel()[None], "storage (1-D, in memory order)", highlight=used[None])
    _grid(ax2, t if t.ndim == 2 else t.reshape(-1, shape[-1]), f"t {tuple(shape)} with {view_expr} highlighted",
          highlight=used.reshape(t.shape) if t.ndim == 2 else used.reshape(-1, shape[-1]))
    verdict = "VIEW: shares memory (writes go through to t)" if shares else "COPY: new memory (writes don't affect t)"
    fig.suptitle(f"{view_expr} → shape {tuple(np.shape(sel))} · {verdict}", fontsize=10)
    return _save(fig, f"memory_{view_expr}", show)


def graph_fig(program: str, show=True) -> Path:
    """Computation graph from 'a=2;b=-3;c=a*b;L=c*c' (+ - * only); values forward, gradients backward."""
    plt = _plt()
    import matplotlib.patches as mp
    vals, grads, parents, order = {}, {}, {}, []
    for stmt in [s.strip() for s in program.split(";") if s.strip()]:
        name, expr = [x.strip() for x in stmt.split("=")]
        m = re.fullmatch(r"(\w+)\s*([+\-*])\s*(\w+)", expr)
        if m:
            x, op, y = m.groups()
            vx = vals[x] if x in vals else float(x)
            vy = vals[y] if y in vals else float(y)
            vals[name] = {"+": vx + vy, "-": vx - vy, "*": vx * vy}[op]
            parents[name] = (x, op, y)
        else:
            vals[name] = float(expr)
        order.append(name)
    out = order[-1]
    grads = {k: 0.0 for k in vals}
    grads[out] = 1.0
    for n in reversed(order):
        if n not in parents:
            continue
        x, op, y = parents[n]
        vx = vals.get(x, float(x) if x not in vals else 0)
        vy = vals.get(y, float(y) if y not in vals else 0)
        lx = {"+": 1, "-": 1, "*": vy}[op]
        ly = {"+": 1, "-": -1, "*": vx}[op]
        if x in grads:
            grads[x] += grads[n] * lx
        if y in grads:
            grads[y] += grads[n] * ly
    depth = {}
    for n in order:
        depth[n] = 0 if n not in parents else 1 + max(depth.get(p, 0) for p in (parents[n][0], parents[n][2]) if p in vals)
    cols = {}
    for n in order:
        cols.setdefault(depth[n], []).append(n)
    pos = {n: (d * 2.6, -i * 1.6) for d, ns in cols.items() for i, n in enumerate(ns)}
    fig, ax = plt.subplots(figsize=(2.6 * (max(cols) + 1) + 1, 1.6 * max(len(v) for v in cols.values()) + 1))
    ax.axis("off")
    for n, (x, y) in pos.items():
        if n in parents:
            for p in (parents[n][0], parents[n][2]):
                if p in pos:
                    skip = depth[n] - depth[p] > 1           # edge jumps over a column: curve around it
                    ax.annotate("", xy=(x - 0.75, y + (0.3 if skip else 0)), xytext=(pos[p][0] + 0.75, pos[p][1] + (0.3 if skip else 0)),
                                arrowprops=dict(arrowstyle="->", color="#555",
                                                connectionstyle="arc3,rad=-0.35" if skip else "arc3,rad=0"))
            ax.text(x - 1.25, y + 0.45, parents[n][1], fontsize=11, color="#b04", ha="center")
        ax.add_patch(mp.FancyBboxPatch((x - 0.75, y - 0.45), 1.5, 0.9, boxstyle="round,pad=0.05",
                                       facecolor="#cfe3f5" if n != out else "#f2c14e", edgecolor="#333"))
        ax.text(x, y + 0.12, f"{n} = {vals[n]:g}", ha="center", fontsize=9)
        ax.text(x, y - 0.22, f"∂{out}/∂{n} = {grads[n]:g}", ha="center", fontsize=8, color="#b04")
    xs = [p[0] for p in pos.values()]
    ys = [p[1] for p in pos.values()]
    ax.set_xlim(min(xs) - 1, max(xs) + 1)
    ax.set_ylim(min(ys) - 1, max(ys) + 1.6)
    ax.set_title("Forward: values (black). Backward: gradients (red), chain rule along arrows", fontsize=10)
    return _save(fig, "graph_" + out, show)


def curves_fig(series: dict, name="curves", logy=False, show=True) -> Path:
    plt = _plt()
    fig, ax = plt.subplots(figsize=(6, 3.5))
    for k, v in series.items():
        ax.plot(list(v), label=k)
    if logy:
        ax.set_yscale("log")
    ax.set_xlabel("step")
    ax.legend()
    ax.grid(alpha=0.3)
    return _save(fig, name, show)


# ------------------------------------------------------------------ cli ---
def _shape(s: str):
    return tuple(int(x) for x in s.split(",") if x.strip())


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("shape"); s.add_argument("shape")
    s = sub.add_parser("broadcast"); s.add_argument("a"); s.add_argument("b")
    s = sub.add_parser("broadcast-fig"); s.add_argument("a"); s.add_argument("b"); s.add_argument("--no-open", action="store_true")
    s = sub.add_parser("memory"); s.add_argument("shape"); s.add_argument("--view", required=True); s.add_argument("--no-open", action="store_true")
    s = sub.add_parser("graph"); s.add_argument("program"); s.add_argument("--no-open", action="store_true")
    a = p.parse_args(argv)
    if a.cmd == "shape":
        print(ascii_shape(_shape(a.shape)))
    elif a.cmd == "broadcast":
        print(ascii_broadcast(_shape(a.a), _shape(a.b)))
    elif a.cmd == "broadcast-fig":
        broadcast_fig(_shape(a.a), _shape(a.b), show=not a.no_open)
    elif a.cmd == "memory":
        memory_fig(_shape(a.shape), a.view, show=not a.no_open)
    elif a.cmd == "graph":
        graph_fig(a.program, show=not a.no_open)


if __name__ == "__main__":
    main()
