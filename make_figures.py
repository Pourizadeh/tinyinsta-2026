"""Generate TinyInsta figures and their plotted values from raw Locust CSVs."""
import argparse
import csv
import math
from collections import Counter
from pathlib import Path
from statistics import median

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

LEVELS = (1, 2, 4, 8, 16, 32, 64)
FIELDS = ("T_START", "LATENCY_MS", "STATUS", "INSTANCE", "SERVER_MS", "ERROR")


def summarize(path, expected_instances):
    with path.open(newline="") as stream:
        reader = csv.DictReader(stream)
        if not set(FIELDS).issubset(reader.fieldnames or []):
            raise ValueError(f"{path}: colonnes Locust manquantes")
        rows = list(reader)
    if not rows:
        raise ValueError(f"{path}: aucune requête")
    successes = [r for r in rows if r["STATUS"] == "200" and not r["ERROR"]]
    if not successes:
        raise ValueError(f"{path}: aucune requête réussie")
    starts = [float(r["T_START"]) for r in rows]
    end = max(t + float(r["LATENCY_MS"]) / 1000 for t, r in zip(starts, rows))
    elapsed = end - min(starts)
    instances = {r["INSTANCE"] for r in rows if r["INSTANCE"]}
    pairs = [(float(r["LATENCY_MS"]), float(r["SERVER_MS"]))
             for r in successes if r["SERVER_MS"]]
    if len(instances) != expected_instances or len(pairs) != len(successes):
        print(f"À vérifier dans {path}: {len(instances)}/{expected_instances} instances, "
              f"{len(pairs)}/{len(successes)} temps serveur renseignés")
    return dict(
        fichier=path.name,
        requetes=len(rows),
        echecs=len(rows) - len(successes),
        instances_observees=len(instances),
        codes_http=" ".join(f"{k or 'vide'}={v}" for k, v in
                           sorted(Counter(r["STATUS"] for r in rows).items())),
        duree_observee_s=elapsed,
        debit_requetes_s=len(successes) / elapsed,
        latence_mediane_ms=median(float(r["LATENCY_MS"]) for r in successes),
        serveur_mediane_ms=median(y for _, y in pairs) if pairs else math.nan,
        ecart_client_serveur_median_ms=median(x - y for x, y in pairs) if pairs else math.nan,
    )


def save(out, name, fig, rows, cols):
    fig.tight_layout()
    fig.savefig(out / f"{name}.png", dpi=180, bbox_inches="tight")
    plt.close(fig)
    with (out / f"{name}.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=cols, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def plot(ax, rows, x, y, label=None, style="o-"):
    ax.plot([r[x] for r in rows], [r[y] for r in rows], style, label=label)
    ax.grid(alpha=0.25)


def part1(raw, out, evidence):
    def collect(pairs, factor, u, p, f):
        result = []
        for prefix, value in pairs:
            row = summarize(raw / f"part1_{prefix}.csv", 1)
            row.update(U=u, P=p, F=f, facteur=factor)
            row[factor] = value
            result.append(row)
            evidence.append(row)
        return result

    users = collect(zip(("u100", "base", "u10000"), (100, 1000, 10000)),
                    "U", None, 20, 20)
    posts = collect(((f"p{p}", p) for p in (10, 100, 1000)), "P", 100, None, 20)
    follow = collect(((f"f{f:02d}", f) for f in range(5, 101, 5)), "F", 120, 20, None)
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.8))
    for ax, rows, key, title in zip(axes, (users, posts), ("U", "P"),
                                  ("P = 20, F = 20", "U = 100, F = 20")):
        plot(ax, rows, key, "serveur_mediane_ms")
        ax.set(xlabel=key, ylabel="Temps serveur médian (ms)", title=title, xscale="log")
    fig.suptitle("Coût d’une timeline · N = 1, C = 1")
    save(out, "fig1a", fig, users + posts, ("facteur", "U", "P", "F", "serveur_mediane_ms"))
    fig, ax = plt.subplots(figsize=(7, 4))
    plot(ax, follow, "F", "serveur_mediane_ms", "Serveur")
    plot(ax, follow, "F", "latence_mediane_ms", "Client")
    ax.set(xlabel="Comptes suivis (F)", ylabel="Médiane (ms)",
           title="Timeline · U = 120, P = 20, N = 1, C = 1")
    ax.legend()
    save(out, "fig1b", fig, follow, ("U", "P", "F", "serveur_mediane_ms", "latence_mediane_ms"))


