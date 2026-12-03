#!/usr/bin/env python3
"""Build the GitHub Pages site for the particle-brain somatic-coupling experiments.

Generates a static site in ./docs (served as-is by the empty Pages workflow):
  index.html            landing page / site map
  design/               experiment design documents (rendered markdown)
  analysis/             dated analysis reports (rendered markdown)
  screenshots/          interactive gallery + curated highlights + per-task pages
  data/                 metrics CSVs, npz records, telemetry, configs, plots
  assets/screenshots/   key-frame PNGs
  src/                  original markdown files (download)
  .github/workflows/   empty Pages workflow (no Jekyll)

Usage: python3 build_pages_site.py   (idempotent; wipes and rebuilds ./docs)
"""
import csv, json, os, re, shutil, sys
from pathlib import Path
import markdown as md_lib

ROOT = Path(__file__).resolve().parent
DOCS = ROOT / "docs"
RESULTS = ROOT / "results"
SMOKE = ROOT / "puppet_smoke"

colors = {"PASS": "#2ecc71", "FAIL": "#e05d5d"}

FAMILY_DESC = {
    "base": "Control run — no perturbations. The reference world: particle-life matter with 12 emergent brains.",
    "a1": "A1 — report/dynamics dissociation under self-model disruption (does the internal *report* degrade more than behavior?).",
    "e1": "E1 — authority sweep: urge_force × brain_gain grid (inverted-U test for novelty).",
    "d1_ctrl": "D1 control — drive-persistence baseline after neuron damage.",
    "d1_brief": "D1 brief — brief self-model disruption, then re-engagement after damage.",
    "d1_persist": "D1 persist — persistent self-model disruption, then re-engagement after damage.",
    "d2_intact": "D2 intact — repertoire diversity under motor blockage (intact brain).",
    "d2_disrupt": "D2 disrupt — same blockage with a disrupted brain (does the self-model protect flexibility?).",
    "j1_sat": "J1 saturated regime — controller satisfied, free energy F expected low.",
    "j1_desat_bg0": "J1 desaturated — brain_gain=0 + neuron damage: controller removed, aggregate drive error F held high.",
    "j1_desat_drift": "J1 desaturated + drifting world (environmental drift on top of the desaturated regime).",
    "j2": "J2 — reflexivity floor: does the intention–execution gap close as brain gain grows?",
    "l1": "L1 — one-shot latent kick: causal intervention, looking for self-corrective decay.",
    "l4": "L4 — out-of-distribution generalization under physics perturbation.",
    "e3": "E3 — force-factor sweep (body-autonomy axis of the physics).",
    "e4": "E4 — self-model disruption strength (dose-response on N/G/P/speed).",
    "e5": "E5 — weight drift in the brain.",
    "e6": "E6 — learning-rate comparison (frozen vs learned brain).",
    "m_": "M-family — metabolic complexity: brain size (motors/senses) × food constraint.",
    "deadbody": "Puppet experiment: dead body — electrical signaling disabled AND autonomous matter rules zeroed (a non-functioning body control).",
    "puppet_a8g5": "Perfect puppet a8g5 — autonomous matter rules zeroed, brain 'strings' active at urge_force=8 / brain_gain=5.",
    "puppet_a10g6": "Perfect puppet a10g6 — autonomous matter rules zeroed, brain 'strings' active at urge_force=10 / brain_gain=6.",
    "auton_a8g5": "Autonomy control a8g5 — same authority as the a8g5 puppet, but full autonomous matter dynamics.",
    "auton_a10g6": "Autonomy control a10g6 — same authority as the a10g6 puppet, but full autonomous matter dynamics.",
    "_calib": "Calibration run (not part of the hypothesis tests).",
}

PUPPET_SMOKE_DESC = {
    "autonomous": "Smoke: fully autonomous body (matter rules on), 2500 frames.",
    "dead_body": "Smoke: dead body (no electrical signaling, matter rules off), 2500 frames.",
    "puppet": "Smoke: perfect puppet (matter rules off, strings active), 2500 frames.",
}

# ---------------------------------------------------------------- helpers

def family_of(task: str) -> str:
    for key in sorted(FAMILY_DESC, key=len, reverse=True):
        if task.startswith(key.rstrip("_") + "_") or task == key:
            return key
    m = re.match(r"(m_[a-z]+_[a-z]+)", task)
    if m: return "m_"
    return task.split("_")[0]

def seed_of(task: str) -> str:
    m = re.search(r"_s(\d+)$", task)
    return m.group(1) if m else "—"

def esc(s): return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

def fmt(v, nd=3):
    try:
        f = float(v)
        if f != f: return "—"
        return f"{f:.{nd}f}"
    except (TypeError, ValueError):
        return "—"

# ---------------------------------------------------------------- theme

def nav(base: str) -> str:
    items = [
        ("🏠 Home", base + "index.html"),
        ("📚 Theory", base + "theory/index.html"),
        ("📊 Dec 1 report", base + "analysis/2026-12-01-report.html"),
        ("📈 Analysis", base + "analysis/index.html"),
        ("🧪 Design", base + "design/index.html"),
        ("🔦 Screenshots", base + "screenshots/index.html"),
        ("✨ Highlights", base + "screenshots/highlights.html"),
        ("🗂️ Data", base + "data/index.html"),
    ]
    links = "".join(f'<a href="{u}">{t}</a>' for t, u in items)
    return f'<nav class="topnav">{links}<span class="repo"><a href="https://github.com/GentianLine/particle-brain-experiments" target="_blank">GitHub ↗</a></span></nav>'

CSS = """
:root{--bg:#0b0e14;--panel:#121722;--edge:#232b3a;--fg:#dfe6f2;--mut:#8a97ad;--acc:#5ea0ff;--hi:#ffd166;}
*{box-sizing:border-box}html{scroll-behavior:smooth}
body{margin:0;background:var(--bg);color:var(--fg);font-family:ui-sans-serif,system-ui,-apple-system,'Segoe UI',Roboto,sans-serif;line-height:1.55;font-size:15px}
a{color:var(--acc);text-decoration:none}a:hover{text-decoration:underline}
.topnav{position:sticky;top:0;z-index:40;display:flex;gap:6px;align-items:center;flex-wrap:wrap;background:rgba(11,14,20,.92);backdrop-filter:blur(8px);border-bottom:1px solid var(--edge);padding:10px 24px;font-size:13.5px}
.topnav a{color:var(--fg);padding:5px 10px;border-radius:8px}.topnav a:hover{background:var(--panel);text-decoration:none;color:var(--acc)}
.topnav .repo{margin-left:auto;color:var(--mut)!important;font-size:12.5px}
.wrap{max-width:1100px;margin:0 auto;padding:36px 28px 70px}
.page{max-width:1500px}
h1{font-size:26px;letter-spacing:.2px;margin:0 0 8px}
h2{font-size:19px;border-bottom:1px solid var(--edge);padding-bottom:8px;margin-top:34px}
h3{font-size:16px;margin-top:26px}
.sub{color:var(--mut);font-size:14px;max-width:860px}
.prose{max-width:900px;margin:6px 0 26px}
.prose p{font-size:15.5px;line-height:1.7;color:var(--fg);margin:0 0 16px}
.prose p:last-child{margin-bottom:0}
code{background:#0e131d;border:1px solid var(--edge);border-radius:5px;padding:1px 6px;font-size:.9em;font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace}
pre{background:#0e131d;border:1px solid var(--edge);border-radius:10px;padding:14px 16px;overflow-x:auto;font-size:13px;line-height:1.45}
pre code{background:none;border:none;padding:0}
table{border-collapse:collapse;width:100%;margin:14px 0;font-size:13.5px}
th,td{border:1px solid var(--edge);padding:7px 10px;text-align:left;vertical-align:top}
th{background:#0e131d;color:var(--mut);font-weight:600}
tr:nth-child(even) td{background:#0d1119}
table td img{max-width:220px;border-radius:6px;display:block;cursor:zoom-in}
.note{background:#0e1a2b;border:1px solid #1f3a5f;border-left:4px solid var(--acc);border-radius:8px;padding:12px 16px;font-size:13.5px;color:#cfe0ff;margin:18px 0}
.warn{background:#1d1409;border:1px solid #4a3a17;border-left:4px solid var(--hi)}
card-grid, .cards{display:grid;grid-template-columns:repeat(auto-fill,minmax(250px,1fr));gap:16px;margin:18px 0}
.card{background:var(--panel);border:1px solid var(--edge);border-radius:12px;padding:16px 18px;display:block;color:var(--fg)}
.card:hover{border-color:var(--acc);text-decoration:none}
.card .t{font-weight:700;font-size:15px;margin-bottom:6px;color:var(--fg)}
.card .d{color:var(--mut);font-size:13px;line-height:1.45}
.badge{display:inline-block;border-radius:999px;padding:2px 10px;font-size:12px;font-weight:600;margin-right:6px}
.badge.pass{background:#12331f;color:#7ee2a2;border:1px solid #1f5c38}
.badge.fail{background:#331616;color:#f0a0a0;border:1px solid #5c2a2a}
.badge.fam{background:#141b29;color:var(--acc);border:1px solid #2a3550}
.kv{display:flex;gap:8px;flex-wrap:wrap;margin:10px 0}
.kv span{background:#0e131d;border:1px solid var(--edge);border-radius:6px;padding:3px 9px;font-variant-numeric:tabular-nums;font-size:12.5px}
.kv b{color:var(--mut);font-weight:500}
.grid-imgs{display:grid;grid-template-columns:repeat(auto-fill,minmax(280px,1fr));gap:16px;margin:16px 0}
.frame-card{background:var(--panel);border:1px solid var(--edge);border-radius:12px;overflow:hidden}
.frame-card img{width:100%;display:block;background:#000;cursor:zoom-in}
.frame-meta{padding:10px 12px;font-size:12.5px;color:var(--mut)}
.frame-meta b{color:var(--fg)}
footer{padding:26px 28px;color:var(--mut);font-size:12.5px;border-top:1px solid var(--edge);text-align:center}
.crumb{font-size:13px;color:var(--mut);margin-bottom:14px}
.lightbox{position:fixed;inset:0;background:rgba(0,0,0,.94);display:none;z-index:50;align-items:center;justify-content:center;padding:24px}
.lightbox.open{display:flex}
.lightbox img{max-width:92vw;max-height:92vh;border-radius:8px;box-shadow:0 10px 60px rgba(0,0,0,.6)}
.lb-cap{position:absolute;bottom:18px;left:50%;transform:translateX(-50%);color:#cfe0ff;font-size:14px;text-align:center;max-width:80vw}
.lb-x{position:absolute;top:16px;right:24px;color:#fff;font-size:34px;cursor:pointer;line-height:1}
.doc-layout{display:grid;grid-template-columns:230px minmax(0,1fr);gap:40px;align-items:start;margin-top:8px}
.toc{position:sticky;top:64px;max-height:calc(100vh - 90px);overflow:auto;background:var(--panel);border:1px solid var(--edge);border-radius:12px;padding:14px 16px;font-size:13px}
.toc-title{font-weight:700;color:var(--mut);text-transform:uppercase;letter-spacing:.5px;font-size:11.5px;margin-bottom:8px}
.toc ol,.toc ul{margin:0;padding-left:18px}
.toc li{margin:3px 0;line-height:1.35}
.toc a{color:var(--fg);text-decoration:none;display:block;border-radius:4px;padding:1px 4px}
.toc a:hover{background:#0e131d;color:var(--acc)}
.toc .toc-l3{padding-left:16px;color:var(--mut);font-size:12.5px}
.doc-body h2,.doc-body h3{scroll-margin-top:70px}
.figure{margin:22px 0;text-align:center;background:var(--panel);border:1px solid var(--edge);border-radius:12px;padding:16px}
.figure img{max-width:100%;height:auto;display:block;margin:0 auto;border-radius:8px}
.figure figcaption{color:var(--mut);font-size:13px;margin-top:10px}
@media(max-width:900px){.doc-layout{grid-template-columns:1fr}.toc{position:static;max-height:none}}
"""

