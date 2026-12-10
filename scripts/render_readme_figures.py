"""Run the serial C solver and render the diffusion figures."""

import argparse
import csv
import json
from pathlib import Path
import subprocess
import tempfile

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image, ImageDraw, ImageFont


ROOT = Path(__file__).resolve().parents[1]
NX, NY = 63, 47
STEPS = (0, 1000, 2000)
PAPER, INK, MUTED = "#17292d", "#fffaf3", "#d1dfe1"


def serial_fields(compiler):
    fields = {}
    with tempfile.TemporaryDirectory(prefix="heat-mpi-figures-") as directory:
        scratch = Path(directory)
        solver = scratch / "heat_serial"
        subprocess.run([compiler, "-std=c11", "-O3", "-Wall", "-Wextra", "-Werror",
                        str(ROOT / "src/heat.c"), "-o", str(solver), "-lm"], check=True, timeout=60)
        for step in STEPS:
            output = scratch / f"{step}.csv"
            run = subprocess.run([str(solver), str(NX), str(NY), str(step), "sine", str(output)],
                                 check=True, text=True, capture_output=True, timeout=30)
            summary = json.loads(run.stdout)
            if tuple(summary[key] for key in ("nx", "ny", "steps", "ranks")) != (NX, NY, step, 1):
                raise ValueError(f"Unexpected solver metadata at step {step}")
            with output.open(newline="") as stream:
                rows = list(csv.DictReader(stream))
            if len(rows) != NX * NY:
                raise ValueError(f"Wrong field size at step {step}")
            # The saved CSV contains only interior cells. All four edges stay at zero.
            field = np.zeros((NY + 2, NX + 2), dtype=np.float64)
            for index, row in enumerate(rows):
                y, x = divmod(index, NX)
                if (int(row["x"]), int(row["y"])) != (x, y):
                    raise ValueError(f"Unexpected field order at step {step}")
                field[y + 1, x + 1] = float(row["u"])
            if not np.isfinite(field).all() or field.min() < 0 or field.max() > 1:
                raise ValueError(f"Invalid temperature at step {step}")
            fields[step] = field
    return fields


def wide_figure(output, fields):
    fig = plt.figure(figsize=(10, 5.4), dpi=100, facecolor=PAPER)
    fig.text(.064, .844, "A cooling square", color=INK, size=34, weight="bold")
    fig.text(.065, .766, f"{NX} × {NY} interior grid · Heat MPI serial solver", color=MUTED, size=17)
    for index, (step, field) in enumerate(fields.items()):
        x = .068 + index * .305
        panel = fig.add_axes([x, .245, .238, .442])
        panel.imshow(field, origin="lower", cmap="inferno", vmin=0, vmax=1,
                     interpolation="nearest", extent=(0, 1, 0, 1))
        panel.set_axis_off()
        fig.text(x + .119, .18, f"Step {step:,}", color=INK, size=18, weight="bold", ha="center")
    scale = fig.add_axes([.307, .091, .386, .023])
    scale.imshow(np.linspace(0, 1, 256)[None, :], aspect="auto", cmap="inferno",
                 vmin=0, vmax=1, interpolation="nearest", extent=(0, 1, 0, 1))
    scale.set_axis_off()
    fig.text(.292, .089, "0", ha="right", color=MUTED, size=13)
    fig.text(.708, .089, "1", color=MUTED, size=13)
    fig.text(.5, .038, "Temperature (dimensionless)", ha="center", color=MUTED, size=12)
    fig.savefig(output / "diffusion-stages.png")
    plt.close(fig)


def font(face, size):
    path = Path(matplotlib.get_data_path()) / "fonts" / "ttf" / (face + ".ttf")
    return ImageFont.truetype(str(path), size)


def phone_figure(output, fields):
    cmap = matplotlib.colormaps["inferno"]
    image = Image.new("RGB", (720, 486), PAPER)
    draw = ImageDraw.Draw(image)
    draw.text((34, 32), "Heat diffusion", font=font("DejaVuSans-Bold", 46), fill=INK)
    draw.text((36, 91), f"Serial solver · {NX} × {NY} interior cells",
              font=font("DejaVuSans", 27), fill=MUTED)
    for i, (step, field) in enumerate(fields.items()):
        x = 35 + i * 226
        pixels = Image.fromarray(cmap(np.flipud(field), bytes=True)).convert("RGB")
        image.paste(pixels.resize((198, 198), Image.Resampling.NEAREST), (x, 149))
        draw.text((x + 99, 359), f"Step {step:,}", font=font("DejaVuSans-Bold", 28), fill=INK, anchor="mt")
    scale = Image.fromarray(cmap(np.linspace(0, 1, 192)[None, :], bytes=True)).convert("RGB")
    image.paste(scale.resize((276, 13), Image.Resampling.NEAREST), (222, 420))
    draw.text((204, 426), "0", font=font("DejaVuSans", 24), fill=MUTED, anchor="rm")
    draw.text((516, 426), "1", font=font("DejaVuSans", 24), fill=MUTED, anchor="lm")
    draw.text((360, 445), "Dimensionless temperature", font=font("DejaVuSans", 24), fill=MUTED, anchor="mt")
    image.save(output / "diffusion-stages-mobile.png", optimize=True)


def compact_figure(output, fields):
    fig = plt.figure(figsize=(8, 6), dpi=100, facecolor=PAPER)
    fig.text(.075, .891, "Heat diffusion", color=INK, size=28, weight="bold")
    fig.text(.075, .815, f"{NX} × {NY} interior grid · serial solver", color=MUTED, size=16)
    for x, step in [(0.075, STEPS[0]), (0.545, STEPS[-1])]:
        field = fields[step]
        panel = fig.add_axes([x, .251, .38, .507])
        panel.imshow(field, origin="lower", cmap="inferno", vmin=0, vmax=1,
                     interpolation="nearest", extent=(0, 1, 0, 1))
        panel.set_axis_off()
        fig.text(x + .19, .212, f"Step {step:,}", color=INK, size=17,
                 weight="bold", ha="center", va="center")

    scale = fig.add_axes([.234, .112, .532, .023])
    scale.imshow(np.linspace(0, 1, 256)[None, :], aspect="auto", cmap="inferno",
                 vmin=0, vmax=1, interpolation="nearest", extent=(0, 1, 0, 1))
    scale.set_axis_off()
    fig.text(.206, .123, "0", ha="right", va="center", color=MUTED, size=15)
    fig.text(.794, .123, "1", ha="left", va="center", color=MUTED, size=15)
    fig.text(.5, .056, "Temperature (dimensionless)", ha="center", color=MUTED, size=15)
    fig.savefig(output / "heat-readme.png", pil_kwargs={"optimize": True})
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="new directory for the diffusion PNGs")
    parser.add_argument("--cc", default="cc", help="C11 compiler executable")
    args = parser.parse_args()
    fields = serial_fields(args.cc)
    plt.rcdefaults()
    args.output.mkdir()
    wide_figure(args.output, fields)
    phone_figure(args.output, fields)
    compact_figure(args.output, fields)


if __name__ == "__main__":
    main()