def capacity(raw, out, evidence, parts):
    def collect(stem, n, version):
        rows = []
        for c in LEVELS:
            row = summarize(raw / f"{stem}_c{c}.csv", n)
            row.update(N=n, C=c, version=version, little_ms=1000*c/row["debit_requetes_s"])
            rows.append(row)
            evidence.append(row)
        return rows

    baseline = collect("part2_n1", 1, "Avant")
    if "2" in parts:
        groups = {1: baseline, 2: collect("part2_n2", 2, "Avant"),
                  4: collect("part2_n4", 4, "Avant")}
        rows = [r for group in groups.values() for r in group]
        fig, ax = plt.subplots(figsize=(7, 4))
        for n, group in groups.items():
            plot(ax, group, "C", "debit_requetes_s", f"N = {n}")
        ax.set(xlabel="Utilisateurs Locust simultanés (C)", ylabel="Requêtes réussies/s",
               title="Capacité · base (U = 1 000, P = F = 20)", xticks=LEVELS)
        ax.legend()
        save(out, "fig2a", fig, rows, ("N", "C", "debit_requetes_s"))
        fig, axes = plt.subplots(1, 3, figsize=(11, 3.8))
        for ax, (n, group) in zip(axes, groups.items()):
            plot(ax, group, "C", "latence_mediane_ms", "Médiane observée")
            plot(ax, group, "C", "little_ms", "Little (C / débit)", "s--")
            ax.set(xlabel="Concurrence (C)", title=f"N = {n}")
        axes[0].set_ylabel("Temps (ms)")
        axes[0].legend(fontsize="small")
        fig.suptitle("Latence client · base (U = 1 000, P = F = 20)")
        save(out, "fig2b", fig, rows, ("N", "C", "latence_mediane_ms", "little_ms"))
    if "3" in parts:
        after = collect("part3_after", 1, "Après")
        fig, axes = plt.subplots(1, 2, figsize=(9, 4))
        for ax, key, label in zip(axes, ("debit_requetes_s", "latence_mediane_ms"),
                                  ("Requêtes réussies/s", "Latence médiane (ms)")):
            for group in (baseline, after):
                plot(ax, group, "C", key, group[0]["version"])
            ax.set(xlabel="Concurrence (C)", ylabel=label, xticks=LEVELS)
            ax.legend()
        fig.suptitle("Avant et après · N = 1, base (U = 1 000, P = F = 20)")
        save(out, "fig3", fig, baseline + after,
             ("version", "N", "C", "debit_requetes_s", "latence_mediane_ms"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--parts", nargs="+", choices=("1", "2", "3"), default=("1", "2", "3"))
    parser.add_argument("--raw", type=Path, default=Path("raw"))
    parser.add_argument("--out", type=Path, default=Path("figures"))
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    evidence = []
    try:
        if "1" in args.parts:
            part1(args.raw, args.out, evidence)
        if "2" in args.parts or "3" in args.parts:
            capacity(args.raw, args.out, evidence, args.parts)
    except (FileNotFoundError, ValueError) as error:
        parser.exit(1, f"{error}\n")
    columns = sorted({key for row in evidence for key in row})
    with (args.out / "controle_mesures.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=columns)
        writer.writeheader()
        writer.writerows(evidence)


if __name__ == "__main__":
    main()