PLOT_CSS = """
<style>
.plot-row{display:grid;grid-template-columns:minmax(0,560px) minmax(0,1fr);gap:30px;margin:26px 0;padding:20px;background:var(--panel);border:1px solid var(--edge);border-radius:14px;align-items:start}
.plot-fig{margin:0}
.plot-fig img{width:100%;height:auto;display:block;background:#fff;border-radius:10px;padding:6px}
.plot-txt h3{font-size:17px;margin:0 0 10px}
.plot-txt p{font-size:14px;line-height:1.55;color:var(--fg);margin:8px 0}
.plot-txt .kv{margin-top:12px}
@media(max-width:820px){.plot-row{grid-template-columns:1fr;gap:16px}}
</style>
"""

LIGHTBOX_JS = """
<script>
document.addEventListener('click',function(e){
  var img=e.target.closest('img[zoom]');if(!img)return;
  var lb=document.getElementById('lb');var cap=document.getElementById('lbcap');
  var big=new Image();big.src=img.src;cap.textContent=img.alt||'';
  document.getElementById('lbimg').src=img.src;
lb.classList.add('open');
});
function lbc(){document.getElementById('lb').classList.remove('open')}
document.addEventListener('keydown',function(e){if(e.key==='Escape')lbc()});
</script>
"""

