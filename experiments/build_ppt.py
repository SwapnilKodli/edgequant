"""Build the Edge AI review deck from results/ (no hand-typed numbers)."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pandas as pd
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / os.environ.get("EDGEQUANT_OUT", "results")
NAVY = RGBColor(0x1F, 0x38, 0x64)
LIGHT = RGBColor(0xD9, 0xE2, 0xF3)
PALE = RGBColor(0xF2, 0xF5, 0xFB)
GREY = RGBColor(0x55, 0x55, 0x55)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
HIL = RGBColor(0xFF, 0xF4, 0xCC)
FOOT = "EdgeQuant: Adaptive and Resource-Aware Edge Intelligence"
ARCH = {"A_centralized": "A. Centralized", "B_edge_only": "B. Edge-only",
        "C_fixed_hybrid": "C. Fixed hybrid", "D_adaptive": "D. Adaptive (proposed)"}

prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
BLANK, W = prs.slide_layouts[6], prs.slide_width
count = [0]


def text(s, x, y, w, h, t, size=20, bold=False, color=None, align=None):
    tb = s.shapes.add_textbox(x, y, w, h)
    tb.text_frame.word_wrap = True
    p = tb.text_frame.paragraphs[0]
    p.text, p.font.size, p.font.bold, p.font.name = t, Pt(size), bold, "Calibri"
    if color:
        p.font.color.rgb = color
    if align:
        p.alignment = align
    return tb


def base(title):
    count[0] += 1
    s = prs.slides.add_slide(BLANK)
    text(s, Inches(0.6), Inches(0.35), Inches(12), Inches(0.8), title, 32, True, NAVY)
    bar = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.6), Inches(1.1), Inches(12.13), Inches(0.06))
    bar.fill.solid(); bar.fill.fore_color.rgb = NAVY; bar.line.fill.background()
    text(s, Inches(0.6), Inches(7.0), Inches(9), Inches(0.4), FOOT, 11, color=GREY)
    text(s, Inches(10.2), Inches(7.0), Inches(2.5), Inches(0.4), str(count[0] + 1), 11, color=GREY, align=PP_ALIGN.RIGHT)
    return s


def bullets(s, items, x=0.6, y=1.4, w=12.1, h=5.4, size=20, numbered=False):
    tf = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h)).text_frame
    tf.word_wrap = True
    for i, it in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        head, _, rest = it.partition("|")
        r = p.add_run(); r.text = (f"{i + 1}. " if numbered else "•  ") + (head if rest else "")
        r.font.bold, r.font.size, r.font.name = bool(rest), Pt(size), "Calibri"
        r = p.add_run(); r.text = rest if rest else head
        r.font.size, r.font.name = Pt(size), "Calibri"
        p.space_after = Pt(8)


def table(s, rows, widths, x=0.6, y=1.4, size=14, hl=None):
    t = s.shapes.add_table(len(rows), len(rows[0]), Inches(x), Inches(y), Inches(sum(widths)), Inches(0.4 * len(rows))).table
    for j, wd in enumerate(widths):
        t.columns[j].width = Inches(wd)
    for i, r in enumerate(rows):
        for j, v in enumerate(r):
            c = t.cell(i, j); c.text = str(v); c.fill.solid()
            c.fill.fore_color.rgb = LIGHT if i == 0 else (HIL if hl is not None and i == hl else WHITE)
            for p in c.text_frame.paragraphs:
                p.font.size, p.font.name, p.font.bold = Pt(size), "Calibri", i == 0
                p.font.color.rgb = NAVY if i == 0 else RGBColor(0x22, 0x22, 0x22)


def flow(s, steps, y=1.45, size=14):
    n = len(steps); gap = 0.3; bw = (12.1 - gap * (n - 1)) / n
    for i, (a, b) in enumerate(steps):
        x = 0.6 + i * (bw + gap)
        r = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(bw), Inches(1.05))
        r.fill.solid(); r.fill.fore_color.rgb = PALE; r.line.color.rgb = NAVY
        tf = r.text_frame; tf.word_wrap = True; tf.text = a
        tf.paragraphs[0].font.size, tf.paragraphs[0].font.bold = Pt(size), True
        tf.paragraphs[0].font.color.rgb = NAVY; tf.paragraphs[0].alignment = PP_ALIGN.CENTER
        p = tf.add_paragraph(); p.text = b; p.font.size = Pt(11); p.font.color.rgb = GREY; p.alignment = PP_ALIGN.CENTER
        if i < n - 1:
            ar = s.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Inches(x + bw + 0.03), Inches(y + 0.4), Inches(gap - 0.06), Inches(0.25))
            ar.fill.solid(); ar.fill.fore_color.rgb = NAVY; ar.line.fill.background()


def main(out: Path) -> None:
    meta = json.loads((RES / "meta.json").read_text())
    sm = pd.read_csv(RES / "summary.csv")
    mc = meta["models"]
    pol = meta["policy"]

    # 1 Title
    s = prs.slides.add_slide(BLANK)
    band = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, W, Inches(1.0))
    band.fill.solid(); band.fill.fore_color.rgb = NAVY; band.line.fill.background()
    text(s, Inches(0.6), Inches(0.25), Inches(6), Inches(0.6), "Dayananda Sagar University", 22, True, WHITE)
    text(s, Inches(6.3), Inches(0.25), Inches(6.4), Inches(0.6), "Department of Computer Science & Engineering", 20, False, WHITE, PP_ALIGN.RIGHT)
    text(s, Inches(0.6), Inches(1.5), Inches(12.1), Inches(0.6), "Edge AI - Course Project", 26, True, GREY, PP_ALIGN.CENTER)
    text(s, Inches(1.0), Inches(2.4), Inches(11.3), Inches(1.0), "EdgeQuant", 44, True, NAVY, PP_ALIGN.CENTER)
    text(s, Inches(1.0), Inches(3.3), Inches(11.3), Inches(1.2), "Adaptive and Resource-Aware Edge Intelligence for Quantitative Research and Financial Decision Support", 24, False, NAVY, PP_ALIGN.CENTER)
    st = text(s, Inches(6.6), Inches(5.0), Inches(5.9), Inches(2.0), "Presented by:", 22, True, NAVY, PP_ALIGN.RIGHT)
    for line in ["Swapnil Kashinath Kodliwadmath", "USN: ENG23CS0665", "CSE, 7th Semester, Section J"]:
        p = st.text_frame.add_paragraph(); p.text = line; p.font.size = Pt(22); p.font.name = "Calibri"; p.alignment = PP_ALIGN.RIGHT
    g = text(s, Inches(0.8), Inches(5.0), Inches(5.5), Inches(1.5), "Course Instructor:", 22, True, NAVY)
    p = g.text_frame.add_paragraph(); p.text = "Prof. Abhishek Kumar Pandey"; p.font.size = Pt(22)

    # 2 Problem
    s = base("The Problem")
    bullets(s, [
        "Market analytics (spotting the market's current 'mood' and unusual activity) usually runs on a central server.",
        "Sending every data point to a server costs |latency, bandwidth and power, and it stops working when the network drops.",
        "Running everything on a small device instead means |weaker models and limited CPU and memory.",
        "Most systems pick one fixed model and one fixed location, |whatever the conditions.",
        "Question: |can the device decide for itself, per input, which model to run and whether to ask the server?",
    ])

    # 3 Edge vs central
    s = base("Edge AI in This Project")
    table(s, [["", "Edge (device)", "Central (server)"],
              ["Where", "Phone / laptop near the data", "Research server (QRP platform)"],
              ["Models", "Small neural network, FP32 or INT8", "300-tree random forest, anomaly model"],
              ["Strength", "Fast, private, works offline", "More accurate on hard inputs"],
              ["Cost", "Limited CPU, memory, battery", "Network delay, data transfer, needs connectivity"]],
          [2.4, 4.85, 4.85], size=17)
    text(s, Inches(0.6), Inches(4.2), Inches(12.1), Inches(2.4),
         "FP32 = 32-bit floating-point weights (full precision). INT8 = weights stored as 8-bit integers (quantization): about 4x smaller, usually faster, slightly less precise.", 16, color=GREY)

    # 4 Objectives / RQ
    s = base("Research Question and Objectives")
    text(s, Inches(0.6), Inches(1.35), Inches(12.1), Inches(1.0),
         "Can adaptive, resource-aware edge inference cut computation and communication while keeping market-regime classification quality acceptable?", 20, True, NAVY)
    bullets(s, [
        "Classify the next-10-day market regime (stable, high volatility, trend up, trend down, sideways) on the device.",
        "Detect unusual market activity with a cheap screen plus an Isolation Forest model.",
        "Build an adaptive router that picks FP32 / INT8 / central model per input, using confidence, CPU, memory and network state.",
        "Compare four architectures on identical data: centralized, edge-only, fixed hybrid, adaptive.",
        "Keep real measurements and simulated conditions clearly separate.",
    ], y=2.4, h=4.4, size=18, numbered=True)

    # 5 Related work
    s = base("Related Work")
    table(s, [["Work", "Idea", "Used here"],
              ["Jacob et al., CVPR 2018", "Integer-only (INT8) quantized inference", "INT8 edge model"],
              ["Teerapittayanon et al., BranchyNet, ICPR 2016", "Exit early when the model is already confident", "Confidence threshold"],
              ["Kang et al., Neurosurgeon, ASPLOS 2017", "Split work between mobile device and cloud", "Edge / central split"],
              ["Shi et al., IEEE IoT Journal 2016", "Edge computing: vision and challenges", "Motivation"],
              ["Liu, Ting & Zhou, ICDM 2008", "Isolation Forest anomaly detection", "Anomaly model"],
              ["Hamilton, Econometrica 1989", "Markets switch between regimes", "Regime idea"],
              ["Lopez de Prado, 2018 (book)", "Purged time-series splits avoid leakage", "Data splitting"]],
          [4.4, 4.9, 2.8], size=14)

    # 6 Architecture
    s = base("System Architecture")
    flow(s, [("Market data", "5 ETFs, 2007-2025"), ("Features", "14, past data only"), ("Edge router", "picks model per input"),
             ("Edge models", "FP32 / INT8 network"), ("Central server", "random forest + anomaly"), ("Dashboard", "results and decisions")])
    bullets(s, [
        "Central research engine: |QRP (my final-year project) trains models and keeps the audit record.",
        "Edge runtime: |ONNX Runtime only, no training libraries on the device.",
        "Offline queue: |when the network is down, results are kept locally and synced later.",
        "Everything exported as ONNX: |the same model files run on laptop and Android.",
    ], y=2.9, h=3.8, size=18)

    # 7 Data and labels
    rows = meta["data"]["rows"]
    s = base("Data, Features and Labels")
    bullets(s, [
        f"Data: |daily prices for {', '.join(meta['data']['tickers'])} from Yahoo Finance.",
        f"Split by time: |train up to {meta['data']['train_end'][:4]} ({rows['train']} rows), validation to {meta['data']['val_end'][:4]} ({rows['val']}), test 2021-2025 ({rows['test']}).",
        "Features (14): |returns, volatility, momentum, moving-average gaps, RSI, MACD, Bollinger %B, volume z-score, drawdown, range. Each uses only past data (tested).",
        f"Label: |regime of the next {meta['data']['horizon_days']} days. Thresholds fitted on training data only.",
        f"No leakage: |the last {meta['data']['horizon_days']} + {meta['data']['embargo_days']} days before each split boundary are removed, so no label peeks into the test period.",
    ], size=18)

    # 8 Models
    s = base("Models (test set, real measurements)")
    tab = [["Model", "Accuracy", "Macro-F1", "Size (KB)", "Latency p50 (ms)"]]
    for k, n in [("majority_baseline", "Majority baseline (always most common regime)"), ("edge_fp32", "Edge FP32 neural network"),
                 ("edge_int8", "Edge INT8 neural network"), ("central_rf", "Central random forest (300 trees)")]:
        x = mc[k]
        tab.append([n, f"{x['accuracy']:.3f}", f"{x['macro_f1']:.3f}", f"{x['size_kb']:.1f}" if "size_kb" in x else "-",
                    f"{x['p50_ms']:.3f}" if "p50_ms" in x else "-"])
    table(s, tab, [5.3, 1.6, 1.6, 1.6, 2.0], size=15)
    text(s, Inches(0.6), Inches(4.0), Inches(12.1), Inches(2.6),
         "Macro-F1 = F1 score averaged over the five regimes, so rare regimes count equally. Forecasting the next 10 days is hard, so the honest comparison is against the majority baseline, not against 100%. "
         f"ONNX FP32 output matches scikit-learn on {100 * mc['sklearn_vs_onnx_fp32_agreement']:.1f}% of test rows.", 15, color=GREY)

    # 9 Router
    s = base("Adaptive Router (Architecture D)")
    flow(s, [("Read state", "CPU, memory, last latency, network"), ("Pick edge model", "pressure -> INT8, else FP32"),
             ("Check confidence", f"below {pol['tau']:.2f}?"), ("Escalate or queue", "online -> server; offline -> keep + queue"),
             ("Anomaly screen", "cheap z-score; model only if tripped")], size=13)
    bullets(s, [
        f"Confidence threshold {pol['tau']:.2f} |chosen on validation data (2018-2020) and frozen before testing.",
        f"Pressure = |CPU above {pol['cpu_high']:.0f}%, available memory below {pol['mem_low_mb']:.0f} MB, or last edge call slower than {pol['latency_budget_ms']:.2f} ms.",
        "Every decision is logged with its reason, |so the dashboard can show why each model was chosen.",
    ], y=2.9, h=3.8, size=18)

    # 10 Setup
    s = base("Experiment Setup")
    m = meta["machine"]
    table(s, [["Measured (real)", "Simulated (labelled)"],
              ["ONNX Runtime inference time", "Network round trip: 60 ms median with jitter"],
              ["CPU stress: background load on all cores", "Outage: link down 50 of every 200 steps"],
              ["Peak memory, model size, accuracy, F1", "Memory pressure: 256 MB available"]], [6.05, 6.05], size=16)
    bullets(s, [
        f"Hardware: |laptop, {m['logical_cpus']} CPU threads, {m['ram_gb']:.0f} GB RAM, Python {m['python']}, ONNX Runtime on CPU.",
        f"4 architectures x 4 conditions x {meta['repeats']} repeats, |same test data every time.",
        "Real device: |the edge model also ran on an Android phone (Chrome, ONNX Runtime Web) with the laptop as the server over Wi-Fi.",
    ], y=3.5, h=3.2, size=17)

    # 11-12 Results
    def res_slide(cond, title):
        s = base(title)
        d = sm[(sm["condition"] == cond) & sm["arch"].isin(list(ARCH))].sort_values("arch")
        tab = [["Architecture", "Macro-F1", "Coverage", "Latency p50 / mean (ms)", "Data sent (KB)", "Sent to server", "INT8 used", "Anomalies flagged"]]
        hl = None
        for i, (_, r) in enumerate(d.iterrows(), start=1):
            if r["arch"] == "D_adaptive":
                hl = i
            tab.append([ARCH[r["arch"]], f"{r['macro_f1_covered_mean']:.3f}", f"{100 * r['coverage_mean']:.1f}%",
                        f"{r['latency_p50_ms_mean']:.2f} / {r['latency_mean_ms_mean']:.2f}", f"{r['kb_sent_mean']:.0f}",
                        f"{100 * r['central_share_mean']:.1f}%", f"{100 * r['int8_share_mean']:.1f}%", f"{r['anomaly_flags_mean']:.0f}"])
        table(s, tab, [2.8, 1.1, 1.1, 2.0, 1.3, 1.3, 1.1, 1.4], size=13, hl=hl)
        text(s, Inches(0.6), Inches(4.1), Inches(12.1), Inches(1.2),
             "Coverage = share of inputs that got a result. Latency = measured compute + simulated network; D's latency includes the cost of its own resource monitoring. "
             + ("Single run." if meta["repeats"] == 1 else f"Average of {meta['repeats']} runs."), 13, color=GREY)
        return s

    for cond, title in [("normal", "Results: Normal Conditions"), ("network_outage", "Results: Network Outage"),
                        ("cpu_stress", "Results: CPU Stress (real load)"), ("mem_constrained", "Results: Memory Constrained (simulated)")]:
        res_slide(cond, title)

    # Key findings (computed, including the unflattering ones)
    def g(cond, arch, col):
        return float(sm[(sm["condition"] == cond) & (sm["arch"] == arch)][col].iloc[0])

    e32, e8, rf, mb = mc["edge_fp32"], mc["edge_int8"], mc["central_rf"], mc["majority_baseline"]
    s = base("Key Findings")
    bullets(s, [
        f"The small edge model ({e32['size_kb']:.1f} KB) got almost the same macro-F1 as the big central model ({rf['size_kb'] / 1024:.1f} MB): {e32['macro_f1']:.3f} vs {rf['macro_f1']:.3f}.",
        f"Predicting the next 10 days is hard. Accuracy is {e32['accuracy']:.2f}, only a little above always guessing the most common regime ({mb['accuracy']:.2f}).",
        f"Since the central model was not much better, the router sent only {100 * g('normal', 'D_adaptive', 'escalation_rate_mean'):.1f}% of inputs to the server.",
        f"Adaptive sent {g('normal', 'D_adaptive', 'kb_sent_mean'):.0f} KB of data, centralized sent {g('normal', 'A_centralized', 'kb_sent_mean'):.0f} KB.",
        f"When the network was down, centralized gave results for only {100 * g('network_outage', 'A_centralized', 'coverage_mean'):.0f}% of inputs. Edge and adaptive kept working (100%).",
        f"Downside: adaptive only runs the anomaly model sometimes, so it flagged {g('normal', 'D_adaptive', 'anomaly_flags_mean'):.0f} anomalies instead of {g('normal', 'B_edge_only', 'anomaly_flags_mean'):.0f}.",
        f"INT8 did not help much here: the model is already tiny ({e32['size_kb']:.1f} KB to {e8['size_kb']:.1f} KB), and it was not faster on the laptop.",
    ], size=17)

    # Downstream
    s = base("Does the Architecture Change a Financial Result?")
    d = sm[(sm["condition"] == "normal") & sm["arch"].isin(list(ARCH))].sort_values("arch")
    tab = [["Predictions from", "Total return", "Sharpe ratio", "Max drawdown"]]
    for _, r in d.iterrows():
        tab.append([ARCH[r["arch"]], f"{100 * r['strat_total_return_mean']:.1f}%", f"{r['strat_sharpe_mean']:.2f}", f"{100 * r['strat_max_drawdown_mean']:.1f}%"])
    bh = meta["buy_and_hold"]
    tab.append(["Buy and hold (no model)", f"{100 * bh['total_return']:.1f}%", f"{bh['sharpe']:.2f}", f"{100 * bh['max_drawdown']:.1f}%"])
    table(s, tab, [4.6, 2.5, 2.5, 2.5], size=16)
    text(s, Inches(0.6), Inches(4.4), Inches(12.1), Inches(2.0),
         "Simple long-only filter: stay invested unless high volatility or a down-trend is predicted; 0.05% cost per switch. Test period 2021-2025. This checks whether the architecture changes a downstream result. It is not a claim that the strategy is profitable.", 15, color=GREY)

    # Ablation (only when the run included it)
    if "D_no_gate" in set(sm["arch"]):
        s = base("Which Router Rule Matters? (Ablation)")
        names = {"D_adaptive": "D. Adaptive (all rules)", "D_no_gate": "Without anomaly gate",
                 "D_no_int8": "Without INT8 switch", "D_no_escalation": "Without escalation"}
        d = sm[sm["condition"] == "normal"].set_index("arch")
        tab = [["Version", "Macro-F1", "Latency mean (ms)", "Anomaly model runs", "Anomalies flagged"]]
        for k, n in names.items():
            r = d.loc[k]
            tab.append([n, f"{r['macro_f1_covered_mean']:.3f}", f"{r['latency_mean_ms_mean']:.2f}",
                        f"{100 * r['anomaly_run_share_mean']:.0f}%", f"{r['anomaly_flags_mean']:.0f}"])
        table(s, tab, [3.6, 1.8, 2.4, 2.3, 2.0], size=16, hl=1)
        bullets(s, [
            "Turning off the anomaly gate makes the router as slow as edge-only, so almost all of the speed-up comes from that one rule.",
            "Turning off INT8 or escalation changes almost nothing on this laptop and data.",
            "The gate's cost: it misses some anomalies that the always-on model would catch.",
        ], y=3.9, h=2.8, size=17)

    # Android phone
    dev_csv = ROOT / "results_phone" / "summary.csv"
    if dev_csv.exists():
        dv = pd.read_csv(dev_csv)
        ph = dv[dv["device"] == "Android phone"].set_index("run")
        lb = dv[dv["device"] == "Laptop browser"].set_index("run")
        s = base("Results: Real Android Phone")
        tab = [["Configuration", "Phone (ms / inference)", "Laptop browser (ms / inference)", "Macro-F1"]]
        for k, n in [("edge_fp32", "Edge FP32"), ("edge_int8", "Edge INT8"), ("D_adaptive", "D. Adaptive (real escalation)"),
                     ("A_centralized", "A. Centralized (real Wi-Fi round trip)")]:
            tab.append([n, f"{ph.loc[k, 'per_row_ms_mean']:.3f}", f"{lb.loc[k, 'per_row_ms_mean']:.3f}", f"{ph.loc[k, 'macro_f1_mean']:.3f}"])
        table(s, tab, [4.6, 2.5, 3.0, 2.0], size=16)
        ratio = ph.loc["A_centralized", "per_row_ms_mean"] / ph.loc["edge_fp32", "per_row_ms_mean"]
        bullets(s, [
            "Phone: vivo I2217 (Snapdragon 8+ Gen 1, Android 16), model running in Chrome with ONNX Runtime Web.",
            f"Answering on the phone was about {ratio:.0f}x faster than asking the laptop server over Wi-Fi.",
            "INT8 was not faster on the phone either. The phone gave exactly the same predictions as the laptop.",
            "Centralized macro-F1 is on every 10th row only, so it differs a little.",
        ], y=3.6, h=3.0, size=16)

    fig = ROOT / "paper" / "figures" / "latency.png"
    if fig.exists():
        s = base("Latency at a Glance")
        s.shapes.add_picture(str(fig), Inches(0.6), Inches(1.4), width=Inches(12.1))
        text(s, Inches(0.6), Inches(6.35), Inches(12.1), Inches(0.5),
             "Log scale. Left: laptop replay (centralized includes simulated network delay). Right: real phone and laptop browser.", 13, color=GREY)

    # Demo
    s = base("Demo")
    bullets(s, [
        "Edge Intelligence dashboard built from the real result files.",
        "Architecture comparison under each condition, with latency and data-sent charts.",
        "Live replay of the adaptive router: |which model ran for each input, its confidence, the network state, and the reason.",
        "Model card: |FP32 vs INT8 vs central random forest.",
    ])

    # Limitations / next
    s = base("Limitations and Next Steps")
    bullets(s, [
        "On the laptop, network delay, outages and memory pressure are simulated; |CPU load is real. The phone run used real Wi-Fi.",
        "On the phone, |the browser cannot read CPU or memory, so the router used only its latency rule, and the anomaly model did not run.",
        "Regimes are approximations from past prices, |not objective market states. Forecast accuracy is only a little above the baseline.",
        "Models were trained once with a fixed seed; |repeated runs measure timing noise, not training noise.",
        "Energy per inference was not measured, |because there was no reliable power meter.",
        "Next: |a stronger central model, energy measurement on the phone, a learned anomaly gate.",
    ])

    # References
    s = base("References")
    bullets(s, [
        'B. Jacob et al., "Quantization and Training of Neural Networks for Efficient Integer-Arithmetic-Only Inference," in Proc. IEEE CVPR, 2018.',
        'S. Teerapittayanon, B. McDanel and H. T. Kung, "BranchyNet: Fast Inference via Early Exiting from Deep Neural Networks," in Proc. ICPR, 2016.',
        'Y. Kang et al., "Neurosurgeon: Collaborative Intelligence Between the Cloud and Mobile Edge," in Proc. ASPLOS, 2017.',
        'W. Shi, J. Cao, Q. Zhang, Y. Li and L. Xu, "Edge Computing: Vision and Challenges," IEEE Internet of Things Journal, vol. 3, no. 5, 2016.',
        'F. T. Liu, K. M. Ting and Z.-H. Zhou, "Isolation Forest," in Proc. IEEE ICDM, 2008.',
        'J. D. Hamilton, "A New Approach to the Economic Analysis of Nonstationary Time Series and the Business Cycle," Econometrica, vol. 57, no. 2, 1989.',
        "M. Lopez de Prado, Advances in Financial Machine Learning. Wiley, 2018.",
    ], size=14, numbered=True)

    # Thanks
    s = prs.slides.add_slide(BLANK)
    text(s, 0, Inches(2.7), W, Inches(1.0), "Thank You", 54, True, NAVY, PP_ALIGN.CENTER)
    text(s, 0, Inches(3.8), W, Inches(0.6), "Questions?", 26, False, GREY, PP_ALIGN.CENTER)
    cp = prs.core_properties
    cp.author = cp.last_modified_by = "Swapnil Kashinath Kodliwadmath"
    cp.title, cp.subject, cp.comments, cp.keywords = "EdgeQuant", "EdgeAI Project", "", ""
    prs.save(out)
    print("saved", out, len(prs.slides), "slides")


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else RES / "EdgeQuant_Review.pptx")
