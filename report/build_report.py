"""Build the EdgeAI project report (.docx) in the DSU format.

Format (from the department's "Project Report - Document Format"):
Times New Roman; margins T/B/R 2.54 cm, L 3.81 cm; chapter number 18 bold sentence case,
chapter title 18 bold capitals; first-level heading 16 bold capitals; second level 14 bold;
third level 12 italic; table caption 12 bold above the table; figure caption 12 bold below
the figure; body 12, 1.5 lines, justified; page numbers bottom right, front pages i, ii, iii.
Chapter order follows the department's Index-Contents template.

Every number is read from results_paper/, results_phone/ and the figures in paper/figures/.
The cover, certificate, declaration and acknowledgement are the department's own templates,
filled by fill_front.py, and are placed before this document when printing.

Run: uv run --with python-docx python report/build_report.py <out.docx>
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd
from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
OUT = Path(sys.argv[1])
FONT = "Times New Roman"
TITLE = ("EdgeQuant: Adaptive and Resource-Aware Edge Intelligence for "
         "Quantitative Research and Financial Decision Support")

meta = json.loads((ROOT / "results_paper" / "meta.json").read_text())
sm = pd.read_csv(ROOT / "results_paper" / "summary.csv")
dev = pd.read_csv(ROOT / "results_phone" / "summary.csv")
mc = meta["models"]


def g(cond, arch, col):
    return float(sm[(sm.condition == cond) & (sm.arch == arch)][col].iloc[0])


def ph(device, run, col):
    return float(dev[(dev.device == device) & (dev.run == run)][col].iloc[0])


N = {  # numbers used in the prose, all computed
    "f1_edge": mc["edge_fp32"]["macro_f1"], "f1_int8": mc["edge_int8"]["macro_f1"],
    "f1_rf": mc["central_rf"]["macro_f1"], "f1_maj": mc["majority_baseline"]["macro_f1"],
    "acc_edge": mc["edge_fp32"]["accuracy"], "acc_maj": mc["majority_baseline"]["accuracy"],
    "kb_edge": mc["edge_fp32"]["size_kb"], "kb_int8": mc["edge_int8"]["size_kb"],
    "mb_rf": mc["central_rf"]["size_kb"] / 1024, "ratio_size": mc["central_rf"]["size_kb"] / mc["edge_fp32"]["size_kb"],
    "kb_A": g("normal", "A_centralized", "kb_sent_mean"), "kb_D": g("normal", "D_adaptive", "kb_sent_mean"),
    "lat_A": g("normal", "A_centralized", "latency_mean_ms_mean"), "lat_B": g("normal", "B_edge_only", "latency_mean_ms_mean"),
    "lat_D": g("normal", "D_adaptive", "latency_mean_ms_mean"), "lat_nogate": g("normal", "D_no_gate", "latency_mean_ms_mean"),
    "p50_D": g("normal", "D_adaptive", "latency_p50_ms_mean"), "p50_A": g("normal", "A_centralized", "latency_p50_ms_mean"),
    "cov_A_out": g("network_outage", "A_centralized", "coverage_mean"),
    "esc_D": g("normal", "D_adaptive", "escalation_rate_mean"),
    "anom_D": g("normal", "D_adaptive", "anomaly_flags_mean"), "anom_B": g("normal", "B_edge_only", "anomaly_flags_mean"),
    "run_D": g("normal", "D_adaptive", "anomaly_run_share_mean"),
    "int8_mem": g("mem_constrained", "D_adaptive", "int8_share_mean"), "int8_cpu": g("cpu_stress", "D_adaptive", "int8_share_mean"),
    "ph_fp32": ph("Android phone", "edge_fp32", "per_row_ms_mean"), "ph_int8": ph("Android phone", "edge_int8", "per_row_ms_mean"),
    "ph_D": ph("Android phone", "D_adaptive", "per_row_ms_mean"), "ph_rtt": ph("Android phone", "A_centralized", "lat_p50_mean"),
    "ph_rtt95": ph("Android phone", "A_centralized", "lat_p95_mean"),
    "lb_fp32": ph("Laptop browser", "edge_fp32", "per_row_ms_mean"), "lb_rtt": ph("Laptop browser", "A_centralized", "lat_p50_mean"),
    "tau": meta["policy"]["tau"], "budget": meta["policy"]["latency_budget_ms"], "reps": meta["repeats"],
    "rows": meta["data"]["rows"], "cpus": meta["machine"]["logical_cpus"], "ram": meta["machine"]["ram_gb"],
}
N["ratio_phone"] = N["ph_rtt"] / N["ph_fp32"]
N["ratio_kb"] = N["kb_A"] / N["kb_D"]

# ------------------------------------------------------------------ document and styles
doc = Document()
sec = doc.sections[0]
sec.page_height, sec.page_width = Cm(29.7), Cm(21.0)
sec.top_margin = sec.bottom_margin = sec.right_margin = Cm(2.54)
sec.left_margin = Cm(3.81)
TEXT_W = 21.0 - 3.81 - 2.54  # cm


def font(style, size, bold=False, italic=False):
    style.font.name, style.font.size, style.font.bold, style.font.italic = FONT, Pt(size), bold, italic
    style.font.color.rgb = RGBColor(0, 0, 0)
    rpr = style.element.get_or_add_rPr()
    rf = rpr.find(qn("w:rFonts"))
    if rf is None:
        rf = OxmlElement("w:rFonts")
        rpr.insert(0, rf)
    for a in ("asciiTheme", "hAnsiTheme", "eastAsiaTheme", "cstheme"):
        rf.attrib.pop(qn(f"w:{a}"), None)
    for a in ("ascii", "hAnsi", "eastAsia", "cs"):
        rf.set(qn(f"w:{a}"), FONT)


S = doc.styles
font(S["Normal"], 12)
S["Normal"].paragraph_format.line_spacing = 1.5
S["Normal"].paragraph_format.space_after = Pt(6)
S["Normal"].paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
for name, size, bold, italic, align, before, after in (
    ("Heading 1", 18, True, False, WD_ALIGN_PARAGRAPH.CENTER, 0, 24),   # Chapter N + TITLE
    ("Heading 2", 16, True, False, WD_ALIGN_PARAGRAPH.LEFT, 18, 6),     # FIRST LEVEL
    ("Heading 3", 14, True, False, WD_ALIGN_PARAGRAPH.LEFT, 12, 6),     # Second level
    ("Heading 4", 12, False, True, WD_ALIGN_PARAGRAPH.LEFT, 10, 4),     # Third level
):
    st = S[name]
    font(st, size, bold, italic)
    pf = st.paragraph_format
    pf.alignment, pf.space_before, pf.space_after = align, Pt(before), Pt(after)
    pf.keep_with_next, pf.line_spacing = True, 1.5
for name in ("List Bullet", "List Number"):
    font(S[name], 12)
    S[name].paragraph_format.line_spacing = 1.5
    S[name].paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY


def new_style(name, size, bold=False, italic=False, align=WD_ALIGN_PARAGRAPH.CENTER, before=0, after=6):
    st = S.add_style(name, 1)
    st.base_style = S["Normal"]
    font(st, size, bold, italic)
    st.paragraph_format.alignment, st.paragraph_format.space_before = align, Pt(before)
    st.paragraph_format.space_after, st.paragraph_format.line_spacing = Pt(after), 1.15
    return st


new_style("Figure Caption", 12, bold=True, before=4, after=12)
new_style("Table Caption", 12, bold=True, before=10, after=4).paragraph_format.keep_with_next = True
new_style("Front Heading", 16, bold=True, after=18)
new_style("Cell", 10.5, align=WD_ALIGN_PARAGRAPH.LEFT, after=0)
code = new_style("Code", 10, align=WD_ALIGN_PARAGRAPH.LEFT, after=0)
font(code, 10)
code.font.name = "Courier New"
code.element.rPr.rFonts.set(qn("w:ascii"), "Courier New")
code.element.rPr.rFonts.set(qn("w:hAnsi"), "Courier New")


# ------------------------------------------------------------------ helpers
def field(par, instr, placeholder=""):
    for kind in ("begin", None, "separate", "end"):
        r = par.add_run()
        if kind is None:
            it = OxmlElement("w:instrText")
            it.set(qn("xml:space"), "preserve")
            it.text = f" {instr} "
            r._r.append(it)
            continue
        fc = OxmlElement("w:fldChar")
        fc.set(qn("w:fldCharType"), kind)
        if kind == "begin":
            fc.set(qn("w:dirty"), "true")
        r._r.append(fc)
        if kind == "separate" and placeholder:
            par.add_run(placeholder).italic = True


def page_numbering(section, fmt, start):
    sp = section._sectPr
    pg = sp.find(qn("w:pgNumType"))
    if pg is None:
        pg = OxmlElement("w:pgNumType")
        sp.append(pg)
    pg.set(qn("w:fmt"), fmt)
    pg.set(qn("w:start"), str(start))
    section.footer.is_linked_to_previous = False
    fp = section.footer.paragraphs[0]
    fp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    field(fp, "PAGE", "1")


def para(text="", style=None, bold_prefix=None, align=None):
    p = doc.add_paragraph(style=style)
    if bold_prefix:
        p.add_run(bold_prefix).bold = True
    if text:
        p.add_run(text)
    if align is not None:
        p.alignment = align
    return p


def bullets(items):
    for it in items:
        head, _, rest = it.partition("|")
        p = doc.add_paragraph(style="List Bullet")
        if rest:
            p.add_run(head).bold = True
            p.add_run(rest)
        else:
            p.add_run(head)


def page_break():
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)


chapter_no = [0]
label = [""]
counters = {"fig": 0, "tab": 0}


def chapter(title):
    chapter_no[0] += 1
    counters["fig"] = counters["tab"] = 0
    if chapter_no[0] > 1:
        page_break()
    h = doc.add_heading(level=1)
    h.add_run(f"Chapter {chapter_no[0]}")
    h.add_run().add_break()
    h.add_run(title.upper())


def h1(title):  # first-level: 16 bold capitals
    doc.add_heading(title.upper(), level=2)


def h2(title):
    doc.add_heading(title, level=3)


def h3(title):
    doc.add_heading(title, level=4)


def shade(cell, fill="D9E2F3"):
    tcpr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    tcpr.append(shd)


def table(caption, rows, widths=None):
    counters["tab"] += 1
    para(f"Table {label[0] or chapter_no[0]}.{counters['tab']}: {caption}", style="Table Caption")
    ncol = len(rows[0])
    widths = widths or [1] * ncol
    t = doc.add_table(rows=len(rows), cols=ncol)
    t.style, t.alignment, t.autofit = "Table Grid", WD_TABLE_ALIGNMENT.CENTER, False
    for j, col in enumerate(t.columns):
        col.width = Cm(TEXT_W * widths[j] / sum(widths))
    small = ncol >= 7
    for i, row in enumerate(rows):
        for j, val in enumerate(row):
            c = t.cell(i, j)
            c.width = Cm(TEXT_W * widths[j] / sum(widths))
            p = c.paragraphs[0]
            p.style = S["Cell"]
            r = p.add_run(str(val))
            if small:
                r.font.size = Pt(9.5)
            if i == 0:
                r.bold = True
                shade(c)
    trpr = t.rows[0]._tr.get_or_add_trPr()
    th = OxmlElement("w:tblHeader")
    th.set(qn("w:val"), "true")
    trpr.append(th)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)


def figure(path, caption, width_cm):
    counters["fig"] += 1
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.keep_with_next = True
    p.add_run().add_picture(str(path), width=Cm(width_cm))
    para(f"Figure {chapter_no[0]}.{counters['fig']}: {caption}", style="Figure Caption")
    return f"{chapter_no[0]}.{counters['fig']}"


def fig_ref():
    return f"{chapter_no[0]}.{counters['fig'] + 1}"


def tab_ref(offset=1):
    return f"{chapter_no[0]}.{counters['tab'] + offset}"


ARCH = {"A_centralized": "A: Centralized", "B_edge_only": "B: Edge-only", "C_fixed_hybrid": "C: Fixed hybrid",
        "D_adaptive": "D: Adaptive", "D_no_gate": "D without anomaly gate", "D_no_int8": "D without INT8 switch",
        "D_no_escalation": "D without escalation"}


def arch_rows(cond, archs):
    rows = [["Design", "Macro-F1", "Cover. (%)", "Median (ms)", "Mean (ms)", "Sent (KB)", "INT8 (%)",
             "Anomalies"]]
    for a in archs:
        r = sm[(sm.condition == cond) & (sm.arch == a)].iloc[0]
        rows.append([ARCH[a], f"{r.macro_f1_covered_mean:.3f}", f"{100 * r.coverage_mean:.1f}",
                     f"{r.latency_p50_ms_mean:.2f}", f"{r.latency_mean_ms_mean:.2f}", f"{r.kb_sent_mean:.0f}",
                     f"{100 * r.int8_share_mean:.1f}", f"{r.anomaly_flags_mean:.0f}"])
    return rows


MAIN = ["A_centralized", "B_edge_only", "C_fixed_hybrid", "D_adaptive"]
W8 = [2.9, 1.1, 1.0, 1.1, 1.0, 1.0, 0.9, 1.1]

# ------------------------------------------------------------------ front matter (after the template pages)
front = doc.sections[0]
page_numbering(front, "lowerRoman", 5)  # i-iv are the cover, certificate, declaration and acknowledgement

para("TABLE OF CONTENTS", style="Front Heading")
field(doc.add_paragraph(), 'TOC \\o "1-3" \\h \\z \\u',
      "Right-click here and choose Update Field to build the table of contents.")
page_break()

para("NOMENCLATURE USED", style="Front Heading")
ABBR = [("AI", "Artificial Intelligence"), ("CPU", "Central Processing Unit"), ("CSV", "Comma-Separated Values"),
        ("CV", "Cross-Validation"), ("DSR", "Deflated Sharpe Ratio"), ("ETF", "Exchange-Traded Fund"),
        ("FP32", "32-bit Floating Point"), ("INT8", "8-bit Integer"), ("IF", "Isolation Forest"),
        ("KB / MB", "Kilobyte / Megabyte"), ("MACD", "Moving Average Convergence Divergence"),
        ("ML", "Machine Learning"), ("MLP", "Multilayer Perceptron"), ("ms", "Millisecond"),
        ("OHLCV", "Open, High, Low, Close, Volume"), ("ONNX", "Open Neural Network Exchange"),
        ("ORT", "ONNX Runtime"), ("PBO", "Probability of Backtest Overfitting"),
        ("QRP", "Quantitative Research Platform"), ("RF", "Random Forest"), ("RSI", "Relative Strength Index"),
        ("RTT", "Round-Trip Time"), ("VNNI", "Vector Neural Network Instructions"), ("WASM", "WebAssembly")]
t = doc.add_table(rows=len(ABBR), cols=2)
for i, (a, b) in enumerate(ABBR):
    for j, v in enumerate((a, b)):
        c = t.cell(i, j)
        c.width = Cm(4 if j == 0 else TEXT_W - 4)
        c.paragraphs[0].style = S["Cell"]
        c.paragraphs[0].add_run(v).bold = j == 0
page_break()

para("LIST OF FIGURES", style="Front Heading")
field(doc.add_paragraph(), 'TOC \\h \\z \\t "Figure Caption,1"',
      "Right-click here and choose Update Field to build the list of figures.")
page_break()
para("LIST OF TABLES", style="Front Heading")
field(doc.add_paragraph(), 'TOC \\h \\z \\t "Table Caption,1"',
      "Right-click here and choose Update Field to build the list of tables.")
page_break()

para("ABSTRACT", style="Front Heading")
para(f"Market analytics such as estimating the market regime or flagging unusual trading activity usually runs on a "
     f"central server, which costs network delay, data transfer and a dependence on connectivity. This project "
     f"investigates whether an adaptive edge-inference design can reduce these costs without losing quality. "
     f"EdgeQuant classifies the market regime of the next ten trading days for five exchange-traded funds and detects "
     f"anomalous days, using chronologically split, leakage-controlled data from 2007 to 2025. An adaptive router "
     f"chooses between a full-precision and an 8-bit edge model under resource pressure, asks a larger central model "
     f"only when unsure, keeps working offline, and runs an expensive anomaly detector only when a cheap check trips. "
     f"Four inference architectures were compared on identical data under normal, CPU-stress, memory-constrained and "
     f"network-outage conditions, and the edge model was deployed on an Android phone. The adaptive design matched "
     f"the others' macro-F1 ({N['f1_edge']:.3f}), sent {N['ratio_kb']:.1f} times less data than centralized "
     f"inference, kept answering during outages and had the lowest latency. An ablation showed that almost all of "
     f"the speed-up comes from gating the anomaly model, which missed "
     f"{N['anom_B'] - N['anom_D']:.0f} of {N['anom_B']:.0f} anomalies. On the phone, local inference took "
     f"{N['ph_fp32']:.3f} ms against a {N['ph_rtt']:.1f} ms Wi-Fi round trip.")

# ------------------------------------------------------------------ body
body = doc.add_section(WD_SECTION.NEW_PAGE)
page_numbering(body, "decimal", 1)

chapter("Introduction")
h1("1.1 Background")
para("Quantitative finance uses data and computer programs to study markets and make decisions. Two common analytics "
     "tasks are estimating the current market regime, meaning whether the market is calm, volatile, trending up, "
     "trending down or moving sideways, and detecting anomalous days such as a sudden price jump or an unusual "
     "surge in trading volume. These signals help a researcher decide when a trading strategy is likely to work and "
     "when to be cautious.")
para("Such analytics is normally run on a central server. Every new observation is sent to the server and the result "
     "is sent back. Edge computing takes the opposite approach: the computation runs on or near the device where the "
     "data is produced, such as a phone or a laptop [1]. Running machine-learning inference at the edge is called edge "
     "intelligence or Edge AI [2], [3].")
h1("1.2 Motivation")
para("Sending every observation to a server has three costs. Each request pays a network round trip, the device must "
     "stay connected, and the amount of data transferred grows with every observation. Running everything on the "
     "device removes these costs, but only small models fit within a device's CPU and memory budget. Most systems "
     "settle this trade-off once, at design time, by fixing one model and one location. Conditions on a real device "
     "change, however: CPU load, free memory and connectivity all vary. This project asks whether the device should "
     "make the decision itself, for every input.")
h1("1.3 Objectives")
for i, o in enumerate([
    "To build a leakage-safe pipeline that forecasts the market regime of the next ten trading days for five "
    "exchange-traded funds, using chronological, purged data splits.",
    "To train a small edge model in full precision (FP32) and 8-bit (INT8) form, a larger central reference model "
    "and an anomaly detector, and to export all of them to the ONNX format.",
    "To design an adaptive router that chooses the model and the location of inference for every input, based on "
    "model confidence, CPU load, memory, latency and network state, and that keeps working offline.",
    "To compare centralized, edge-only, fixed-hybrid and adaptive inference on identical data under normal, "
    "CPU-stress, memory-constrained and network-outage conditions, and to find which router rule matters through "
    "an ablation study.",
    "To deploy the edge model on a real Android phone and measure on-device inference and real Wi-Fi round trips.",
], start=1):
    para(o, bold_prefix=f"{i}. ")
h1("1.4 Scope of the Project")
para("The project covers data ingestion, feature engineering, regime labelling, model training and export, the edge "
     "runtime and router, the experiment harness, a browser-based phone deployment and an analytics dashboard. It "
     "does not trade real money and makes no claim that any strategy is profitable. The central side reuses the "
     "Quantitative Research Platform (QRP), the author's final-year project, as the server that trains models and "
     "keeps the audit record.")
h1("1.5 Organisation of the Report")
para("Chapter 2 defines the problem. Chapter 3 reviews related work. Chapter 4 describes the proposed design and its "
     "assumptions. Chapter 5 lists the requirements. Chapter 6 explains the methodology and Chapter 7 the "
     "experiments. Chapter 8 presents and discusses the results, and Chapter 9 concludes.")

chapter("Problem Definition")
para("Given a stream of daily market observations on a resource-constrained device that is sometimes offline, the "
     "problem is to classify the market regime of the next ten trading days and flag anomalous days while using as "
     "little computation, latency and network traffic as possible, without lowering classification quality compared "
     "with sending everything to a central server.")
para("Can adaptive, resource-aware edge inference reduce computation and communication in quantitative financial "
     "analytics while keeping market-regime classification and anomaly-detection quality acceptable?",
     bold_prefix="Research question: ")
para("An adaptive hybrid design gives a better trade-off between quality, latency and data transferred than fixed "
     "centralized or fixed edge designs. This is a hypothesis to test, not a result to assume.",
     bold_prefix="Hypothesis: ")
para("The problem has three constraints that shape the solution:")
bullets([
    "No look-ahead: |a feature at day t may only use data up to day t, and labels that look ahead must not leak into "
    "training data [4], [5].",
    "Honest measurement: |real measurements (inference time, CPU contention, model quality) must be kept separate "
    "from simulated conditions (network delay, outages, memory limits).",
    "Same models everywhere: |the same model files must run on the laptop and on the phone and give the same answers.",
])

chapter("Literature Survey")
h1("3.1 Existing Systems")
para("Edge computing moves computation close to the data to reduce latency, bandwidth and cloud dependence [1]; "
     "running AI at the edge has been surveyed by Zhou et al. [2] and Deng et al. [3]. Device-cloud collaborative "
     "inference splits work between the two: Neurosurgeon [6] and Edgent [7] cut a deep network at a layer chosen "
     "from latency and bandwidth, while DDNN [8] and SPINN [9] add early exits so confident inputs finish on the "
     "device. BranchyNet [10] exits a network early when the prediction is confident, Big/Little networks [11] and "
     "IDK cascades [12] call an expensive model only for uncertain inputs, and MCDNN [13] picks model variants under "
     "resource budgets. Quantization to 8-bit integers was established by Jacob et al. [14], with guidance in [15] "
     "and [16]; the ONNX Runtime documentation notes that speed-ups depend on hardware support [17].")
para("In finance, market regimes go back to Hamilton's regime-switching model [18] and are surveyed by Ang and "
     "Timmermann [19]. Isolation Forest [20] is a standard unsupervised anomaly detector, and Ahmed et al. [21] survey "
     "anomaly detection in finance. Low-latency inference in finance has targeted raw speed for high-frequency "
     "trading using FPGAs [22] or programmable switches [23], rather than resource-adaptive inference.")
h1("3.2 Comparative Analysis")
table("Comparison of related work", [
    ["Work", "Venue, year", "Technique", "What it showed", "Relevance here"],
    ["Neurosurgeon [6]", "ASPLOS 2017", "Split one network between phone and cloud", "Lower latency and energy than all-cloud", "Edge/central split"],
    ["DDNN [8]", "ICDCS 2017", "Early exits across device, edge, cloud", "Most inputs exit on the device", "Answer locally if confident"],
    ["BranchyNet [10]", "ICPR 2016", "Exit early when entropy is low", "Faster inference at similar accuracy", "Confidence threshold"],
    ["Big/Little [11]", "CODES+ISSS 2015", "Small model first, big model if unsure", "Large energy savings", "Escalation rule"],
    ["MCDNN [13]", "MobiSys 2016", "Choose model variant under resource budget", "Fits more work into fixed budgets", "FP32/INT8 switching"],
    ["Jacob et al. [14]", "CVPR 2018", "Integer-only INT8 inference", "Faster on supported hardware", "INT8 edge model"],
    ["Isolation Forest [20]", "ICDM 2008", "Isolate anomalies with random trees", "Fast, unsupervised detection", "Anomaly model"],
    ["Hong et al. [23]", "ECAI 2024", "ML inside network switches for trading", "Very low latency", "Finance at the network edge"],
], widths=[2.2, 1.6, 2.6, 2.4, 2.0])
h1("3.3 Research Gap")
para("Each mechanism used in this project is established on its own. No peer-reviewed work found combines resource- "
     "and confidence-aware edge-central routing with financial market-regime classification, or evaluates it against "
     "centralized, edge-only and fixed-hybrid baselines under CPU-stress, memory-constrained and network-outage "
     "conditions with leakage-controlled data. The contribution of this project is that integration and its honest "
     "evaluation, not any single technique.")

chapter("Project Description")
h1("4.1 Proposed Design")
para(f"EdgeQuant has two sides (Figure {fig_ref()}). The edge side runs on a laptop or a phone: it builds features from "
     f"market data and passes them to an adaptive router, which chooses the model and the location of inference for "
     f"each input. The central side is the Quantitative Research Platform, which trains the models, exports them to "
     f"ONNX and stores the audit record. The edge side only runs inference, using ONNX Runtime, so the device needs "
     f"no training library.")
figure(ROOT / "paper" / "figures" / "architecture.png", "System architecture of EdgeQuant", TEXT_W)
para("The main modules are:")
bullets([
    "Data module: |downloads and validates daily OHLCV data and caches it as CSV.",
    "Feature module: |computes 14 backward-looking features per day.",
    "Label and split modules: |create next-ten-day regime labels and chronological, purged splits.",
    "Model module: |trains the edge network, the central random forest and the Isolation Forest, and exports them.",
    "Edge runtime: |runs the models, monitors resources, simulates the network and keeps the offline queue.",
    "Experiment harness and dashboard: |replays the test period through every architecture and shows the results.",
])
h1("4.2 Assumptions and Dependencies")
bullets([
    "Daily data from Yahoo Finance is accurate enough for research; it is adjusted for splits and dividends.",
    "Regimes defined from future returns and volatility are a reasonable approximation of market conditions.",
    "On the laptop, network delay, outages and memory limits are simulated; CPU load is real.",
    "The phone runs the model in its browser, which cannot report CPU load or free memory.",
    "The software depends on Python, scikit-learn, ONNX, ONNX Runtime 1.20.1, ONNX Runtime Web and psutil.",
])

chapter("Requirements")
h1("5.1 Functional Requirements")
for i, r in enumerate([
    "The system shall load daily OHLCV data from a provider or a CSV file and reject invalid data with a clear error.",
    "The system shall compute features that use only data available on each day.",
    "The system shall label regimes and split data by date with purging and an embargo.",
    "The system shall train, export and quantize the models, and verify the exported models against the originals.",
    "The router shall choose FP32 or INT8 under resource pressure, escalate low-confidence inputs when online, queue "
    "them when offline, and log the reason for every decision.",
    "The harness shall replay identical test data through four architectures under four conditions and record "
    "quality, latency, data sent and anomaly flags.",
    "The phone page shall run the edge model on the device and send its measurements back to the laptop.",
], start=1):
    para(r, bold_prefix=f"FR{i}. ")
h1("5.2 Non-Functional Requirements")
bullets([
    "Reproducibility: |fixed seeds, cached data and generated tables, so every number can be regenerated.",
    "Honesty: |measured and simulated quantities are stored in separate fields and labelled.",
    "Portability: |the same ONNX files run natively on Windows and in a browser on Android.",
    "Testability: |automated tests cover data validation, features, labels, splits, export and routing rules.",
])
h1("5.3 Hardware Requirements")
table("Hardware used", [
    ["Device", "Specification", "Role"],
    ["Laptop", f"Intel Core i7-4810MQ (Haswell, 2014), {N['cpus']} logical CPUs, {N['ram']:.0f} GB RAM, Windows 11",
     "Training, central server, laptop experiments"],
    ["Phone", "vivo I2217, Qualcomm Snapdragon 8+ Gen 1 (SM8475), Android 16, Chrome", "Real edge device"],
    ["Network", "Home Wi-Fi; phone connected through Android wireless debugging", "Real round trips"],
], widths=[1.2, 3.2, 2.0])
h1("5.4 Software Requirements")
table("Software used", [
    ["Software", "Version", "Purpose"],
    ["Python", meta["machine"]["python"], "Main language"],
    ["scikit-learn", "1.x", "Training the models"],
    ["ONNX, skl2onnx", "1.x", "Exporting models"],
    ["ONNX Runtime", "1.20.1", "Inference on the laptop, INT8 quantization"],
    ["ONNX Runtime Web", "1.20.1", "Inference in the phone browser (WebAssembly)"],
    ["psutil", "6.x", "Reading CPU and memory"],
    ["yfinance, pandas, NumPy", "current", "Data download and processing"],
    ["uv, pytest, Git", "current", "Environment, tests, version control"],
], widths=[2.0, 1.2, 3.2])
h1("5.5 Dataset Description")
share = meta["data"]["test_label_share"]
para(f"Daily adjusted data for SPY, QQQ, IWM, GLD and TLT from January 2007 to December 2025 was used, giving "
     f"{N['rows']['train']} training rows (to 2017), {N['rows']['val']} validation rows (2018 to 2020) and "
     f"{N['rows']['test']} test rows (2021 to 2025). Each row has 14 features and one of five regime labels. In the "
     f"test period the labels are {100 * share['SIDEWAYS']:.1f}% sideways, {100 * share['HIGH_VOL']:.1f}% high "
     f"volatility, {100 * share['TREND_UP']:.1f}% trend up, {100 * share['TREND_DOWN']:.1f}% trend down and "
     f"{100 * share['STABLE']:.1f}% stable.")

chapter("Methodology")
h1("6.1 Data Validation and Features")
para("Every dataset is checked for missing columns, non-positive prices, high below low and negative volume, and "
     "duplicate dates are removed. Fourteen features are computed for each day: one-day log return, 10- and 20-day "
     "volatility, the ratio of short to long volatility, 20- and 60-day momentum, distance from the 20- and 50-day "
     "exponential moving averages, the 14-day RSI, the normalised MACD histogram, Bollinger %B, a 20-day volume "
     "z-score, the 60-day drawdown and the 10-day average price range. A test changes prices after a cut-off date "
     "and checks that no feature before the cut-off changes.")
h1("6.2 Regime Labels")
para("The label for day t describes the next ten trading days. Using the forward volatility and the forward return "
     "scaled by that volatility, a day is labelled high volatility if forward volatility is above the 80th "
     "percentile, trend up or trend down if the scaled return is above 1 or below -1, stable if volatility is at or "
     "below the 35th percentile, and sideways otherwise. The percentiles are fitted on training rows only.")
h1("6.3 Chronological Splits")
para("Data is split by date into training, validation and test periods. Because each label looks ten days ahead, "
     "the last ten rows before each boundary plus a five-day embargo are removed, so no training label uses prices "
     "from a later period [5]. Shuffled or k-fold splitting is never used.")
h1("6.4 Models")
table("Models used", [
    ["Model", "Type", "Where it runs", "Size (KB)"],
    ["Edge FP32", "Neural network, layers 32 and 16", "Device", f"{N['kb_edge']:.1f}"],
    ["Edge INT8", "Same network, 8-bit weights", "Device (under pressure)", f"{N['kb_int8']:.1f}"],
    ["Central RF", "Random forest, 300 trees", "Server", f"{mc['central_rf']['size_kb']:.0f}"],
    ["Isolation Forest", "Anomaly detector, 100 trees", "Device or server", f"{mc['anomaly_iforest']['size_kb']:.0f}"],
], widths=[1.4, 2.4, 1.8, 1.0])
h1("6.5 Inference Architectures")
bullets([
    "A, Centralized: |every input goes to the server, which runs the random forest and the anomaly model.",
    "B, Edge-only: |the FP32 network and the anomaly model run on the device for every input.",
    "C, Fixed hybrid: |the regime is classified on the device and anomaly detection runs on the server.",
    "D, Adaptive: |the router described next.",
])
h1("6.6 Adaptive Router")
para("For each input the router:")
for i, s in enumerate([
    "reads CPU load and free memory every 50 inputs, charging the time spent to its own latency;",
    f"declares pressure if CPU is above 85%, free memory is below 512 MB, or its last call took more than "
    f"{N['budget']:.2f} ms, and then uses the INT8 model instead of the FP32 model;",
    f"if the edge model's confidence is below {N['tau']:.2f} and the network is up, asks the central random forest; "
    f"if the network is down, keeps the local answer and queues the input for later audit;",
    "runs the Isolation Forest only if a cheap check trips (a return or volume z-score above 4) or the predicted "
    "regime is high volatility;",
    "logs the reason for its decision.",
], start=1):
    para(s, bold_prefix=f"{i}. ")
para(f"The confidence threshold {N['tau']:.2f} was chosen on the validation years only and then frozen, so the test "
     f"period never influenced it.")
h1("6.7 Android Deployment")
para("For the phone, the edge network was rebuilt from basic ONNX operators so that ONNX Runtime Web can run it in a "
     "browser, and checked to give the same predictions as the laptop model on every test row. The laptop runs a "
     "small server that answers central requests. The phone opens the test page in Chrome and reaches the server "
     "over the wireless-debugging link, so every central request is a real Wi-Fi round trip.")

chapter("Experimentation")
h1("7.1 Experimental Conditions")
table("Experimental conditions", [
    ["Condition", "What changes", "Real or simulated"],
    ["Normal", "Nothing", "-"],
    ["CPU stress", f"One busy background process per logical CPU ({N['cpus']})", "Real"],
    ["Memory constrained", "Free memory reported as 256 MB", "Simulated"],
    ["Network outage", "Link down for 50 of every 200 inputs (25%)", "Simulated"],
], widths=[1.6, 3.4, 1.4])
h1("7.2 Measured and Simulated Quantities")
para("Inference time is real wall-clock time of ONNX Runtime on the laptop. The network round trip on the laptop is "
     "simulated as 60 ms median with random variation, stored in a separate field and added only when a request is "
     "made. On the phone, round trips are real. Communication counts 4 bytes per feature value and 16 bytes per "
     "compact result.")
h1("7.3 Metrics")
bullets([
    "Macro-F1: |the F1 score averaged over the five regimes, so rare regimes count equally.",
    "Coverage: |the share of inputs that received an answer.",
    "Latency: |median and mean time per input, including any network round trip.",
    "Data sent: |kilobytes sent to the server over the whole test period.",
    "Anomalies flagged: |how many days the Isolation Forest marked as anomalous.",
])
h1("7.4 Procedure")
para(f"Each architecture replayed all {N['rows']['test']} test rows in date order under each condition, {N['reps']} "
     f"times. Three extra versions of the router, each with one rule switched off, were run for the ablation study. "
     f"The models are trained once with a fixed seed, so the repetitions measure timing variation, not training "
     f"variation. On the phone, each configuration ran three times.")

chapter("Result and Discussion")
h1("8.1 Model Quality and Cost")
mt = [["Model", "Accuracy", "Macro-F1", "Size (KB)", "Median time (ms)"]]
mt.append(["Majority baseline", f"{N['acc_maj']:.3f}", f"{N['f1_maj']:.3f}", "-", "-"])
for k, n in [("edge_fp32", "Edge FP32"), ("edge_int8", "Edge INT8"), ("central_rf", "Central random forest")]:
    x = mc[k]
    mt.append([n, f"{x['accuracy']:.3f}", f"{x['macro_f1']:.3f}", f"{x['size_kb']:.1f}", f"{x['p50_ms']:.3f}"])
para(f"Table {tab_ref()} compares the models on the test set. Forecasting the next ten days is hard: the edge "
     f"network's accuracy ({N['acc_edge']:.3f}) is only a little above always predicting the most common regime "
     f"({N['acc_maj']:.3f}), although its macro-F1 is {N['f1_edge'] / N['f1_maj']:.1f} times higher. The central "
     f"random forest reaches almost the same macro-F1 ({N['f1_rf']:.3f}) while being {N['ratio_size']:.0f} times "
     f"larger. INT8 lowers macro-F1 slightly and, on this laptop, is not faster.")
table("Model quality and cost on the test set", mt, widths=[2.4, 1.2, 1.2, 1.2, 1.4])
h1("8.2 Architecture Comparison")
para(f"Table {tab_ref()} shows the four architectures under normal conditions and Figure {fig_ref()} shows their "
     f"latency. Quality is almost identical because the central model is barely better than the edge model, so the "
     f"router sends only {100 * N['esc_D']:.1f}% of inputs to the server. The adaptive design sent {N['kb_D']:.0f} KB "
     f"against {N['kb_A']:.0f} KB for centralized inference, and its mean latency was {N['lat_D']:.2f} ms against "
     f"{N['lat_B']:.2f} ms for edge-only and {N['lat_A']:.2f} ms for centralized inference.")
table("Architectures under normal conditions", arch_rows("normal", MAIN), widths=W8)
figure(ROOT / "paper" / "figures" / "latency.png",
       "Latency on a log scale: (a) laptop replay, (b) Android phone and laptop browser", TEXT_W)
para(f"During network outages (Table {tab_ref()}) centralized inference answered only "
     f"{100 * N['cov_A_out']:.1f}% of inputs, while edge-only and adaptive inference answered every input.")
table("Architectures under network outage", arch_rows("network_outage", MAIN), widths=W8)
para(f"Under real CPU stress (Table {tab_ref()}) latency changed little, because each edge inference takes only "
     f"tens of microseconds; the router switched to INT8 for {100 * N['int8_cpu']:.1f}% of inputs. Under the "
     f"simulated memory limit (Table {tab_ref(2)}) it used INT8 for {100 * N['int8_mem']:.1f}% of inputs, as "
     f"designed, at a small cost in macro-F1.")
table("Architectures under CPU stress", arch_rows("cpu_stress", MAIN), widths=W8)
table("Architectures under memory constraint", arch_rows("mem_constrained", MAIN), widths=W8)
h1("8.3 Ablation Study")
para(f"Table {tab_ref()} switches off one router rule at a time. Without the anomaly gate, the mean latency rises "
     f"from {N['lat_D']:.2f} ms to {N['lat_nogate']:.2f} ms, the same as edge-only inference, while switching off "
     f"INT8 or escalation changes almost nothing. Almost all of the speed-up therefore comes from running the "
     f"anomaly model only when a cheap check trips, on {100 * N['run_D']:.0f}% of inputs. The price is that the gated "
     f"router flagged {N['anom_D']:.0f} anomalies where always-on detection flagged {N['anom_B']:.0f}.")
table("Ablation of the adaptive router (normal conditions)",
      arch_rows("normal", ["D_adaptive", "D_no_gate", "D_no_int8", "D_no_escalation"]), widths=W8)
h1("8.4 Android Phone Results")
pt = [["Configuration", "Phone (ms per inference)", "Laptop browser (ms per inference)", "Macro-F1"]]
for k, n in [("edge_fp32", "Edge FP32"), ("edge_int8", "Edge INT8"), ("D_adaptive", "D: Adaptive"),
             ("A_centralized", "A: Centralized (network call)")]:
    pt.append([n, f"{ph('Android phone', k, 'per_row_ms_mean'):.3f}", f"{ph('Laptop browser', k, 'per_row_ms_mean'):.3f}",
               f"{ph('Android phone', k, 'macro_f1_mean'):.3f}"])
para(f"Table {tab_ref()} gives the phone results. Local inference took {N['ph_fp32']:.3f} ms, while a real Wi-Fi "
     f"round trip to the laptop took {N['ph_rtt']:.1f} ms at the median and {N['ph_rtt95']:.1f} ms at the 95th "
     f"percentile, so answering on the phone was about {N['ratio_phone']:.0f} times cheaper than asking the server. "
     f"INT8 ({N['ph_int8']:.3f} ms) was again not faster. The phone, the laptop browser and the laptop gave "
     f"identical predictions. The centralized macro-F1 is computed on every tenth row only, so it differs slightly.")
table("Android phone and laptop browser (ONNX Runtime Web)", pt, widths=[2.4, 1.6, 1.8, 1.0])
h1("8.5 Effect on a Simple Strategy")
st = [["Predictions from", "Total return (%)", "Sharpe ratio", "Max drawdown (%)"]]
for a in MAIN:
    r = sm[(sm.condition == "normal") & (sm.arch == a)].iloc[0]
    st.append([ARCH[a], f"{100 * r.strat_total_return_mean:.1f}", f"{r.strat_sharpe_mean:.2f}",
               f"{100 * r.strat_max_drawdown_mean:.1f}"])
bh = meta["buy_and_hold"]
st.append(["Buy and hold", f"{100 * bh['total_return']:.1f}", f"{bh['sharpe']:.2f}", f"{100 * bh['max_drawdown']:.1f}"])
para(f"A simple long-only filter stays invested unless high volatility or a down-trend is predicted, paying 0.05% "
     f"per switch (Table {tab_ref()}). No version beat buy-and-hold on return or Sharpe ratio over 2021 to 2025, "
     f"although all reduced the largest fall. This shows that the choice of architecture can change a financial "
     f"result; it is not evidence of a profitable strategy.")
table("Regime-filter strategy, 2021 to 2025", st, widths=[2.2, 1.4, 1.2, 1.4])
h1("8.6 Discussion")
para("The hypothesis is partly supported. The adaptive design gave the best latency and data trade-off at equal "
     "quality and kept answering during outages, but its gain came from one rule, gating the anomaly model, rather "
     "than from the combination of rules. Escalation helped little because the central model was not more accurate; "
     "a cascade cannot improve quality when the bigger model is not better [11], [12]. INT8 brought no speed-up on a "
     "2014 Haswell laptop without VNNI instructions or in WebAssembly on the phone, as the ONNX Runtime documentation "
     "warns for small models and older hardware [17]. Finally, resource monitoring must be cheap: an early version "
     "that read system memory on every input spent more time monitoring than inferring.")
h1("8.7 Limitations")
bullets([
    "On the laptop, network delay, outages and the memory limit are simulated; CPU load is real.",
    "On the phone only the regime model ran, and the router could use only its latency rule.",
    "Models were trained once with a fixed seed, so repetitions measure timing noise only.",
    "Forecast accuracy is only a little above the majority baseline; the study is about inference design.",
    "Energy per inference was not measured, because no reliable power meter was available.",
])

chapter("Conclusion and Future Work")
para(f"This project built EdgeQuant, an adaptive edge-inference system for market-regime classification and anomaly "
     f"detection, and compared it with centralized, edge-only and fixed-hybrid inference on leakage-controlled data "
     f"under four conditions and on a real Android phone. The adaptive design matched the quality of the "
     f"alternatives, sent {N['ratio_kb']:.1f} times less data than centralized inference, kept answering during "
     f"outages and had the lowest latency. The ablation showed that this gain comes almost entirely from running the "
     f"anomaly model only when needed, at the cost of some missed anomalies, while INT8 switching and escalation "
     f"added little on the tested hardware.")
para("Future work includes a central model that is clearly stronger than the edge model, repeated training with "
     "different seeds, energy measurement on the phone, and a learned rather than hand-set anomaly gate.")

# ------------------------------------------------------------------ references
page_break()
doc.add_heading("REFERENCES", level=1)
REFS = (ROOT / "report" / "references.txt").read_text(encoding="utf-8").strip().splitlines()
for i, ref in enumerate(REFS, 1):
    p = para(ref, bold_prefix=f"[{i}] ", align=WD_ALIGN_PARAGRAPH.LEFT)
    p.paragraph_format.left_indent = Cm(0.9)
    p.paragraph_format.first_line_indent = Cm(-0.9)
    p.paragraph_format.line_spacing = 1.15

page_break()
doc.add_heading("APPENDIX A", level=1)
label[0], counters["tab"] = "A", 0
para("Reproducing the results", style="Heading 3")
for line in ["uv sync", "uv run pytest",
             "EDGEQUANT_OUT=results_paper EDGEQUANT_REPEATS=3 EDGEQUANT_ABLATIONS=1 \\",
             "    uv run python experiments/run_all.py",
             "uv run python experiments/export_web.py",
             "uv run python experiments/phone_server.py   # then open the phone page",
             "uv run python experiments/analyze_device.py",
             "EDGEQUANT_OUT=results_paper uv run python experiments/build_figures.py"]:
    doc.add_paragraph(line, style="Code")
para("Repository structure", style="Heading 3")
table("Main folders of the repository", [
    ["Folder", "Contents"],
    ["edgequant/", "Data, features, labels, splits, models and the edge runtime"],
    ["experiments/", "Experiment harness, dashboard, figures, phone server and analysis"],
    ["phone/", "Phone test page and browser models"],
    ["results_paper/, results_phone/", "Committed result files"],
    ["paper/", "Research paper in IEEE format"],
    ["tests/", "Automated tests"],
], widths=[2.0, 4.4])

# ask Word to update the TOC and lists when the file is opened
uf = OxmlElement("w:updateFields")
uf.set(qn("w:val"), "true")
settings = doc.settings.element
LATER = {"hdrShapeDefaults", "footnotePr", "endnotePr", "compat", "docVars", "rsids", "mathPr",
         "attachedSchema", "themeFontLang", "clrSchemeMapping", "doNotIncludeSubdocsInStats",
         "doNotAutoCompressPictures", "forceUpgrade", "captions", "readModeInkLockDown", "smartTagType",
         "schemaLibrary", "shapeDefaults", "doNotEmbedSmartTags", "decimalSymbol", "listSeparator"}
anchor = next((c for c in settings if c.tag.split("}")[-1] in LATER), None)
(settings.append(uf) if anchor is None else anchor.addprevious(uf))
cp = doc.core_properties
cp.author = cp.last_modified_by = "Swapnil Kashinath Kodliwadmath"
cp.title, cp.subject, cp.comments, cp.keywords = TITLE, "EdgeAI Project Report", "", ""
OUT.parent.mkdir(parents=True, exist_ok=True)
doc.save(OUT)
print("saved", OUT)
