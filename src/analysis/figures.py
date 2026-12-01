import glob
import json
import statistics

import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

from plot import BAR_BLUES, save, setup_style


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

# resource estimates for breaking RSA-2048 or ECC-256 with Shor's algorithm
# (year, physical qubits, target, architecture, label, label offset in points,
# assumes non-local connectivity)
# values read from Cain et al. 2026, Fig. 1b, except the last three; replace every
# value by the number from the original paper and add the bib key as a comment;
# TODO check the connectivity flag of every entry against Cain et al., Fig. 1b
ESTIMATES = [
    (2010, 6.5e8, "RSA", "sc", "Jones\net al.", (8, 0), False),  # TODO jones_2012
    (2014, 1.0e9, "RSA", "sc", "Fowler\net al.", (8, 0), False),  # TODO fowler_2012
    (
        2017,
        2.3e8,
        "RSA",
        "sc",
        "O'Gorman\nand Campbell",
        (-8, 0),
        False,
    ),  # TODO ogorman_2017
    (
        2019,
        1.8e8,
        "RSA",
        "sc",
        "Gheorghiu\nand Mosca",
        (8, 0),
        False,
    ),  # TODO gheorghiu_2019
    (
        2019,
        7.0e7,
        "ECC",
        "sc",
        "Gheorghiu\nand Mosca",
        (-8, 0),
        False,
    ),  # same paper, ECC-256
    (2019, 2.0e7, "RSA", "sc", "Gidney\nand Ekerå", (8, -3), False),  # TODO gidney_2021
    (2025, 5.0e7, "ECC", "sc", "Dallaire-\nDemers et al.", (-8, 0), False),  # TODO
    (2025, 2.0e7, "RSA", "na", "Zhou\net al.", (8, 0), True),  # TODO
    (
        2025,
        9.0e5,
        "RSA",
        "sc",
        "Gidney",
        (-8, 4),
        False,
    ),  # gidney_2025: 897 864
    (2025, 5.0e5, "ECC", "sc", "Babbush\net al.", (-8, -6), False),  # TODO
    (2026, 1.1e6, "RSA", "na", "Webster\net al.", (8, 0), True),  # TODO
    (2026, 1.0e5, "RSA", "sc", "Webster\net al.", (8, 0), True),  # TODO
    (
        2026,
        2.3e4,
        "RSA",
        "cat",
        "Alice\nand Bob",
        (8, 3),
        True,
    ),  # alice_bob_2026: 22 593
    (
        2026,
        1.9e4,
        "ECC",
        "ion",
        "IonQ",
        (-8, 0),
        True,
    ),  # ionq_2026: 19 397
    (
        2026,
        13255,
        "RSA",
        "na",
        "Cain\net al.",
        (8, -9),
        True,
    ),  # cain_2026: 13 255 -> 10.48550/arXiv.2603.28627
    (
        2026,
        11961,
        "ECC",
        "na",
        "",
        (0, 0),
        True,
    ),  # cain_2026: 11 961 -> 10.48550/arXiv.2603.28627
]

ARCHITECTURES = [
    ("sc", "superconducting", "#0072B2"),
    ("na", "neutral atoms", "#009E73"),
    ("ion", "trapped ions", "#D55E00"),
    ("cat", "cat qubits", "#CC79A7"),
]
COLOUR = {}
for key, _, colour in ARCHITECTURES:
    COLOUR[key] = colour

MARKER = {"RSA": "s", "ECC": "o"}

FIGURES_DIR = "results/other"


# ---------------------------------------------------------------------------
# estimates.pdf: resource estimates over time
# ---------------------------------------------------------------------------