def page(title: str, base: str, body: str, extra_head: str = "") -> str:
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)} — particle-brain experiments</title>
<link rel="stylesheet" href="{base}style.css">{extra_head}
</head><body>
{nav(base)}
<div class="wrap page">{body}</div>
<footer>particle-brain · somatic-coupling experiments · <a href="https://github.com/GentianLine/particle-brain-experiments" target="_blank">source repo ↗</a> · all runs are one computation — no result here establishes consciousness (theory §17)</footer>
<div id="lb" class="lightbox"><span class="lb-x" onclick="lbc()">×</span><img id="lbimg" alt=""><div class="lb-cap" id="lbcap"></div></div>
{LIGHTBOX_JS}
</body></html>"""

# ---------------------------------------------------------------- steps

def wipe():
    if DOCS.exists():
        shutil.rmtree(DOCS)
    for d in [DOCS / "assets/screenshots", DOCS / "data/tasks", DOCS / "data/metrics",
              DOCS / "data/plots", DOCS / "design", DOCS / "analysis", DOCS / "notes",
              DOCS / "screenshots", DOCS / "src", DOCS / "theory"]:
        d.mkdir(parents=True)

def copy_assets():
    n_png = 0
    for taskdir in sorted(RESULTS.iterdir()):
        ss = taskdir / "screenshots"
        if not ss.is_dir(): continue
        dest = DOCS / "assets/screenshots" / taskdir.name
        dest.mkdir(parents=True, exist_ok=True)
        for png in sorted(ss.glob("*.png")):
            shutil.copy2(png, dest / png.name); n_png += 1
    if SMOKE.exists():
        for sm in sorted(SMOKE.iterdir()):
            ss = sm / "screenshots"
            if not ss.is_dir(): continue
            dest = DOCS / "assets/screenshots" / f"puppet_smoke_{sm.name}"
            dest.mkdir(parents=True, exist_ok=True)
            for png in sorted(ss.glob("*.png")):
                shutil.copy2(png, dest / png.name); n_png += 1
    # plots
    for p in sorted((RESULTS / "plots").glob("*.png")):
        shutil.copy2(p, DOCS / "data/plots" / p.name)
    # metrics csvs (skip caches)
    for c in sorted((RESULTS / "metrics").glob("*.csv")):
        shutil.copy2(c, DOCS / "data/metrics" / c.name)
    # summary
    shutil.copy2(RESULTS / "summary.json", DOCS / "data/summary.json")
    # per-task compact records
    for taskdir in sorted(RESULTS.iterdir()):
        has = [taskdir / f for f in ["metrics.npz", "metrics_meta.json", "telemetry.csv", "config.json", "manifest.json"] if (taskdir / f).exists()]
        if not has: continue
        dest = DOCS / "data/tasks" / taskdir.name
        dest.mkdir(parents=True, exist_ok=True)
        for f in has:
            shutil.copy2(f, dest / f.name)
    # static assets (diagrams etc.) shipped with the site
    for a in sorted((ROOT / "assets").glob("*")):
        if a.is_file():
            shutil.copy2(a, DOCS / "assets" / a.name)
    # original markdown (download)
    src_files = [ROOT / n for n in ["METABOLIC_COMPLEXITY_EXPERIMENT.md", "PUPPET_EXPERIMENT_DESIGN.md",
                                    "ANALYSIS_2026-11-28.md", "RESULTS_2026-11-27_interpretation.md",
                                    "AGENT_PROMPT_stomachs_plants.md",
                                    "stomachs-and-plants.md", "SOMATIC_COUPLING_EXPERIMENT_DESIGN.md"]]
    src_files += [RESULTS / n for n in ["REPORT_2026-12-01.md", "summary.md", "SCREENSHOTS.md", "SCREENSHOTS_HIGHLIGHTS.md"]]
    src_files += sorted((ROOT / "theory").glob("*.md"))
    for f in src_files:
        if f.exists():
            shutil.copy2(f, DOCS / "src" / f.name)
    return n_png

def relink(text: str) -> str:
    """Rewrite markdown link targets to site paths (pages sit one level under docs/)."""
    mapping = {
        "results/REPORT_2026-12-01.md": "../analysis/2026-12-01-report.html",
        "REPORT_2026-12-01.md": "../analysis/2026-12-01-report.html",
        "ANALYSIS_2026-11-28.md": "../analysis/2026-11-28-full-analysis.html",
        "RESULTS_2026-11-27_interpretation.md": "../analysis/2026-11-27-first-run.html",
        "METABOLIC_COMPLEXITY_EXPERIMENT.md": "../design/metabolic-complexity.html",
        "PUPPET_EXPERIMENT_DESIGN.md": "../design/puppet-experiment.html",
        "results/summary.json": "../data/summary.json",
        "summary.json": "../data/summary.json",
        "results/summary.md": "../data/index.html",
        "summary.md": "../data/index.html",
        "SCREENSHOTS_HIGHLIGHTS.md": "../screenshots/highlights.html",
        "screenshots_highlights.html": "../screenshots/highlights.html",
        "SCREENSHOTS.md": "../screenshots/all-tasks.html",
        "screenshots.html": "../screenshots/index.html",
    }
    def repl(m):
        target = m.group(1).strip()
        if target.startswith(("http", "#", "mailto:")) or target.startswith("../"):
            return m.group(0)
        for k, v in mapping.items():
            if target == k:
                return f"]({v})"
        # results/plots images
        if target.startswith("results/plots/") or target.startswith("plots/"):
            return "](" + "../data/" + target.replace("results/", "") + ")"
        return m.group(0)
    text = re.sub(r"\]\(([^)]+)\)", repl, text)
    # bare relative image refs ![..](task/screenshots/frame.png) -> assets
    def img_repl(m):
        target = m.group(1).strip()
        if "/screenshots/frame_" in target and not target.startswith("../"):
            return f"](../assets/screenshots/{target.split('/screenshots/')[1]})"
        return m.group(0)
    text = re.sub(r"!\[[^]]*\]\(([^)]+)\)", img_repl, text)
    return text

def render_md(src: Path, title: str, intro: str) -> str:
    raw = src.read_text()
    body = md_lib.markdown(relink(raw), extensions=["tables", "fenced_code"])
    head = f'<div class="crumb"><a href="../index.html">Home</a> / {esc(title)}</div>'
    head += f'<h1>{esc(title)}</h1><p class="sub">{intro}</p>'
    return page(title, "../", head + body)

# ---- TOC-aware rendering for long theory papers

def _slugify(text: str) -> str:
    s = re.sub(r"<[^>]+>", "", text)
    s = re.sub(r"[\u2018\u2019\u201c\u201d]", "", s)
    s = re.sub(r"[^\w\s-]", "", s).strip().lower()
    return re.sub(r"\s+", "-", s) or "section"

def _inject_header_ids(html: str):
    """Assign ids to h2/h3; return (html, [(level:int, text:str, id:str), ...])."""
    seen = {}
    items = []

    def repl(m):
        tag, inner = m.group(1), m.group(2)
        base = _slugify(inner)
        n = seen.get(base, 0); seen[base] = n + 1
        hid = base if n == 0 else f"{base}-{n}"
        items.append((int(tag[1]), inner.strip(), hid))
        return f'<{tag} id="{hid}">{inner}</{tag}>'

    html2 = re.sub(r"<(h[23])>(.*?)</\1>", repl, html)
    return html2, items

def _toc_html(items) -> str:
    if not items:
        return ""
    rows = "".join(
        f'<li class="toc-l{lvl}"><a href="#{hid}">{esc(inner)}</a></li>' for lvl, inner, hid in items)
    return f'<nav class="toc"><div class="toc-title">On this page</div><ol>{rows}</ol></nav>'

def render_paper(src: Path, title: str, intro: str) -> str:
    """Render a long markdown document with a sticky 'On this page' table of contents."""
    raw = src.read_text()
    body = md_lib.markdown(relink(raw), extensions=["tables", "fenced_code"])
    body, items = _inject_header_ids(body)
    toc = _toc_html(items)
    head = (f'<div class="crumb"><a href="../index.html">Home</a> / '
            f'<a href="index.html">Theory</a> / {esc(title)}</div>'
            f'<h1>{esc(title)}</h1><p class="sub">{intro}</p>')
    return page(title, "../", f"{head}<div class=\"doc-layout\"><aside>{toc}</aside><div class=\"doc-body\">{body}</div></div>")

# ---------------------------------------------------------------- markdown pages

def build_doc_pages():
    (DOCS / "design" / "metabolic-complexity.html").write_text(render_md(
        ROOT / "METABOLIC_COMPLEXITY_EXPERIMENT.md", "M-family: Metabolic complexity × constraint",
        "Design document for the M-family experiment: does morphological constraint select for neural (behavioral) complexity?"))
    (DOCS / "design" / "puppet-experiment.html").write_text(render_md(
        ROOT / "PUPPET_EXPERIMENT_DESIGN.md", "The 'perfect puppet' body — redesigned experiment",
        "Why force_factor=0 never produced a puppet, and the redesign: zero only the autonomous matter rules, keep the brain's strings, crank authority."))
    (DOCS / "analysis" / "2026-11-27-first-run.html").write_text(render_md(
        ROOT / "RESULTS_2026-11-27_interpretation.md", "First full run — interpretation & fixes (2026-11-27)",
        "Per-hypothesis reading of the first run, the code fixes made this session, and why most FAILs were measurement issues."))
    (DOCS / "analysis" / "2026-11-28-full-analysis.html").write_text(render_md(
        ROOT / "ANALYSIS_2026-11-28.md", "Full data analysis & next steps (2026-11-28)",
        "74 multi-seed tasks + 27 exploratory runs: the good news, the bad news, and the surprising N–G anti-correlation."))
    (DOCS / "analysis" / "2026-12-01-report.html").write_text(render_md(
        RESULTS / "REPORT_2026-12-01.md", "Latest results report (2026-12-01)",
        "Protocol v2 dataset: 159 ok tasks, seeds 7–11, 20k/50k-frame runs. Verdicts for all 17 tests and the reading of each main result."))
    (DOCS / "notes" / "agent-prompt-stomachs-plants.html").write_text(render_md(
        ROOT / "AGENT_PROMPT_stomachs_plants.md", "Agent prompt: stomachs & plants",
        "Working agent prompt for the stomach/plant extension experiments."))
    (DOCS / "design" / "stomachs-and-plants.html").write_text(render_md(
        ROOT / "stomachs-and-plants.md", "Stomachs & plants — design spec",
        "The implementer-facing design spec for the stomach/plant metabolic cycle (consumers + producers) that powers the M-family experiment."))

def build_brain_anatomy():
    # Worked example numbers (verified against brain.rs forward pass)
    x = [0.80, -0.35]
    W1 = {0: [0.42, -0.18], 1: [-0.30, 0.55], 2: [0.11, 0.27]}
    W2 = {0: [0.35, -0.22, 0.40], 1: [-0.50, 0.61, -0.15], 2: [0.20, 0.12, 0.33]}
    Wout = {0: [0.60, -0.45, 0.28]}
    import math
    h1 = [math.tanh(sum(W1[h][s]*x[s] for s in range(2))) for h in range(3)]
    h2 = [math.tanh(sum(W2[h][j]*h1[j] for j in range(3))) for h in range(3)]
    out0 = math.tanh(sum(Wout[0][h]*h2[h] for h in range(3)))

    def grid(rows, cols, cells, rowlab=None, collab=None, hl_cells=frozenset()):
        """cells[r][c]; returns a styled table string."""
        head = '<tr><th></th>' + ''.join(f'<th class="num">{c}</th>' for c in cols) + '</tr>'
        body = []
        for r in range(len(rows)):
            tds = [f'<td class="rowlab">{rowlab[r]}</td>']
            for c in range(len(cols)):
                cls = 'num hl' if (r, c) in hl_cells else 'num'
                tds.append(f'<td class="{cls}">{cells[r][c]}</td>')
            body.append('<tr>' + ''.join(tds) + '</tr>')
        return f'<table class="wg">{head}{"".join(body)}</table>'

    def fmt(v): return f'{v:+.3f}'

    w1_cells = [[fmt(W1[h][s]) for s in range(2)] for h in range(3)]
    w2_cells = [[fmt(W2[h][j]) for j in range(3)] for h in range(3)]
    wout_cells = [[fmt(Wout[0][h]) for h in range(3)]]

    # forward-pass trace rows (the white path in the diagram)
    def line(name, expr, val):
        return f'<tr><td class="rowlab">{name}</td><td class="expr">{expr}</td><td class="num res">{val}</td></tr>'

    trace = []
    for h in range(3):
        terms = ' + '.join(f'({fmt(W1[h][s])})·({fmt(x[s])})' for s in range(2))
        pre = sum(W1[h][s]*x[s] for s in range(2))
        trace.append(line(f'h₁[{h}]', f'tanh( {terms} ) = tanh( {pre:+.4f} )', fmt(h1[h])))
    for h in range(3):
        terms = ' + '.join(f'({fmt(W2[h][j])})·({fmt(h1[j])})' for j in range(3))
        pre = sum(W2[h][j]*h1[j] for j in range(3))
        trace.append(line(f'h₂[{h}]', f'tanh( {terms} ) = tanh( {pre:+.4f} )', fmt(h2[h])))
    terms = ' + '.join(f'({fmt(Wout[0][h])})·({fmt(h2[h])})' for h in range(3))
    pre = sum(Wout[0][h]*h2[h] for h in range(3))
    trace.append(line('m[0]', f'tanh( {terms} ) = tanh( {pre:+.4f} )', fmt(out0)))

    lr, teach = 0.01, 0.30
    learn = [
        ('Wout[0][h₂₀]', f'{lr} · {teach} · ({fmt(h2[0])})', f'+{lr*teach*h2[0]:.5f}'),
        ('W2[h₂₁][h₁₀]', f'{lr} · {teach} · ({fmt(h1[0])})', f'+{lr*teach*h1[0]:.5f}'),
        ('W1[h₁₀][xₛ₀]', f'{lr} · {teach} · ({fmt(x[0])})', f'+{lr*teach*x[0]:.5f}'),
    ]

    body = f"""
<div class="crumb"><a href="index.html">Design</a> / Brain anatomy</div>
<h1>Brain anatomy — how senses, hidden layers &amp; motors connect</h1>
<p class="sub">A plain-English tour of one brain: what each layer is, how a signal flows through it, and what the weights actually are. The diagram below is the map; the worked example under it walks one real number through every weight.</p>

<figure class="figure"><img src="../assets/brain-layers.svg" alt="Brain layers: sense to hidden to motor" style="max-width:100%;background:#0f172a;border-radius:12px"></figure>

<h2>The four pieces</h2>
<table>
<tr><th style="width:190px">Layer</th><td>What it is &amp; what it does each frame</td></tr>
<tr><td><b>Sense neurons</b> <span class="badge fam">S</span></td><td>Free-drifting particles that <b>read the local body</b>: each counts matter in a small cone around it and emits a <b>signal</b> (0–1: how much of its target color is nearby). These signals are the brain's inputs <code>x[s]</code>. They also carry the brain's "live" metric back to the world.</td></tr>
<tr><td><b>Hidden layer 1</b> <span class="badge fam">H</span></td><td>Intermediate units. Each computes a weighted sum of all sense signals, squashed by <code>tanh</code>. This is where raw counts start to become something interpretable.</td></tr>
<tr><td><b>Hidden layer 2</b> <span class="badge fam">H</span></td><td>A second round of mixing over hidden-1 outputs. Two layers (no recurrence) let the brain combine senses in a non-linear way before deciding what to do.</td></tr>
<tr><td><b>Motor neurons</b> <span class="badge fam">M</span></td><td>The outputs. Each computes a weighted sum of hidden-2, squashed by <code>tanh</code>, giving <code>neuron_mods[m]</code> in [−1, 1]. A firing motor <b>pushes/pulls the same-color matter</b> within <code>urge_radius</code>: force = <code>neuron_mods · brain_gain · urge_force · fall(dist/urge_radius)</code>. These are the "puppet strings" — the only way the brain moves the body.</td></tr>
</table>

<div class="note"><b>Why it's a feed-forward net, not a loop.</b> Inside one frame the signal only flows forward: sense → hidden₁ → hidden₂ → motor. There is no recurrent connection between frames in the net itself; the "memory" comes from the world (the body keeps moving) and from weights that <i>persist</i> across frames as they learn.</div>

