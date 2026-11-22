"""Phase-I review deck for the EdgeAI project, following the department's template.

Template slide order: title, agenda, abstract, project scope & clarity, requirement
specification & validation, innovation & potential impact, literature survey,
high-level design, deliverables, references. A results slide is added before the
deliverables. 4:3, Century Gothic, footer "Dept of CSE., SOE-Dayananda Sagar
University" and "n of N" numbering, as in the template. Numbers come from the results.

Run: uv run --with python-pptx python report/build_review_ppt.py <out.pptx>
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
OUT = Path(sys.argv[1])
FONT = "Century Gothic"
DARK = RGBColor(0x3B, 0x4E, 0x2A)    # olive green, close to the template's Wisp theme
ACCENT = RGBColor(0x8A, 0x9A, 0x5B)
CREAM = RGBColor(0xFA, 0xF8, 0xF0)
GREY = RGBColor(0x59, 0x59, 0x59)
TITLE = ("EdgeQuant: Adaptive and Resource-Aware Edge Intelligence for "
         "Quantitative Research and Financial Decision Support")

meta = json.loads((ROOT / "results_paper" / "meta.json").read_text())
sm = pd.read_csv(ROOT / "results_paper" / "summary.csv")
dev = pd.read_csv(ROOT / "results_phone" / "summary.csv")


def g(cond, arch, col):
    return float(sm[(sm.condition == cond) & (sm.arch == arch)][col].iloc[0])


def ph(run, col, device="Android phone"):
    return float(dev[(dev.device == device) & (dev.run == run)][col].iloc[0])


prs = Presentation()
prs.slide_width, prs.slide_height = Inches(10), Inches(7.5)
W, H = prs.slide_width, prs.slide_height
BLANK = prs.slide_layouts[6]
TOTAL = 12
slides_made = [0]


def tb(s, x, y, w, h, text, size=18, bold=False, color=None, align=None):
    box = s.shapes.add_textbox(x, y, w, h)
    tf = box.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.text = text
    p.font.name, p.font.size, p.font.bold = FONT, Pt(size), bold
    p.font.color.rgb = color or RGBColor(0x26, 0x26, 0x26)
    if align is not None:
        p.alignment = align
    return box


def decorate(s):
    bg = s.background.fill
    bg.solid()
    bg.fore_color.rgb = CREAM
    band = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, H - Inches(0.45), W, Inches(0.45))
    band.fill.solid()
    band.fill.fore_color.rgb = ACCENT
    band.line.fill.background()


def slide(title):
    slides_made[0] += 1
    s = prs.slides.add_slide(BLANK)
    decorate(s)
    tb(s, Inches(0.5), Inches(0.3), Inches(9), Inches(0.9), title, 28, False, DARK)
    line = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.5), Inches(1.15), Inches(9), Inches(0.04))
    line.fill.solid()
    line.fill.fore_color.rgb = ACCENT
    line.line.fill.background()
    tb(s, Inches(0.4), H - Inches(0.42), Inches(6), Inches(0.4), "Dept of CSE., SOE-Dayananda Sagar University",
       11, color=RGBColor(0xFF, 0xFF, 0xFF))
    tb(s, Inches(8.2), H - Inches(0.42), Inches(1.5), Inches(0.4), f"{slides_made[0]} of {TOTAL}", 11,
       color=RGBColor(0xFF, 0xFF, 0xFF), align=PP_ALIGN.RIGHT)
    return s


def bullets(s, items, x=0.6, y=1.4, w=8.8, h=5.4, size=17):
    tf = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h)).text_frame
    tf.word_wrap = True
    for i, it in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        level = 1 if it.startswith("  ") else 0
        it = it.strip()
        head, _, rest = it.partition("|")
        r = p.add_run()
        r.text = ("– " if level else "• ") + (head if rest else it)
        r.font.name, r.font.size = FONT, Pt(size - 2 * level)
        r.font.bold = bool(rest)
        if rest:
            r2 = p.add_run()
            r2.text = rest
            r2.font.name, r2.font.size = FONT, Pt(size - 2 * level)
        p.level = level
        p.space_after = Pt(6)


def table(s, rows, widths, x=0.4, y=1.4, size=11):
    t = s.shapes.add_table(len(rows), len(rows[0]), Inches(x), Inches(y), Inches(sum(widths)),
                           Inches(0.35 * len(rows))).table
    for j, wd in enumerate(widths):
        t.columns[j].width = Inches(wd)
    for i, row in enumerate(rows):
        for j, v in enumerate(row):
            c = t.cell(i, j)
            c.text = str(v)
            c.fill.solid()
            c.fill.fore_color.rgb = DARK if i == 0 else RGBColor(0xFF, 0xFF, 0xFF)
            for p in c.text_frame.paragraphs:
                p.font.name, p.font.size, p.font.bold = FONT, Pt(size), i == 0
                p.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF) if i == 0 else RGBColor(0x26, 0x26, 0x26)


# 1 Title (template: title in capitals, team no, presenters, "Major Project Phase-I", supervision)
slides_made[0] += 1
s = prs.slides.add_slide(BLANK)
decorate(s)
tb(s, Inches(0.6), Inches(0.5), Inches(8.8), Inches(0.5), "EdgeAI Project", 22, True, ACCENT, PP_ALIGN.CENTER)
tb(s, Inches(0.6), Inches(1.1), Inches(8.8), Inches(1.9), TITLE.upper(), 22, True, DARK, PP_ALIGN.CENTER)
tb(s, Inches(0.6), Inches(3.2), Inches(8.8), Inches(0.4), "Team No : __", 16, align=PP_ALIGN.CENTER)
box = tb(s, Inches(0.6), Inches(3.8), Inches(4.4), Inches(1.6), "Presented By:", 16, True, DARK)
p = box.text_frame.add_paragraph()
p.text = "Swapnil Kashinath Kodliwadmath (ENG23CS0665)"
p.font.name, p.font.size = FONT, Pt(15)
box = tb(s, Inches(5.2), Inches(3.8), Inches(4.2), Inches(1.6), "Under the Supervision of:", 16, True, DARK,
         PP_ALIGN.RIGHT)
p = box.text_frame.add_paragraph()
p.text, p.alignment = "Prof. Abhishek Kumar Pandey", PP_ALIGN.RIGHT
p.font.name, p.font.size = FONT, Pt(15)
tb(s, Inches(0.6), Inches(5.8), Inches(8.8), Inches(0.8),
   "Department of Computer Science and Engineering\nSchool of Engineering, Dayananda Sagar University", 14,
   align=PP_ALIGN.CENTER)
tb(s, Inches(0.4), H - Inches(0.42), Inches(6), Inches(0.4), "Dept of CSE., SOE-Dayananda Sagar University", 11,
   color=RGBColor(0xFF, 0xFF, 0xFF))
tb(s, Inches(8.2), H - Inches(0.42), Inches(1.5), Inches(0.4), f"1 of {TOTAL}", 11,
   color=RGBColor(0xFF, 0xFF, 0xFF), align=PP_ALIGN.RIGHT)

# 2 Agenda
s = slide("Agenda")
bullets(s, ["Abstract", "Project Scope & Clarity", "Requirement Specification & Validation",
            "Innovation & Potential Impact", "Literature Survey", "High-Level Design", "Results",
            "Deliverables", "References"], size=18)

# 3 Abstract (template: key points only - why, what, how, expected result)
s = slide("Abstract")
bullets(s, [
    "Why this work: |market analytics usually runs on a server, which costs network delay and data, and stops when "
    "the connection drops.",
    "What we do: |run the analytics on the device (laptop or phone) and let it decide, per input, which model to use "
    "and whether to ask the server.",
    "How: |small neural network (full and 8-bit versions) on the device, larger random forest on the server, and an "
    "adaptive router that checks confidence, CPU, memory and network.",
    f"Result: |same quality as the server ({g('normal', 'D_adaptive', 'macro_f1_covered_mean'):.3f} macro-F1), "
    f"{g('normal', 'A_centralized', 'kb_sent_mean') / g('normal', 'D_adaptive', 'kb_sent_mean'):.1f}x less data "
    f"sent, keeps working offline.",
], size=16)

# 4 Project scope & clarity
s = slide("Project Scope & Clarity")
bullets(s, [
    "Goal: |classify the market regime of the next 10 trading days (stable, high volatility, trend up, trend down, "
    "sideways) and flag unusual days, on the device.",
    "Data: |daily prices of 5 exchange-traded funds (SPY, QQQ, IWM, GLD, TLT), 2007 to 2025.",
    "In scope: |data checks, features, models, ONNX export, adaptive router, offline queue, four-way comparison, "
    "Android phone test, dashboard.",
    "Out of scope: |real-money trading, investment advice, high-frequency trading.",
    "Central side: |reuses my final-year project (QRP) as the server that trains the models.",
], size=16)

# 5 Requirement specification & validation
s = slide("Requirement Specification & Validation")
bullets(s, [
    "Functional: |load and validate data; build features with no future data; train, export and quantize models; "
    "route each input; queue results offline; compare architectures; run on a phone.",
    "Non-functional: |reproducible (fixed seeds, saved results), honest (real and simulated numbers kept apart), "
    "portable (same model files on laptop and phone).",
    "Hardware: |laptop Intel i7-4810MQ, 16 GB RAM; phone vivo I2217 (Snapdragon 8+ Gen 1, Android 16).",
    "Software: |Python, scikit-learn, ONNX Runtime 1.20.1, ONNX Runtime Web, psutil.",
    "Validation: |18 automated tests pass; exported models match the originals exactly; phone and laptop give the "
    "same predictions.",
], size=15)

# 6 Innovation & potential impact
s = slide("Innovation & Potential Impact")
bullets(s, [
    "Novelty: |first application (to our knowledge) of confidence- and resource-aware edge/server routing to "
    "market-regime classification.",
    "Different from prior work: |tested under CPU stress, low memory and network outages, with leakage-safe data and "
    "an ablation that shows which rule matters.",
    "Honest finding: |almost all of the speed-up comes from running the expensive anomaly model only when needed.",
    "Impact: |analytics that keeps working offline, sends less data and runs on an ordinary phone.",
    "Future scope: |stronger server model, energy measurement on the phone, learned anomaly gate.",
], size=16)

# 7 Literature survey (template table columns)
s = slide("Literature Survey")
table(s, [
    ["Paper", "Conference / Journal, Year", "Technology / Design", "Results shared by author", "What I infer"],
    ["Neurosurgeon (Kang et al.)", "ASPLOS 2017", "Split a network between phone and cloud", "Lower latency and energy",
     "Edge/server split helps"],
    ["DDNN (Teerapittayanon et al.)", "IEEE ICDCS 2017", "Early exits on device, edge, cloud", "Most inputs exit early",
     "Answer locally when confident"],
    ["Big/Little DNN (Park et al.)", "CODES+ISSS 2015", "Small model first, big if unsure", "Large energy savings",
     "Basis of escalation rule"],
    ["MCDNN (Han et al.)", "ACM MobiSys 2016", "Pick model variant by resources", "More work in same budget",
     "Basis of FP32/INT8 switch"],
    ["Jacob et al.", "IEEE CVPR 2018", "8-bit integer inference", "Faster on supported chips",
     "INT8 depends on hardware"],
    ["Isolation Forest (Liu et al.)", "IEEE ICDM 2008", "Random trees isolate outliers", "Fast unsupervised detection",
     "Suits anomaly flagging"],
], [1.9, 1.5, 1.9, 1.7, 2.2], size=10)

# 8 High-level design
s = slide("High-Level Design")
s.shapes.add_picture(str(ROOT / "paper" / "figures" / "architecture.png"), Inches(0.4), Inches(1.4), width=Inches(9.2))
tb(s, Inches(0.5), Inches(5.6), Inches(9), Inches(1.2),
   "Device: data, features, adaptive router, FP32 / INT8 models, anomaly screen, offline queue.  "
   "Server (QRP): random forest, training and ONNX export, audit record.", 13, color=GREY)

# 9 High-level design: modules and flow
s = slide("High-Level Design: Modules and Flow")
steps = ["Market data", "Features", "Router", "Edge model", "Server (if unsure)", "Result + log"]
bw, gap = 1.35, 0.17
for i, st in enumerate(steps):
    x = Inches(0.4 + i * (bw + gap))
    r = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, x, Inches(1.5), Inches(bw), Inches(0.9))
    r.fill.solid()
    r.fill.fore_color.rgb = RGBColor(0xE6, 0xEB, 0xD8)
    r.line.color.rgb = DARK
    r.text_frame.text = st
    r.text_frame.word_wrap = True
    for p in r.text_frame.paragraphs:
        p.font.name, p.font.size, p.alignment = FONT, Pt(12), PP_ALIGN.CENTER
        p.font.color.rgb = DARK
bullets(s, [
    "Data module: |downloads and validates daily prices.",
    "Feature module: |14 features that use only past data.",
    "Model module: |trains and exports FP32, INT8, random forest and Isolation Forest (ONNX).",
    "Edge runtime: |router, resource monitor, offline queue, decision log.",
    "Experiment harness and dashboard: |replays 2021-2025 through all designs and shows the results.",
], y=2.7, h=4.0, size=15)

# 10 Results
s = slide("Results")
table(s, [
    ["Design", "Macro-F1", "Mean latency (ms)", "Data sent (KB)", "Answers during outage"],
    ["A: Centralized", f"{g('normal', 'A_centralized', 'macro_f1_covered_mean'):.3f}",
     f"{g('normal', 'A_centralized', 'latency_mean_ms_mean'):.2f}", f"{g('normal', 'A_centralized', 'kb_sent_mean'):.0f}",
     f"{100 * g('network_outage', 'A_centralized', 'coverage_mean'):.0f}%"],
    ["B: Edge-only", f"{g('normal', 'B_edge_only', 'macro_f1_covered_mean'):.3f}",
     f"{g('normal', 'B_edge_only', 'latency_mean_ms_mean'):.2f}", f"{g('normal', 'B_edge_only', 'kb_sent_mean'):.0f}",
     f"{100 * g('network_outage', 'B_edge_only', 'coverage_mean'):.0f}%"],
    ["D: Adaptive", f"{g('normal', 'D_adaptive', 'macro_f1_covered_mean'):.3f}",
     f"{g('normal', 'D_adaptive', 'latency_mean_ms_mean'):.2f}", f"{g('normal', 'D_adaptive', 'kb_sent_mean'):.0f}",
     f"{100 * g('network_outage', 'D_adaptive', 'coverage_mean'):.0f}%"],
], [2.2, 1.4, 2.0, 1.7, 1.9], size=12)
bullets(s, [
    f"Phone: |local inference {ph('edge_fp32', 'per_row_ms_mean'):.3f} ms vs {ph('A_centralized', 'lat_p50_mean'):.1f} ms "
    f"Wi-Fi round trip to the server.",
    f"Ablation: |the speed-up comes from gating the anomaly model; it flags "
    f"{g('normal', 'D_adaptive', 'anomaly_flags_mean'):.0f} of {g('normal', 'B_edge_only', 'anomaly_flags_mean'):.0f} anomalies.",
    "INT8: |not faster on this laptop or the phone; the model is already tiny.",
], y=3.2, h=3.4, size=15)

# 11 Deliverables
s = slide("List of Deliverables")
bullets(s, [
    "Working code repository: |data, features, models, edge runtime, experiments, tests (GitHub, private).",
    "Exported models: |FP32 and INT8 edge networks, random forest, Isolation Forest (ONNX).",
    "Experiment results: |4 designs x 4 conditions x 3 runs, plus ablation and Android phone runs.",
    "Edge Intelligence dashboard (demo): |comparison, latency charts, live router replay, phone results.",
    "Project report (DSU format) and research paper (IEEE format).",
    "This presentation.",
], size=16)

# 12 References
s = slide("References")
bullets(s, [
    "[1] W. Shi et al., \"Edge computing: Vision and challenges,\" IEEE IoT Journal, 2016.",
    "[2] Y. Kang et al., \"Neurosurgeon,\" in Proc. ASPLOS, 2017.",
    "[3] S. Teerapittayanon et al., \"Distributed deep neural networks over the cloud, the edge and end devices,\" "
    "in Proc. IEEE ICDCS, 2017.",
    "[4] E. Park et al., \"Big/little deep neural network for ultra low power inference,\" in Proc. CODES+ISSS, 2015.",
    "[5] S. Han et al., \"MCDNN,\" in Proc. ACM MobiSys, 2016.",
    "[6] B. Jacob et al., \"Quantization and training of neural networks for efficient integer-arithmetic-only "
    "inference,\" in Proc. IEEE CVPR, 2018.",
    "[7] F. T. Liu, K. M. Ting and Z.-H. Zhou, \"Isolation forest,\" in Proc. IEEE ICDM, 2008.",
    "[8] J. D. Hamilton, \"A new approach to the economic analysis of nonstationary time series,\" Econometrica, 1989.",
], size=12)

assert slides_made[0] == TOTAL, slides_made[0]
cp = prs.core_properties
cp.author = cp.last_modified_by = "Swapnil Kashinath Kodliwadmath"
cp.title, cp.subject, cp.comments, cp.keywords = TITLE, "EdgeAI Project - Phase-I Review", "", ""
OUT.parent.mkdir(parents=True, exist_ok=True)
prs.save(OUT)
print("saved", OUT, len(prs.slides), "slides")