def figure_estimates():
    fig, ax = plt.subplots(figsize=(6.2, 3.4), layout="constrained")

    # one marker per estimate, shape by target, colour by architecture
    for year, qubits, target, arch, label, offset, non_local in ESTIMATES:
        ax.plot(
            year,
            qubits,
            MARKER[target],
            ms=7,
            mfc=COLOUR[arch],
            mec="black",
            mew=0.5,
            zorder=3,
        )
        if label:
            ax.annotate(
                label + ("*" if non_local else ""),
                (year, qubits),
                xytext=offset,
                textcoords="offset points",
                fontsize=7.5,
                ha="left" if offset[0] > 0 else "right",
                va="center",
                linespacing=0.95,
            )

    ax.set_yscale("log")
    ax.set_ylim(3e3, 3e9)
    ax.set_xlim(2008.5, 2028.5)
    ax.set_xticks([2010, 2014, 2018, 2022, 2026])
    ax.set_xlabel("Year")
    ax.set_ylabel("Physical qubits")

    # full frame as in Cain et al., horizontal grid as in the other figures,
    # minor ticks off after the log scale is set, which would re-enable them,
    # then one small tick per year on the x axis
    for side in ["top", "right"]:
        ax.spines[side].set_visible(True)
    ax.grid(True, axis="y", which="major")
    ax.minorticks_off()
    ax.set_xticks(range(2009, 2029), minor=True)

    # legend: shapes first, then colours, then the connectivity note
    handles = [
        Line2D(
            [],
            [],
            marker="s",
            ls="none",
            mfc="white",
            mec="black",
            mew=0.5,
            ms=7,
            label="RSA-2048",
        ),
        Line2D(
            [],
            [],
            marker="o",
            ls="none",
            mfc="white",
            mec="black",
            mew=0.5,
            ms=7,
            label="ECC-256",
        ),
    ]
    for key, name, colour in ARCHITECTURES:
        handles.append(Patch(facecolor=colour, label=name))
    handles.append(
        Line2D(
            [],
            [],
            marker="$*$",
            ls="none",
            color="black",
            ms=5,
            mew=0,
            label="assumes non-local connectivity",
        )
    )
    ax.legend(
        handles=handles,
        loc="lower left",
        fontsize=7.5,
        frameon=True,
        edgecolor="#8a8985",
        fancybox=False,
        ncol=1,
    )
    save(fig, f"{FIGURES_DIR}/estimates.pdf")


# ---------------------------------------------------------------------------
# calibration_days_<device>.pdf: calibration values of every qubit and coupling
# over the measurement days, one figure per QPU
# ---------------------------------------------------------------------------

DEVICES = [
    ("ibm_kingston", "kingston"),
    ("ibm_fez", "fez"),
    ("ibm_marrakesh", "marrakesh"),
]

CALIBRATION_FIGURES_DIR = "results/figures"

# (key, title, colour of the median line), in the order of the grid
PANELS = [
    ("sx", "SX error rate", BAR_BLUES[0]),
    ("cz", "CZ error rate", BAR_BLUES[0]),
    ("readout", "Readout error", BAR_BLUES[0]),
    ("T1", r"$T_1$ ($\mu$s)", "#D55E00"),
    ("T2", r"$T_2$ ($\mu$s)", "#D55E00"),
]
GREY = "#c4c4c4"


# data per day: {panel: {qubit or coupling: value}}


# experiment 1: calibration file of a day, in the format of the IBM backend properties
def load_calibration_file(path):
    with open(path) as file:
        properties = json.load(file)
    values = {"sx": {}, "cz": {}, "readout": {}, "T1": {}, "T2": {}}
    names = {"T1": "T1", "T2": "T2", "readout_error": "readout"}
    for qubit, parameters in enumerate(properties["qubits"]):
        for parameter in parameters:
            if parameter["name"] in names:
                values[names[parameter["name"]]][qubit] = parameter["value"]
    for gate in properties["gates"]:
        if gate["gate"] == "sx":
            key = gate["qubits"][0]
        elif gate["gate"] == "cz":
            # some devices list a coupling in both directions, keep it once
            key = tuple(sorted(gate["qubits"]))
        else:
            continue
        for parameter in gate["parameters"]:
            if parameter["name"] == "gate_error":
                values[gate["gate"]][key] = parameter["value"]
    return values


# experiment 2: "calibration" field of a hardware result file
def load_result_file(path):
    with open(path) as file:
        calibration = json.load(file)["calibration"]
    values = {"sx": {}, "cz": {}, "readout": {}, "T1": {}, "T2": {}}
    for qubit in calibration["qubits"]:
        values["T1"][qubit["qubit"]] = qubit["T1_us"]
        values["T2"][qubit["qubit"]] = qubit["T2_us"]
        values["readout"][qubit["qubit"]] = qubit["readout_error"]
    for gate in calibration["single_qubit_gates"]:
        if gate["gate"] == "sx":
            values["sx"][gate["qubit"]] = gate["gate_error"]
    for gate in calibration["two_qubit_gates"]:
        if gate["gate"] == "cz":
            values["cz"][tuple(sorted(gate["qubits"]))] = gate["gate_error"]
    return values