<h2>The width H is not a knob — it's computed</h2>
<p class="sub">Each brain gets a fixed <b>1024-float weight budget</b>. The three matrices (W1 = S×H, W2 = H×H, Wout = M×H) must fit inside it, so the hidden width is forced to be the largest integer ≤ 32 where <code>S·H + H² + M·H ≤ 1024</code>. More sense/motor neurons → a wider action space to express → the budget buys more hidden units.</p>
<table>
<tr><th>Senses S × Motors M</th><th>Hidden H</th><th>Budget used</th></tr>
<tr><td>3 × 6 (few options)</td><td class="num">27</td><td class="num">972 / 1024</td></tr>
<tr><td>7 × 17 (current baseline)</td><td class="num">22</td><td class="num">1012 / 1024</td></tr>
<tr><td>12 × 24 (more options)</td><td class="num">18</td><td class="num">972 / 1024</td></tr>
<tr><td>20 × 40 (many, shallow)</td><td class="num">13</td><td class="num">949 / 1024</td></tr>
</table>

<h2>Worked example — one tiny brain (S = 2, H = 3, M = 1)</h2>
<p class="sub">To keep the arithmetic legible we shrink a brain to 2 senses, 3 hidden units per layer, and 1 motor. The white path in the diagram is exactly this: sense 0 → hidden₁[0] → hidden₂[0] → motor 0. Every weight below is a real value; nothing is symbolic.</p>

<h3>Inputs — what the senses see</h3>
<div class="kv"><span><b>x₀ (sense 0)</b> +0.800</span><span><b>x₁ (sense 1)</b> −0.350</span></div>

<h3>Forward pass — weight by weight</h3>
<table class="wg">
<tr><th style="width:240px">Weight matrix (rows = target unit, cols = source)</th></tr>
<tr><td><b>W1</b> — sense → hidden₁ &nbsp;<span class="sub" style="font-weight:400">(3 rows × 2 cols)</span></td></tr>
<tr><td>{grid([f'h₁[{i}]' for i in range(3)], [f'x{i}' for i in range(2)], w1_cells, rowlab=[f'h₁[{i}]' for i in range(3)])}</td></tr>
<tr><td><b>W2</b> — hidden₁ → hidden₂ &nbsp;<span class="sub" style="font-weight:400">(3 × 3)</span></td></tr>
<tr><td>{grid([f'h₂[{i}]' for i in range(3)], [f'h₁{j}' for j in range(3)], w2_cells, rowlab=[f'h₂[{i}]' for i in range(3)])}</td></tr>
<tr><td><b>Wout</b> — hidden₂ → motor &nbsp;<span class="sub" style="font-weight:400">(1 × 3)</span></td></tr>
<tr><td>{grid([f'm[{i}]' for i in range(1)], [f'h₂{j}' for j in range(3)], wout_cells, rowlab=[f'm[0]'])}</td></tr>
</table>

<p class="sub">Now flow the numbers through. Each unit = <code>tanh(Σ weight · input)</code>:</p>
<table class="trace">
<tr><th style="width:120px">Unit</th><th>Computation</th><th style="width:120px">Result</th></tr>
{''.join(trace)}
</table>
<p>The single motor fires at <b>{fmt(out0)}</b>. With the standard physics (<code>brain_gain = 1.5</code>, <code>urge_force = 0.2</code>) that becomes a drive of <code>{out0:.3f} × 1.5 = {out0*1.5:.3f}</code>, then scaled by distance falloff — the actual force on nearby same-color matter this frame.</p>

<h3>Learning — how the weights change</h3>
<p class="sub">When the brain's needs are not met, an aggregate <b>teach</b> signal is produced and a delta rule nudges every weight: <code>W += lr · teach · (activation on the back side)</code>, with <code>lr = 0.01</code>. For <code>teach = {teach}</code>:</code></p>
<table class="trace">
<tr><th style="width:200px">Weight updated</th><th>ΔW = lr · teach · activation</th><th style="width:130px">Change</th></tr>
{''.join(f'<tr><td class="rowlab">{n}</td><td class="expr">{e}</td><td class="num res">{d}</td></tr>' for n, e, d in learn)}
</table>
<p>That's the whole loop: senses read the body → two tanh layers mix it → a motor pushes the body → if the result didn't meet the brain's needs, every weight shifts a little. Repeat over thousands of frames and the weights settle into behavior.</p>

<h2>Where this shows up in the results</h2>
<p class="sub">Because the net is small and the budget fixed, its <b>authority is limited</b>: the E1 authority sweep found that cranking <code>brain_gain</code>/<code>urge_force</code> in the tested range barely changes behavior — the physics dominates. And because the weights are what persist, disrupting them (the D/A/L self-model tests) degrades the brain's <i>report</i> more than its <i>behavior</i>. See the <a href="../analysis/2026-12-01-report.html">Dec 1 report</a> and the <a href="puppet-experiment.html">perfect-puppet redesign</a> (which zeroes the body's own dynamics so only these "strings" move matter).</p>
<p><a href="index.html">← Design index</a> · <a href="../theory/index.html">Theory →</a></p>
"""
    extra = ('<style>.wg{margin:8px 0}.wg th,.wg td{border:1px solid var(--edge);padding:6px 10px;text-align:center;'
             'font-variant-numeric:tabular-nums;font-size:13px}.wg th{background:#0e131d;color:var(--mut)}'
             '.wg .rowlab{text-align:left;color:var(--mut);font-family:ui-monospace,Menlo,monospace;font-size:12.5px;background:#0d1119}'
             '.wg .num.hl{background:#14283f;color:var(--hi);border-color:#2a4straight}</style>'.replace("#2a4straight", "#2a4a6f"))
    (DOCS / "design" / "brain-anatomy.html").write_text(page("Brain anatomy", "../", body, extra_head=extra))

def build_theory_pages():
    # canonical paper (v2) — the primary Theory page
    (DOCS / "theory" / "somatic-coupling-final-v2.html").write_text(render_paper(
        ROOT / "theory/somatic-coupling-final-v2.md",
        "Somatic Coupling & the Origin of Drives — working paper v2",
        "The current theory: drives (urges, motivations) are evolutionary solutions to physical control gaps, and a self-model generates stronger, more persistent drives. Part I is the testable structural core; Part IV is the experimental design this repo runs."))
    # version history
    (DOCS / "theory" / "somatic-coupling-final.html").write_text(render_paper(
        ROOT / "theory/somatic-coupling-final.md",
        "Somatic Coupling & the Attention Schema — polished paper v1",
        "Earlier polished version integrating attention-schema theory (Graziano) and Schurger's formalization; reframes the hard problem as 'this is why we believe we are conscious.'"))
    (DOCS / "theory" / "somatic-coupling-base.html").write_text(render_paper(
        ROOT / "theory/somatic-coupling.md",
        "Somatic Coupling as Lived Constraint — base paper v3",
        "The structural core: consciousness grows in the control gap between decision and execution, under specific structural conditions."))
    # experiment design protocol (Part IV made concrete) + thought experiment
    (DOCS / "theory" / "experiment-design.html").write_text(render_paper(
        ROOT / "SOMATIC_COUPLING_EXPERIMENT_DESIGN.md",
        "Experiment design & protocol",
        "The master protocol: what to measure, what to sweep, and what would count as disconfirmation — the concrete bridge from theory (Part IV) to the runs in this repo."))
    (DOCS / "theory" / "thought-experiment-latent-space.html").write_text(render_paper(
        ROOT / "theory/thought-experiment-stabilization-latent-space.md",
        "Thought experiment: stabilization & latent-space physics",
        "A worked thought experiment on how long a run must be and what the brain's latent space encodes — the conceptual basis for the latent-space battery."))

    # ---- Theory index
    cards = [
        ("📄 Somatic Coupling & the Origin of Drives (v2)", "somatic-coupling-final-v2.html",
         "The current, canonical paper. Testable structural core (Part I) + physics bridge + hard-problem reframing + experimental design."),
        ("🧬 Attention Schema version (v1)", "somatic-coupling-final.html",
         "Polished paper integrating attention-schema theory; 'why we believe we are conscious.'"),
        ("📐 Base structural core (v3)", "somatic-coupling-base.html",
         "The original five-part working paper — consciousness grows in the control gap."),
        ("🧪 Experiment design & protocol", "experiment-design.html",
         "Part IV made concrete: hypotheses, sweeps, disconfirmation conditions, and the CLI mapping."),
        ("💭 Thought experiment: latent space", "thought-experiment-latent-space.html",
         "Stabilization timescales and what the latent codes encode — basis for the latent-space tests."),
    ]
    fig = ('<div class="figure"><img src="../assets/brain-network.svg" alt="Brain network diagram" '
           'style="max-width:520px;background:#fff;border-radius:8px;padding:12px">'
          '<figcaption>Brain network structure — the neuron-clumped brains that emerge on top of the particle body.</figcaption></div>')
    dl = ('<h2>Download sources</h2><p class="sub">Raw markdown, as authored:</p>'
          + "".join(f'<a class="card" href="../src/{n}"><div class="t">{n}</div><div class="d">download .md</div></a>'
                    for n in ["somatic-coupling-final-v2.md", "somatic-coupling-final.md", "somatic-coupling.md",
                              "PROMPT-polished-paper.md", "thought-experiment-stabilization-latent-space.md"]))
    body = (f'<h1>Theory</h1>'
            f'<p class="sub">The intellectual core behind every experiment in this repo. The short version: a system that models itself as a persistent embodied entity generates <b>stronger, more flexible, more persistent drives</b> than one with equivalent feedback loops but no self-model — because drives are evolutionary solutions to the <b>physical control gap</b> between what a system intends and what its body can actually do. The experiments here test exactly that: does disrupting the brain\'s recurrent self-model reduce drive persistence and novelty, without eliminating basic homeostasis?</p>'
            + fig
            + '<div class="cards">' + "".join(f'<a class="card" href="{u}"><div class="t">{t}</div><div class="d">{d}</div></a>' for t, u, d in cards) + '</div>'
            + dl
            + "<p style='margin-top:26px'><a href='../index.html'>← Home</a> · <a href='../analysis/2026-12-01-report.html'>📊 Dec 1 results report →</a></p>")
    (DOCS / "theory" / "index.html").write_text(page("Theory", "../", body))

# ---------------------------------------------------------------- galleries (adapt existing HTML)

def adapt_gallery(src_html: Path, dest: Path, title_note: str):
    h = src_html.read_text()
    # image paths: <task>/screenshots/frame_X.png  -> ../assets/screenshots/<task>/frame_X.png
    n_before = len(re.findall(r"[A-Za-z0-9_]+/screenshots/frame_\d+\.png", h))
    h = re.sub(r"([\"'])((?:[A-Za-z0-9_]+(?:_[A-Za-z0-9]+)*)/screenshots/frame_\d+\.png)([\"'])",
               lambda m: f"{m.group(1)}../assets/screenshots/{m.group(2).split('/')[0]}/{m.group(2).split('/')[-1]}{m.group(3)}", h)
    # cross links
    h = h.replace("./REPORT_2026-12-01.md", "../analysis/2026-12-01-report.html")
    h = h.replace("'REPORT_2026-12-01.md'", "'../analysis/2026-12-01-report.html'")
    h = h.replace("./screenshots_highlights.html", "highlights.html")
    h = h.replace("./SCREENSHOTS.md", "all-tasks.html")
    h = h.replace("./screenshots.html", "index.html")
    # inject site nav after the header's sub div (first <div class=\"sub\">...<br> pattern is messy; add before </header>) 
    n_after = len(re.findall(r"assets/screenshots/[A-Za-z0-9_]+/frame_\d+\.png", h))
    assert n_before == n_after, f"gallery path rewrite incomplete: {n_before} -> {n_after}"
    extra = ('<div style="margin-top:10px;font-size:13px">'
             '<a href="../index.html">🏠 Home</a> · <a href="../analysis/2026-12-01-report.html">📊 Dec 1 report</a> · '
             '<a href="../analysis/index.html">📈 Analysis timeline</a> · <a href="all-tasks.html">All task pages</a> · '
             '<a href="../data/index.html">🗂️ Data & metrics</a></div>')
    h = h.replace("</header>", extra + "</header>", 1)
    dest.write_text(h)

# ---------------------------------------------------------------- per-task screenshot pages

def load_metric_rows(task: str):
    p = DOCS / "data/metrics" / f"{task}.csv"
    if not p.exists(): return {}
    rows = {}
    with open(p) as f:
        r = csv.DictReader(f)
        for row in r:
            try: rows[int(row["frame"])] = row
            except (ValueError, KeyError): pass
    return rows

def metrics_at(rows: dict, frame: int):
    if not rows: return None
    if frame in rows: return rows[frame]
    best = min(rows.keys(), key=lambda k: abs(k - frame))
    return rows[best] if abs(best - frame) <= 25 else None

def build_task_page(task: str, desc: str, frames: list):
    rows = load_metric_rows(task)
    cfg = {}
    cp = DOCS / "data/tasks" / task / "config.json"
    if cp.exists():
        try: cfg = json.loads(cp.read_text())
        except Exception: pass
    chips = []
    for k in ["force_factor", "matter_rule_scale", "urge_force", "brain_gain", "electric_enabled"]:
        if k in cfg:
            v = cfg[k]
            if isinstance(v, float) and v == int(v) and k != "force_factor": v = int(v)
            chips.append(f'<span><b>{k}</b> {v}</span>')
    imgs = []
    for fr in frames:
        m = metrics_at(rows, fr)
        if m:
            kv = (f"<span><b>N</b> {fmt(m['N'])}</span><span><b>G</b> {fmt(m['G'])}</span>"
                  f"<span><b>P</b> {fmt(m['P'])}</span><span><b>speed</b> {fmt(m['speed'],1)}</span>")
        else:
            kv = "<span style='color:var(--mut)'>metrics not salvaged for this frame</span>"
        imgs.append(f"""