# {day: values} of a device, both experiments
def load_days(device):
    days = {}
    for path in glob.glob(f"results/experiment1/calibration/{device}_*.json"):
        day = path[-13:-5]
        days[day] = load_calibration_file(path)
    # one hardware run per day is enough, all runs of a day share the calibration
    for path in sorted(glob.glob(f"results/experiment2/runs/raw/*_hardware_{device}_*.json")):
        with open(path) as file:
            day = json.load(file)["timestamp"][:10].replace("-", "")
        if day not in days:
            days[day] = load_result_file(path)
    return days


# the values of a qubit or coupling on all days, None if it is skipped:
# value missing on a day, gate error 1, T1 or T2 0
def line_of(key, panel, days, day_names):
    line = []
    for day in day_names:
        value = days[day][panel].get(key)
        if value is None:
            return None
        if panel in ("sx", "cz") and value == 1:
            return None
        if panel in ("T1", "T2") and value == 0:
            return None
        line.append(value)
    return line


# qubits with T1 or T2 of 0 or without T1 or T2 on any day (the device reports no
# value for a broken qubit): skipped in all panels, with their couplings
def dead_qubits(days, day_names):
    dead = set()
    for day in day_names:
        for panel in ("T1", "T2"):
            for qubit in days[day]["readout"]:  # every qubit has a readout entry
                value = days[day][panel].get(qubit)
                if value is None or value == 0:
                    dead.add(qubit)
    return dead


def figure_calibration_days(device, short_name):
    # 1. collect: one line per qubit or coupling and panel
    days = load_days(device)
    day_names = sorted(days)  # chronological
    dead = dead_qubits(days, day_names)
    lines = {}  # {panel: [[value per day], ...]}
    for panel, _, _ in PANELS:
        lines[panel] = []
        for key in sorted(days[day_names[0]][panel]):
            if panel == "cz":
                if key[0] in dead or key[1] in dead:
                    continue
            elif key in dead:
                continue
            line = line_of(key, panel, days, day_names)
            if line is not None:
                lines[panel].append(line)

    # 2. calculate: median per day, share of lines with max > 2 * min
    medians = {}  # {panel: [median per day]}
    shares = {}  # {panel: share}
    for panel, _, _ in PANELS:
        medians[panel] = []
        for index in range(len(day_names)):
            day_values = []
            for line in lines[panel]:
                day_values.append(line[index])
            medians[panel].append(statistics.median(day_values))
        changed = 0
        for line in lines[panel]:
            if max(line) > 2 * min(line):
                changed += 1
        shares[panel] = changed / len(lines[panel])

    # 3. write
    day_labels = []
    for day in day_names:
        day_labels.append(f"{day[:4]}-{day[4:6]}-{day[6:]}")
    positions = list(range(len(day_names)))

    fig, axes = plt.subplots(2, 3, figsize=(6.2, 4.6), layout="constrained")
    cells = [axes[0][0], axes[0][1], axes[0][2], axes[1][0], axes[1][1]]
    for ax, (panel, title, colour) in zip(cells, PANELS):
        ax.set_title(title)
        for line in lines[panel]:
            ax.plot(positions, line, color=GREY, lw=0.3)
        ax.plot(positions, medians[panel], color=colour, lw=1.8, marker="o", ms=3.5)
        ax.set_yscale("log")
        ax.set_xticks(positions)
        ax.set_xticklabels(day_labels, rotation=90)

    legend_ax = axes[1][2]
    legend_ax.axis("off")
    handles = [
        Line2D([], [], color=BAR_BLUES[0], lw=1.8, marker="o", ms=3.5),
        Line2D([], [], color="#D55E00", lw=1.8, marker="o", ms=3.5),
        Line2D([], [], color=GREY, lw=0.8),
    ]
    labels = [
        "Median, error rates",
        "Median, relaxation times",
        "Individual qubits and couplings",
    ]
    legend_ax.legend(handles, labels, loc="center")

    path = f"{CALIBRATION_FIGURES_DIR}/calibration_days_{short_name}.pdf"
    save(fig, path)

    with open(path[:-4] + ".txt", "w") as file:
        for panel, title, _ in PANELS:
            file.write(f"{panel}\n")
            file.write(f"  plotted lines: {len(lines[panel])}\n")
            file.write(f"  share of lines with max > 2 * min: {shares[panel]:.3f}\n")
            for day_label, median in zip(day_labels, medians[panel]):
                file.write(f"  median {day_label}: {median:.4g}\n")
            file.write("\n")


# ---------------------------------------------------------------------------
# Write everything
# ---------------------------------------------------------------------------

setup_style()
figure_estimates()
for device, short_name in DEVICES:
    figure_calibration_days(device, short_name)

print("Written to", FIGURES_DIR, "and", CALIBRATION_FIGURES_DIR)