<div class="frame-card"><img zoom src="../assets/screenshots/{task}/frame_{fr:06d}.png" alt="{task} frame {fr}">
<div class="frame-meta">frame <b>{fr:,}</b><div class="kv" style="margin-top:6px">{kv}</div></div></div>""")
    data_links = []
    for f, label in [("metrics.csv", "metrics CSV"), ("metrics.npz", "metrics npz"), ("telemetry.csv", "telemetry")]:
        if (DOCS / "data/metrics" / f"{task}.csv").exists() and f == "metrics.csv":
            data_links.append(f'<a href="../data/metrics/{task}.csv">{label} ↓</a>')
        elif (DOCS / "data/tasks" / task / f).exists():
            data_links.append(f'<a href="../data/tasks/{task}/{f}">{label} ↓</a>')
    if (DOCS / "data/tasks" / task / "config.json").exists():
        data_links.append(f'<a href="../data/tasks/{task}/config.json">config.json ↓</a>')
    if (DOCS / "data/tasks" / task / "manifest.json").exists():
        data_links.append(f'<a href="../data/tasks/{task}/manifest.json">manifest.json ↓</a>')
    body = f"""
<div class="crumb"><a href="index.html">Screenshot gallery</a> / <a href="all-tasks.html">All tasks</a> / {esc(task)}</div>
<h1><span class="badge fam">{esc(family_of(task))}</span> {esc(task)} <span style="color:var(--mut);font-weight:400;font-size:16px">(seed {esc(seed_of(task))})</span></h1>
<p class="sub">{esc(desc)}</p>
<div class="kv">{ ''.join(chips) if chips else '' }</div>
<div style="margin:8px 0 4px;font-size:13.5px">{' · '.join(data_links) if data_links else '<span style=\"color:var(--mut)\">no compact record salvaged yet</span>'}</div>
<div class="grid-imgs">{''.join(imgs)}</div>
<p><a href="index.html">← full interactive gallery</a> · <a href="highlights.html">curated highlights</a> · <a href="../analysis/2026-12-01-report.html">results report</a></p>
"""
    (DOCS / "screenshots" / f"{task}.html").write_text(page(task, "../", body))

# ---------------------------------------------------------------- index pages

def task_dirs():
    return sorted(d.name for d in RESULTS.iterdir() if d.is_dir() and not d.name.startswith("metrics") and (d/"config.json").exists())

def build_all_tasks():
    tasks = task_dirs()
    groups = {}
    for t in tasks:
        fam = family_of(t)
        groups.setdefault(fam, []).append(t)
    fam_order = [f for f in FAMILY_DESC if f in groups]
    rest = [f for f in groups if f not in fam_order]
    cards = []
    for fam in fam_order + sorted(rest):
        d = FAMILY_DESC.get(fam, "")
        links = "".join(
            f'<li><a href="{t}.html">{t}</a> <span style="color:var(--mut)">· seed {seed_of(t)}</span></li>' for t in groups[fam])
        cards.append(f"<h3>{esc(fam)} <span class='badge fam'>{len(groups[fam])} runs</span><div class='sub' style='margin-bottom:8px'>{esc(d)}</div><ul style='columns:2;font-size:13.5px;line-height:1.9;margin:6px 0'>{links}</ul>")
    body = ("<h1>All experiment tasks</h1>"
            "<p class='sub'>One page per task: key-frame screenshots with per-frame metrics (N novelty, G gap, P homeostasis, speed) and links to the compact data records. "
            "The <a href='index.html'>interactive gallery</a> shows everything in one filterable grid; <a href='highlights.html'>highlights</a> curates the most informative frames.</p>"
            + "".join(cards))
    (DOCS / "screenshots" / "all-tasks.html").write_text(page("All tasks", "../", body))

# Each entry: (file, title, verdict, what_shows, how_to_read, key_numbers[list of (label,value)])
# verdict is 'pass' | 'fail' | 'null' | None
PLOTS = [
    ("analysis_overview.png", "Key results at a glance (Nov 28 composite)", None,
     "Six panels in one figure, one per headline result from the first powered dataset: the E4 disruption dose-response, the E1 authority grid as a heatmap, the H2 N–G anti-correlation scatter, base-run N(t) by seed, the L4/E3 force-factor activation curve, and the D2 intact-vs-disrupted speed trajectories.",
     "Treat this as the index card for the whole project. Each panel is a mini-plot of one hypothesis; read them together to see which effects are clean (E4, force-factor) and which are flat (the authority grid shows no trend).",
     [("panels", "6 headline results")]),

    ("h1_authority_sweep.png", "H1 — does more brain authority give a “sweet spot”?", "fail",
     "Two panels of the same 7×3 sweep over <code>urge_force</code> (rows) and <code>brain_gain</code> (columns). Left: a heatmap of the mean steady-state novelty N in each cell (averaged across the 5 seeds), with the value and sample count shown. Right: every one of the 104 runs plotted as its own point, colored by seed — there are <b>no lines</b>, because each point is a separate independent run, not a time series.",
     "The theory (H1) predicted an inverted-U: novelty should peak at some intermediate authority and fall off either side. Neither panel shows that. The heatmap has no dark “sweet spot” cell — values stay in a narrow band (about 1.04–1.36) with no rise-then-fall across either axis, and the right panel just shows each seed’s points clustering tightly within their own cell, flat from left to right and bottom to top. A quadratic fit over all points gives R²=0.003. The system sits in a <b>saturated regime</b>: the physics dominates, so authority in this range does not modulate behavior.",
     [("cell mean N", "1.04–1.36 (flat)"), ("quadratic R²", "0.003"), ("interior peak", "none over 104 points")]),

    ("h2_triangle.png", "H2 — the trade-off triangle (and why it’s inverted)", "fail",
     "A 3-D scatter of every run, with <b>G</b> (intention–execution gap) on one axis, <b>P</b> (homeostasis) on another, and <b>N</b> (novelty) on the third. The predicted “triangle” would show the three quantities rising together in a stable corner.",
     "Instead the cloud is dominated by a single strong relationship: as G gets larger, N tends to get <i>smaller</i>. The multi-seed correlation is corr(N,G)=−0.719 — novelty tracks <b>success</b>, not error. That inverts the predicted triangle and is the dataset’s most reproducible structural fact.",
     [("corr(N,G)", "−0.719"), ("corr(P,G)", "+0.628"), ("partial corr(N,P|G)", "−0.384")]),

    ("h3_autonomy.png", "H3 — is the body’s independence what creates the gap?", "pass",
     "Steady-state N against <code>force_factor</code> (0 → 1). force_factor scales the body’s own autonomous matter dynamics, so this directly tests whether the body — not the controller — is the source of novelty.",
     "The result is a clean near-linear ramp: zeroing the interaction matrix collapses N to exactly 0, and restoring it brings N back up to ~0.96. The gap is created by the <b>body’s</b> independence, not by the controller being weak — the structural core holds on its cleanest test.",
     [("N at ff=1.0", "0.96"), ("N at ff=0.2", "0.21"), ("collapse ratio", "0")]),

    ("h4_drift.png", "H4 — does a drifting world sustain novelty?", "fail",
     "Steady-state N against <code>drift_strength</code> (how fast the environment changes, 0 → 0.1). The hypothesis (H4) was that environmental complexity is needed to keep generating new behavior.",
     "The line goes monotonically <b>down</b> as drift increases — a drifting world actually <i>reduces</i> novelty rather than sustaining it. As specified H4 fails, but the honest null says something stronger: intrinsic dynamics already sustain novelty, so growth does not need a drifting world.",
     [("static late-N", "1.13 (no decay)")]),

    ("h4_drift_late.png", "H4 — drift, measured in the steady-state window", "fail",
     "The same drift family as the previous plot, but read out only in the <b>late window</b> (after transients have settled) so short-lived effects can’t be mistaken for sustained behavior.",
     "It confirms the monotone decline: even when you wait for the run to settle, more drift means less steady-state novelty. This is what makes H4 a robust null rather than a transient artifact.",
     [("trend", "monotone down with σ")]),

    ("h4_drift_trajectories.png", "H4 — N(t) over time under each drift level", None,
     "Novelty N on the y-axis against sampled frame, with one line per drift strength: 0.0 (blue), 0.02 (orange), 0.05 (green), 0.1 (red). You can watch each run evolve rather than just its final value.",
     "All four lines rise through an early transient and then stay noisy around N≈1 for the rest of the run — novelty does <b>not</b> decay to a fixed repertoire even over thousands of frames. The differences between drift levels are modest in the time series, which is why the steady-state readout (previous two plots) is the sharper test.",
     [("behavior", "no decay to a fixed repertoire")]),

    ("h6_learning_trajectories.png", "H6 — does learning keep novelty growing?", "fail",
     "Novelty N over time for three learning rates: <code>lr=0.0</code> (frozen brain, blue), <code>lr=0.001</code> (orange), and <code>lr=0.01</code> (green). The question is whether a learning brain sustains more novelty than one that never updates.",
     "All three stay noisy and comparable; the frozen brain actually ties or slightly beats the learned ones on late-run N (1.22 vs 1.15 at lr=0.01). Learning does <b>not</b> sustain growth here — if anything it makes the policy a little more conservative.",
     [("late-N lr=0", "1.22"), ("late-N lr=0.01", "1.15")]),

    ("l4_ood.png", "L4 — did it learn the law, or just memorize?", "pass",
     "Steady-state N against a <code>physics perturbation delta</code> (how much the underlying physics is changed, 0 → ~0.75). This is an out-of-distribution test: if the brain only memorized trajectories, perturbing the physics should break it abruptly.",
     "N degrades <b>smoothly and monotonically</b> as the perturbation grows (roughly linear, R²=0.97), rather than collapsing at a threshold. That smooth degradation is the signature of having learned the governing law instead of memorizing specific trajectories.",
     [("linear fit R²", "0.97")]),

    ("methodology_diagnostics.png", "Methodology diagnostics — convergence & seed stability", None,
     "Diagnostics that don’t test a hypothesis but check whether the measurements are trustworthy: do runs converge, and is the result stable across seeds? Convergence and per-seed variance determine how much statistical power each test has.",
     "This is where you see why some tests are “under-powered”: roughly 40% of seeds (e.g. base_s8) show high variance / no convergence within the run length, while the others settle to CV&lt;0.05. Where a seed is unstable, treat that test’s numbers as directional rather than definitive — which is exactly why the Dec 1 pass re-ran everything with 5 seeds and longer runs.",
     [("unstable seeds", "~40% (e.g. base_s8 CV≈0.44)")]),
]

def build_data_index():
    tasks = task_dirs()
    rows = []
    for t in tasks:
        fam = family_of(t)
        has_csv = (DOCS / "data/metrics" / f"{t}.csv").exists()
        has_npz = (DOCS / "data/tasks" / t / "metrics.npz").exists()
        has_tel = (DOCS / "data/tasks" / t / "telemetry.csv").exists()
        has_cfg = (DOCS / "data/tasks" / t / "config.json").exists()
        has_man = (DOCS / "data/tasks" / t / "manifest.json").exists()
        has_ss = (DOCS / "assets/screenshots" / t).exists()
        links = []
        if has_csv: links.append(f'<a href="metrics/{t}.csv">csv</a>')
        if has_npz: links.append(f'<a href="tasks/{t}/metrics.npz">npz</a>')
        if has_tel: links.append(f'<a href="tasks/{t}/telemetry.csv">telemetry</a>')
        if has_cfg: links.append(f'<a href="tasks/{t}/config.json">config</a>')
        if has_man: links.append(f'<a href="tasks/{t}/manifest.json">manifest</a>')
        ss_link = f"<a href='../screenshots/{t}.html'>📷</a>" if has_ss else ""
        rows.append((fam, t, seed_of(t), ss_link, " · ".join(links) or "—"))
    # group by family
    groups = {}
    for r in rows: groups.setdefault(r[0], []).append(r)
    fam_order = [f for f in FAMILY_DESC if f in groups]
    rest = sorted(f for f in groups if f not in fam_order)
    html_rows = []
    for fam in fam_order + rest:
        d = FAMILY_DESC.get(fam, "")
        html_rows.append(f'<tr><th rowspan="{len(groups[fam])}" style="vertical-align:top"><a href="../screenshots/all-tasks.html">{esc(fam)}</a><div class="sub" style="font-weight:400;font-size:12px">{esc(d)}</div></th>'
                         + "".join(f'<tr><td><a href="../screenshots/{t}.html">{t}</a></td><td>{s}</td><td>{ss}</td><td style="font-size:12px">{lk}</td></tr>' for (_, t, s, ss, lk) in groups[fam]))
    def verdict_badge(v):
        if v == "pass": return '<span class="badge pass">PASS</span>'
        if v == "fail": return '<span class="badge fail">FAIL as specified</span>'
        return ''

    plot_rows = []
    for p, title, verdict, what_shows, how_to_read, nums in PLOTS:
        if not (DOCS / "data/plots" / p).exists():
            continue
        kv = ''.join(f'<span><b>{esc(l)}</b> {esc(vv)}</span>' for l, vv in nums)
        plot_rows.append(
            f'<div class="plot-row">'
            f'<figure class="plot-fig"><img src="plots/{p}" alt="{esc(title)}" loading="lazy"></figure>'
            f'<div class="plot-txt">'
            f'<h3>{esc(title)} {verdict_badge(verdict)}</h3>'
            f'<p><b>What it shows.</b> {what_shows}</p>'
            f'<p><b>How to read it.</b> {how_to_read}</p>'
            f'<div class="kv">{kv}</div>'
            f'</div></div>')
    plots = "".join(plot_rows)

    n_csv = len(list((DOCS / "data/metrics").glob("*.csv")))
    n_npz = len(list((DOCS / "data/tasks").glob("*/metrics.npz")))

    file_cards = [
        ("metrics.csv", "The compact metric series: N, G, P, F, speed, momentum sampled every 5 frames. This is what the analysis actually reads — a few MB per task."),
        ("metrics.npz", "The same series in NumPy form plus metadata (frame counts, sampling interval, run config). Used when you want to load arrays directly rather than parse CSV."),
        ("telemetry.csv", "Raw per-frame channel values before the compact metrics are computed — useful for debugging a metric or checking a single frame by hand."),
        ("config.json", "The full run parameters: seed, particle count, brain sizes, force/authority settings, and every physics knob. Two runs with different configs are directly comparable."),
        ("manifest.json", "Provenance record: the exact config + seed + git hash + version that produced the run, so any result can be reproduced bit-for-bit."),
    ]
    file_cards_html = ''.join(
        f'<div class="card"><div class="t">{esc(n)}</div><div class="d">{esc(d)}</div></div>' for n, d in file_cards)

    body = f"""
<h1>Data & metrics</h1>
<p class="sub">Every task keeps a small set of compact records plus key-frame screenshots. This page explains what each record is, shows the analysis plots (one per hypothesis, with an explainer), and lists every task with links to its files.</p>

<h2>What each file is</h2>
<div class="cards">{file_cards_html}</div>
<p class="sub" style="margin-top:14px">There are <b>{n_csv} metrics CSVs</b> and <b>{n_npz} npz records</b> in this archive. <a href="summary.json">summary.json ↓</a> holds the per-test verdicts for the full dataset.</p>

<div class="note"><b>Reading the metrics:</b> <b>N</b> = novelty (spatial entropy change of the matter field — how much new structure is forming) · <b>G</b> = intention–execution gap (aggregate drive error between what the brain commands and what the body actually does) · <b>P</b> = homeostatic efficiency (how well needs are met) · <b>F</b> = free-energy-like aggregate drive error · <b>speed</b> = mean particle speed. The single most important structural fact is the <b>N–G anti-correlation</b>: novelty tracks <i>success</i>, not error.<br><span style="color:var(--hi)"><b>Caveat:</b></span> all runs are one computation — positive results are necessary evidence for the structural dynamics; nothing here establishes consciousness (theory §17).</div>

<h2>Analysis plots</h2>
<p class="sub">One figure per hypothesis. Each plot stands on its own line with a short explainer: what it shows, how to read it, and the key number that drives the verdict.</p>
{plots}

<h2>All tasks</h2>
<p class="sub">Every task in the dataset, grouped by experiment family. “Shots” links to the per-task screenshot page; the file links download each compact record for that run.</p>
<table><tr><th style="width:200px">Task</th><th style="width:60px">Seed</th><th style="width:50px">Shots</th><th>Files</th></tr>{''.join(html_rows)}</table>
"""
    (DOCS / "data" / "index.html").write_text(page("Data & metrics", "../", body, extra_head=PLOT_CSS))

VERDICTS = [
    ("H3_body_autonomy", True, "Novelty collapses to 0 when the interaction matrix is zeroed — the gap is created by the body's independence."),
    ("J2_reflexivity_floor", True, "The gap plateaus at ≈0.32–0.35 as brain gain grows 3→10: it does not close."),
    ("A1_report_not_dynamics", True, "Self-model disruption degrades report–dynamics coupling ~21% while behavior degrades ~17% — the internal state is more robust than the body."),
    ("L0_linear_probe", True, "h(t) linearly reads out speed (R²=0.989), momentum (R²=0.990), entropy (R²=0.930)."),
    ("L2_latent_dynamics", True, "spectral_corr = 0.799 — the brain's internal model runs at the body's timescale."),
    ("L4_ood_generalization", True, "Behavior degrades smoothly with physics perturbation (R²=0.97): learned the law, not the trajectory."),
    ("H1_inverted_u_authority", False, "Authority sweep is flat (R²=0.003) — saturated regime; the inverted-U is unreachable in this parameter range."),
    ("H2_tradeoff_triangle", False, "corr(N,G) = −0.719: novelty tracks *success*, not error — the predicted triangle is inverted."),
    ("H4_environmental_generativity", False, "Static late-N = 1.13 (no decay); drift *reduces* N — intrinsic dynamics already sustain novelty."),
    ("H5_coupling_plasticity", False, "Graceful: P recovers to ≥90% baseline. Creative: post-damage N is *below* baseline."),
    ("H6_learning_sustains", False, "Frozen brain (lr=0) ties or beats learned brains on late-run N."),
    ("J1_free_energy_inverted_u", False, "F barely varies (~74–75); no interior peak — still incomplete (j1 family running)."),
    ("A2_report_correlates", False, "report–gap correlation ≈ 0 (mean r = −0.034): the report is not a self-model of intention."),
    ("A3_overreport_quiet", False, "Disruption inflates the report in quiet *and* active domains — no quiet-specific over-reporting."),
    ("D1_drive_persistence", False, "T_reengage ≈ 14 across ctrl/brief/persist — no monotone rise."),
    ("D2_flexibility_blockage", False, "R_intact = 0.857 vs R_disrupted = 0.784 — below the 1.1× pass bar."),
    ("L1_causal_intervention", False, "Kick effect *grows* (decay frac −3.52), not self-corrected."),
]

def build_analysis_index():
    cards = [
        ("📊 Latest results report — 2026-12-01", "2026-12-01-report.html",
         "Protocol v2, seeds 7–11, 20k/50k-frame runs, 159 ok tasks. Verdicts for all 17 tests + reading of each main result.", "primary"),
        ("📈 Full data analysis — 2026-11-28", "2026-11-28-full-analysis.html",
         "74 multi-seed tasks + 27 exploratory runs. The good news, the bad news, and the surprising N–G anti-correlation.", ""),
        ("🧭 First full run — interpretation & fixes, 2026-11-27", "2026-11-27-first-run.html",
         "Why most of the first run's FAILs were measurement/timescale issues; the H3 bug fix; the self-modeling tests un-gated.", ""),
    ]
    body = ("<h1>Analysis</h1><p class='sub'>The dated analysis trail for this dataset. The <b>Dec 1 report</b> is the current source of truth; earlier documents record how the readings evolved.</p>"
            + "".join(f'<a class="card" href="{u}"><div class="t">{t}</div><div class="d">{d}</div></a>' for t, u, d, _ in cards))
    verdict_rows = "".join(
        f'<tr><td>{esc(name)}</td><td><span class="badge {"pass" if ok else "fail"}">{"PASS" if ok else "FAIL"}</span></td><td style="font-size:13px">{esc(txt)}</td></tr>'
        for name, ok, txt in VERDICTS)
    body += ("<h2>Verdicts — 6 PASS / 11 FAIL (Dec 1 summary)</h2>"
             "<table><tr><th style='width:240px'>Test</th><th style='width:80px'>Result</th><td></th></tr>" + verdict_rows + "</table>"
             "<p class='sub'><a href='../data/index.html'>🗂️ Data & metrics index</a> · <a href='../screenshots/highlights.html'>✨ Screenshot highlights</a></p>")
    (DOCS / "analysis" / "index.html").write_text(page("Analysis", "../", body))

def build_design_index():
    cards = [
        ("🧠 Brain anatomy — how it works + worked weights", "brain-anatomy.html",
         "The map: sense → hidden₁ → hidden₂ → motor, what each layer does each frame, and one real number walked through every weight."),
        ("🧪 M-family: metabolic complexity × constraint", "metabolic-complexity.html",
         "Does morphological constraint select for neural complexity? 'More neurons ≠ bigger brain' under the fixed weight budget."),
        ("🎭 The 'perfect puppet' body — redesigned experiment", "puppet-experiment.html",
         "Why force_factor=0 never produced a puppet; zero only the autonomous matter rules, keep the strings, crank authority."),
        ("🍽️ Stomachs & plants — design spec", "stomachs-and-plants.html",
         "Forces, ranges, state coding, and brain-mechanics changes for the metabolic cycle that powers M-family."),
        ("🧪 Somatic-coupling experiment protocol", "../theory/experiment-design.html",
         "The master protocol: what to measure, what to sweep, disconfirmation conditions (Part IV of the theory)."),
        ("📝 Agent prompt: stomachs & plants", "../notes/agent-prompt-stomachs-plants.html",
         "Working agent prompt for the extension experiments."),
    ]
    body = ("<h1>Experiment design</h1><p class='sub'>The design documents behind the dataset — hypotheses, factorial structure, and the exact code-level mechanism each test isolates.</p>"
            + "".join(f'<a class="card" href="{u}"><div class="t">{t}</div><div class="d">{d}</div></a>' for t, u, d in cards)
            + "<h2>Smoke tests (puppet experiment)</h2>"
              "<p class='sub'>Short 2500-frame validation runs comparing the three body regimes side by side (frame 0 vs frame 2499):</p>" + ""
            + "".join(
                f'<div class="card"><div class="t">{esc(name)}</div><div style="display:flex;gap:8px;margin:8px 0">'
                f'<img src="../assets/screenshots/puppet_smoke_{name}/frame_000000.png" alt="start" style="width:120px;border-radius:6px">'
                f'<img src="../assets/screenshots/puppet_smoke_{name}/frame_002499.png" alt="end" style="width:120px;border-radius:6px"></div>'
                f'<div class="d">{esc(desc)}</div></div>' for name, desc in PUPPET_SMOKE_DESC.items())
            + "<p><a href='../index.html'>← Home</a> · <a href='../analysis/index.html'>Analysis →</a></p>")
    (DOCS / "design" / "index.html").write_text(page("Experiment design", "../", body))

SMOKE_LINKS = {name: f'../assets/screenshots/puppet_smoke_{name}/frame_002499.png' for name in PUPPET_SMOKE_DESC}

def build_landing():
    tasks = task_dirs()
    fams = {}
    for t in tasks:
        fams[family_of(t)] = fams.get(family_of(t), 0) + 1
    fam_rows = "".join(
        f'<tr><td><a href="screenshots/all-tasks.html">{esc(f)}</a></td><td>{n}</td><td style="font-size:12.5px">{esc(d)}</td></tr>'
        for f, n in sorted(fams.items(), key=lambda kv: -kv[1]) if (d := FAMILY_DESC.get(f, "")))
    body = f"""
<h1>particle-brain — Somatic Coupling Experiments</h1>
<p class="sub">A particle-life world with <b>12 emergent brains</b>: free-drifting neurons clump into ring-shaped brains over ~2,000 frames and ride on top of a 20,000-particle body. The experiment set tests the <b>somatic-coupling theory</b> — does the brain's internal state *track* its body, what is that tracking made of, and what happens when you damage it? Every run renders key-frame screenshots; every task keeps a compact metric record (N, G, P, F, speed).</p>

<div class="note"><b>Single-substrate caveat</b> (theory §13/§17): all runs are one computation. Positive results are *necessary* evidence for the structural dynamics — <b>no result here establishes consciousness.</b></div>

<h2 id="plain-english">The experiment in plain English</h2>
<div class="prose">
<p><b>What it is.</b> Imagine a little world filled with about 20,000 tiny colored particles that bounce around and stick together according to simple rules — picture a swarm of glowing plankton. Floating among them are some special “neuron” particles that drift freely. Over the first couple of thousand frames those neurons clump into rings: what looks like small <b>brains riding on top of a particle body</b>. We then let the whole thing run for tens of thousands of frames and watch what happens. The basic question is whether those brains are genuinely doing something — sensing their surroundings and pushing the body around — or whether they’re just decoration that looks clever.</p>
<p><b>The theory we’re testing.</b> The idea has a name: <i>somatic coupling</i>. “Somatic” means “of the body,” and the claim is that a brain’s inner state should stay tightly linked to its body, because anything that acts on purpose needs to keep track of itself. The theory goes one step further and says this tracking isn’t just passive bookkeeping — it helps generate <b>drives</b>, the urges and motivations that make a system persist at something instead of only reacting to what touches it. So we turned the big ideas into specific, checkable predictions: for example, if you damage the brain’s internal wiring, its “report” of what it’s doing should get worse faster than its actual behavior does; or if you remove the body’s own independence, the system should lose its novelty. Each prediction is a test that can clearly <b>pass or fail</b>, which is what makes this an experiment instead of just a story.</p>
<p><b>The data we collected.</b> To check those predictions we ran the world many times — different random starting points (called “seeds”), some short runs and some very long ones — for about <b>160 completed experiments</b>. Every run saves a compact record of a few numbers per frame, called <b>metrics</b>. The most important are <b>N</b> (novelty — how much new structure the particles are forming), <b>G</b> (the gap between what the brain tells the body to do and what the body actually does), <b>P</b> (how well the system’s needs are being met), and <b>speed</b>. We also saved screenshots at key moments, so you can literally watch the brains form and the body move. All of it — the numbers, the images, and the exact settings for every run — is on the <a href="data/index.html">Data page</a>, so anyone can download it and check our work.</p>
<p><b>What we found.</b> The results are mixed in a useful way. Some tests passed: we could read the body’s state almost perfectly straight out of the brain’s activity, and removing the body’s independence cleanly switched novelty <i>off</i>, which supports the core idea that the gap comes from the body rather than from a weak controller. But several other predictions failed — including the most interesting one. We expected the system to explore more when it was struggling (a big gap). Instead, it explored more when it was doing <b>well</b> (a small gap). That’s backwards from what we predicted, and it’s the clearest, most repeatable thing in the whole dataset — you can see it on the <a href="data/index.html">Data page</a> plots and read about it in the <a href="analysis/2026-12-01-report.html">Dec 1 report</a>.</p>
<p><b>Next steps.</b> Because of that surprise, the plan is to chase it rather than move on. We’re re-running a family of free-energy experiments (which was still finishing when this report was written) with more seeds and longer runs, and testing whether the “explore-when-succeeding” pattern holds even harder. We’re also building a new <b>metabolic</b> experiment where the body has to eat — stomachs that consume food and plants that regrow it — to see whether having real needs changes how the brain behaves. And we want to turn the brain’s control signals up much higher, because right now they’re too weak to change behavior at all; only then can we finally test whether there’s a “sweet spot” of control.</p>
<p><b>Why it matters.</b> None of this claims the particle brains are conscious or alive the way you or I are — it’s one simulation, run many times. But it gives us a place where we can actually <i>measure</i> ideas about minds and bodies that are usually too fuzzy to test, by turning them into pass-or-fail experiments on a system small enough to watch in full. If the surprising results hold up, they’d change how we think about why a mind explores at all.</p>
</div>

<h2>Start here</h2>
<div class="cards">
<a class="card" href="design/brain-anatomy.html"><div class="t">🧠 How a brain works</div><div class="d">A diagram of the layers (sense → hidden → motor) plus a worked example showing real weights flowing through. The clearest way to understand the system.</div></a>
<a class="card" href="theory/index.html"><div class="t">📚 Theory</div><div class="d">The intellectual core: drives as solutions to the control gap, the self-model claim, and the experimental design. Full papers + protocol.</div></a>
<a class="card" href="analysis/2026-12-01-report.html"><div class="t">📊 Latest results report (Dec 1)</div><div class="d">159 ok tasks, seeds 7–11. Verdicts for all 17 tests and the reading of each main result.</div></a>
<a class="card" href="screenshots/index.html"><div class="t">🔦 Screenshot gallery</div><div class="d">All key-frame renders in one filterable grid, each with its per-frame metrics. Click to zoom.</div></a>
<a class="card" href="screenshots/highlights.html"><div class="t">✨ Highlights</div><div class="d">The frames that best make the results visible — brain emergence, controller removed, disruption comparisons.</div></a>
<a class="card" href="design/index.html"><div class="t">🧪 Design documents</div><div class="d">M-family metabolic complexity and the 'perfect puppet' redesign — hypotheses and mechanisms.</div></a>
<a class="card" href="analysis/index.html"><div class="t">📈 Analysis timeline</div><div class="d">Nov 27 → Nov 28 → Dec 1: how the readings evolved, with the current verdict table.</div></a>
<a class="card" href="data/index.html"><div class="t">🗂️ Data & metrics</div><div class="d">Per-task CSV/npz/telemetry/config downloads, analysis plots, and summary.json.</div></a>
</div>

<h2>Headline results (Dec 1)</h2>
<div class="cards">
<div class="card"><div class="t"><span class="badge pass">PASS ×6</span> structural & diagnostic tests</div><div class="d">H3 body autonomy · J2 reflexivity floor · A1 report/dynamics dissociation · L0 linear probe (speed R²=0.989) · L2 latent dynamics (spectral corr 0.799) · L4 OOD generalization.</div></div>
<div class="card"><div class="t"><span class="badge fail">FAIL ×11</span> generative & self-model tests</div><div class="d">No authority inverted-U (H1), no trade-off triangle (H2), no learning-sustains growth (H6), no free-energy minimum (J1), and all five self-model-amplification tests (D1, D2, A2, A3, L1).</div></div>
<div class="card"><div class="t">🔁 The N–G anti-correlation</div><div class="d">corr(N, G) = <b>−0.719</b> multi-seed: novelty tracks <i>success</i>, not error. The system explores when it's doing well — the dataset's most reproducible structural fact and the strongest candidate for revising the theory.</div></div>
</div>

<h2>The dataset</h2>
<p class="sub">Protocol v2: seeds <b>7–11</b>; standard runs 20,000 frames; long runs 50,000 frames (a1/d1/d2); sampling interval 5. {len(tasks)} tasks with configs in this archive.</p>
<table><tr><th style="width:180px">Family</th><th style="width:70px">Runs</th><td>What it tests</td></tr>{fam_rows}</table>

<h2>How to read the images</h2>
<p class="sub">Each screenshot is a 900 px render of the full 1000×1000 world at one frame. <b>Matter particles</b> (~20k, 7 colors) make up the body; over time they organize into dense halos and filaments around the brains — that organization is what novelty N measures. <b>Brains</b> are the ring-shaped objects: pink/red urge core, orange motor-neuron ring, purple/green sense halos. Frame-0 images show diffuse matter; later frames show distinct brain objects. Metrics per frame: <b>N</b> novelty · <b>G</b> intention–execution gap · <b>P</b> homeostasis · <b>speed</b>.</p>
<p><a href="screenshots/index.html">→ open the gallery</a> · <a href="data/index.html">→ all the data</a> · <a href="https://github.com/GentianLine/particle-brain-experiments" target="_blank">→ source repo</a></p>
"""
    (DOCS / "index.html").write_text(page("Somatic Coupling Experiments", "", body))

# ---------------------------------------------------------------- workflow + readme

WORKFLOW = """# Deploys the static site in ./docs/ to GitHub Pages (no build step).
name: Deploy static content to Pages

on:
  push:
    branches: ["main"]
    paths-ignore: ['**', '!docs/**']   # redeploy only when the site itself changes
  workflow_dispatch:

permissions:
  contents: read
  pages: write
  id-token: write

concurrency:
  group: "pages-deploy"
  cancel-in-progress: false

jobs:
  deploy:
    environment:
      name: github-pages
      url: ${{ steps.deployment.outputs.page_url }}
    runs-on: ubuntu-latest
    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Setup Pages
        uses: actions/configure-pages@v5

      - name: Upload artifact
        uses: actions/upload-pages-artifact@v3
        with:
          path: "docs"

      - name: Deploy to GitHub Pages
        id: deployment
        uses: actions/deploy-pages@v4
"""

def build_workflow():
    # Shared stylesheet for the generated pages.
    (DOCS / "style.css").write_text(CSS)
    # GitHub Actions workflow lives at the REPO ROOT (not inside docs/).
    wf_dir = ROOT / ".github" / "workflows"
    wf_dir.mkdir(parents=True, exist_ok=True)
    (wf_dir / "pages-build-deployment.yml").write_text(WORKFLOW)

# ---------------------------------------------------------------- main

def main():
    wipe()
    n_png = copy_assets()
    print(f"assets copied: {n_png} screenshots")
    build_doc_pages()
    build_brain_anatomy()
    build_theory_pages()
    print("markdown + theory pages rendered")
    adapt_gallery(RESULTS / "screenshots.html", DOCS / "screenshots/index.html", "gallery")
    adapt_gallery(RESULTS / "screenshots_highlights.html", DOCS / "screenshots/highlights.html", "highlights")
    print("galleries adapted")
    # per-task pages (tasks that have screenshots on disk)
    for taskdir in sorted((DOCS / "assets/screenshots").iterdir()):
        if taskdir.name.startswith("puppet_smoke_"): continue
        frames = sorted(int(p.stem.split("_")[1]) for p in taskdir.glob("frame_*.png"))
        desc = FAMILY_DESC.get(family_of(taskdir.name), "")
        build_task_page(taskdir.name, desc, frames)
    print(f"per-task pages: {len(list((DOCS/'screenshots').glob('*.html'))) - 3}")
    build_all_tasks()
    build_data_index()
    build_analysis_index()
    build_design_index()
    build_landing()
    build_workflow()
    print("index pages + workflow written")
    # verify: every local png reference (attr or quoted token) and src/href resolves
    missing = []
    for f in DOCS.rglob("*.html"):
        h = re.sub(r'alt="[^"]*"', '', f.read_text())  # drop alt text (filenames, not refs)
        refs = set(re.findall(r'(?:src|href)=["\']([^"\']+)["\']', h))
        refs |= set(re.findall(r'["\']([^"\']*\.png)["\']', h))
        for m in refs:
            if m.startswith(("http", "#", "mailto:", "data:")) or m == "": continue
            if not (f.parent / m).resolve().exists():
                missing.append((str(f.relative_to(DOCS)), m))
    if missing:
        for mm in missing[:40]: print("MISSING:", *mm)
        print(f"{len(missing)} broken refs")
    else:
        print("all local refs resolve ✔")
    total = sum(f.stat().st_size for f in DOCS.rglob("*") if f.is_file())
    print(f"docs size: {total/1e6:.0f} MB, files: {len(list(DOCS.rglob('*')))}")

if __name__ == "__main__":
    main()
