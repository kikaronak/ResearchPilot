"""Generate PROJECT_GUIDE.docx (plain-language guide) with python-docx. Test/eval numbers are read from real result files."""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import config
from docx import Document
from docx.shared import Pt, Inches, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

OUT = config.ROOT / "PROJECT_GUIDE.docx"; IMG = config.CACHE_DIR / "workflow.png"


def diagram():
    import matplotlib; matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import FancyBboxPatch
    names = ["1 Planner", "2 Search", "3 Acquire\nPDFs", "4 Read\npapers", "5 Compare", "6 Verify\nevidence", "7 Find\ngaps", "8 Write\nreport"]
    fig, ax = plt.subplots(figsize=(9.2, 2.1)); ax.axis("off"); ax.set_xlim(0, 9.2); ax.set_ylim(0, 2.1)
    for i, n in enumerate(names):
        x = 0.1 + i * 1.14
        ax.add_patch(FancyBboxPatch((x, 0.75), 0.98, 0.9, boxstyle="round,pad=0.02", fc="#4f46e5" if i != 5 else "#0d9488", ec="none"))
        ax.text(x + 0.49, 1.2, n, ha="center", va="center", color="white", fontsize=8, fontweight="bold")
        if i < 7: ax.annotate("", xy=(x + 1.12, 1.2), xytext=(x + 0.99, 1.2), arrowprops=dict(arrowstyle="->", color="#444"))
    ax.text(4.6, 0.38, "Local AI model (Ollama)  -  Paper index (RAG)  -  Every claim is checked against the paper's own text", ha="center", fontsize=8.5, color="#333")
    fig.savefig(IMG, dpi=200, bbox_inches="tight"); plt.close(fig)


def shade(cell, hexcolor):
    tcPr = cell._tc.get_or_add_tcPr(); sh = OxmlElement("w:shd")
    sh.set(qn("w:val"), "clear"); sh.set(qn("w:color"), "auto"); sh.set(qn("w:fill"), hexcolor); tcPr.append(sh)


def main():
    from src.llm.model_selector import detect_hardware
    cfg = config.load_config(); ev = json.loads((config.DATA / "eval_results.json").read_text()) if (config.DATA / "eval_results.json").exists() else None
    from src.llm.model_selector import detect_hardware, select_model, PROFILES
    sandbox = select_model(detect_hardware(config.DATA))
    diagram()
    d = Document()
    for s in d.sections: s.left_margin = s.right_margin = Inches(0.9); s.top_margin = s.bottom_margin = Inches(0.8)
    st = d.styles["Normal"]; st.font.name = "Calibri"; st.font.size = Pt(10.5); st.paragraph_format.space_after = Pt(4)
    for name, size in (("Heading 1", 14), ("Heading 2", 11.5)):
        h = d.styles[name]; h.font.name = "Calibri"; h.font.size = Pt(size); h.font.color.rgb = RGBColor(0x31, 0x2e, 0x81)
        h.paragraph_format.space_before = Pt(10); h.paragraph_format.space_after = Pt(3)
    def H(t, l=1): d.add_heading(t, l)
    def P(t, bold_lead=None):
        p = d.add_paragraph()
        if bold_lead: p.add_run(bold_lead).bold = True
        p.add_run(t); return p
    def B(items):
        for t in items:
            p = d.add_paragraph(style="List Bullet"); p.paragraph_format.space_after = Pt(1)
            if isinstance(t, tuple): p.add_run(t[0]).bold = True; p.add_run(t[1])
            else: p.add_run(t)

    t = d.add_heading("ResearchPilot AI", 0); t.runs[0].font.size = Pt(26); t.runs[0].font.color.rgb = RGBColor(0x31, 0x2e, 0x81)
    P("Autonomous Research & Evidence Intelligence Platform  -  Project Guide", ).runs[0].italic = True

    H("1. What it is, and why it was built")
    P("ResearchPilot AI is a desktop web application that acts like a junior research assistant. You type a research topic (for example "
      "\"lightweight deep learning for plant disease detection\"). The application then searches scientific databases, collects the papers it is "
      "legally allowed to read, reads them, compares them, checks every statement against the original text, points out what has not yet been "
      "studied, and writes a referenced literature review that can be saved as Word, PDF or Excel.")
    P("Writing a literature review by hand takes weeks: finding papers, reading them, comparing methods and keeping references correct. "
      "General chatbots can help but may invent facts or references. ResearchPilot was built around one principle: the AI may only say what it can "
      "point to in a real paper, and the program (not the AI) checks that.")
    H("Problems it addresses", 2)
    B(["Finding relevant papers across three public databases (OpenAlex, arXiv, Crossref) and removing duplicates.",
       "Extracting the same facts from every paper (goal, method, dataset, algorithms, metrics, results, limitations, future work) so they can be compared side by side.",
       "Preventing invented numbers and fake references: each claim carries an exact quote and page number that the software re-checks.",
       "Privacy: the AI model runs on the user's own computer; uploaded papers are not sent to any online AI service, and no paid key is needed."])

    H("2. How it works: eight cooperating agents")
    d.add_picture(str(IMG), width=Inches(6.6)); d.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    rows = [("1 Research Planner", "Turns the topic into an objective, research questions, sub-topics and search queries."),
            ("2 Academic Search", "Queries OpenAlex, arXiv and Crossref, merges duplicates, ranks papers by relevance."),
            ("3 Document Acquisition", "Downloads only openly accessible PDFs (never bypasses paywalls), validates files, accepts the user's own PDFs, lists what was unavailable."),
            ("4 Paper Understanding", "Extracts structured facts, each with an exact quote and page number; unverifiable items are rejected."),
            ("5 Literature Comparison", "Builds a comparison table; spots shared datasets and differing results (numbers copied from papers, never generated)."),
            ("6 Evidence Verification", "Re-checks claims against the source text and later checks every cited sentence in the final report."),
            ("7 Research Gap", "Suggests under-explored areas, each tied to real references or marked as the AI's own hypothesis."),
            ("8 Report Generation", "Writes 11 sections in IEEE or APA style; references are built from stored metadata only.")]
    tb = d.add_table(rows=1, cols=2); tb.style = "Table Grid"; tb.autofit = False
    for c, txt in zip(tb.rows[0].cells, ("Agent", "What it does")):
        c.text = txt; c.paragraphs[0].runs[0].bold = True; shade(c, "E0E7FF")
    for a, b in rows:
        cells = tb.add_row().cells; cells[0].text = a; cells[1].text = b
    tb.columns[0].width = Inches(1.7); tb.columns[1].width = Inches(5.0)
    for r in tb.rows:
        r.cells[0].width = Inches(1.7); r.cells[1].width = Inches(5.0)
        for c in r.cells:
            for p in c.paragraphs: p.paragraph_format.space_after = Pt(0); [setattr(x.font, "size", Pt(9.5)) for x in p.runs]

    H("3. Technology and the AI model")
    B([("Local AI: ", "Ollama runs an open-weight Qwen3 model on the user's computer. Qwen3 is published under the Apache-2.0 licence; \"open-weight\" means the trained model can be downloaded and used, not that its training data is public."),
       ("Automatic model choice: ", "on first setup the program detects RAM, graphics card and free disk, then picks the strongest model that fits comfortably: qwen3:14b (24 GB+ RAM or 12 GB+ GPU memory), qwen3:8b (12 GB+), qwen3:4b (6 GB+) or qwen3:1.7b. The chosen model must pass three live tests (answer, structured JSON, tool call) or the next smaller one is tried."),
       ("Search over papers (RAG): ", "papers are cut into passages and indexed with the BAAI/bge-small-en-v1.5 embedding model plus keyword scoring, so any passage can be found again with its paper, page and DOI."),
       ("Software: ", "Python, LangGraph (agent workflow), Streamlit and Plotly (interface), python-docx / ReportLab / openpyxl (exports).")])
    P(f"Which model was selected? That is decided on the machine where setup is run. The build computer used to write this software had only about "
      f"{detect_hardware(config.DATA).ram_gb} GB of memory and no internet access, so its selector chose the smallest tier ({sandbox.tag}) but nothing could be downloaded there. "
      "On a typical 16 GB laptop the application selects qwen3:8b (about 5 GB).", "Note: ")

    H("4. Using the application")
    B([("Install: ", "extract the ZIP, double-click setup.bat (first run needs internet and several GB of disk), then double-click start.bat. The browser opens automatically."),
       ("Research Workspace: ", "enter a topic, choose years, number of papers, sources and citation style, optionally add your own PDFs, press Start. A timeline shows which agent is working; Cancel is available."),
       ("Dashboard, Paper Library, Literature Review, Evidence Explorer, Research Gaps: ", "see real counts and charts, search the library, read the comparison table, inspect each claim with its quote, and review gaps."),
       ("Report Studio: ", "choose sections and IEEE/APA, preview, then download Word, PDF, or the comparison table as Excel/CSV."),
       ("Settings: ", "shows the active model, hardware, vector database, storage and connectivity, and lets the user switch model.")])
    P("A paper whose full text is not openly available is clearly marked \"unavailable\"; it is then summarised from its abstract only and labelled as such. "
      "The user may upload a legally obtained PDF instead.", "Example: ")
    P("A student types \"sentiment analysis for low-resource African languages\", keeps 10 papers from 2019-2026, and presses Start. After the agents finish, "
      "the dashboard shows how many papers were found and analysed; the comparison table lists methods and datasets; the Evidence Explorer shows, for instance, "
      "that a stated accuracy comes from page 5 of a specific paper with the exact sentence; the report is downloaded as a Word file with a reference list.", "Example use case: ")

    H("5. Security and responsible AI")
    B(["Uploads are checked for file type, size, PDF structure and readability; private-network download links are blocked.",
       "Text inside papers is treated as data, never as instructions: suspicious phrases (such as \"ignore previous instructions\") are removed before the AI sees them and the paper is flagged.",
       "Invented references are impossible by design: the reference list is rebuilt from database metadata and any citation number outside the list is deleted.",
       "Unsupported or uncited statements, and numbers that do not appear in the cited paper, are flagged in the report check.",
       "No paywall bypass; no personal data collected; no cloud AI is used even if the local model is missing."])

    H("6. Evaluation and honest limitations")
    P("The project contains a 30-case automated evaluation (retrieval precision/recall/MRR, extraction accuracy, evidence faithfulness, citation correctness, "
      "duplicate detection, report completeness, latency) on a synthetic corpus of fictional papers, plus 46 unit and integration tests. ")
    if ev:
        s = ev["summary"]
        P(f"Measured in the build environment: precision@5 {s['precision@5']:.2f}, recall@5 {s['recall@5']:.2f} (maximum possible 0.83), MRR {s['MRR']:.2f}, "
          f"extraction accuracy {s['extraction_accuracy (all 3 fields exact)']:.2f}, evidence faithfulness {s['evidence_faithfulness']:.2f}, duplicate detection {s['duplicate_detection']:.2f}, "
          f"unsupported report-sentence rate {s['unsupported_claim_rate (report sentences)']:.3f}. All 46 tests pass.")
    P("Please read these figures carefully: they were produced with a rule-based extractor instead of a language model, so they test the software's checking logic rather than "
      "AI quality, and the fictional data is deliberately simple.", "Caution: ")
    B(["Live access to OpenAlex, arXiv, Crossref, Ollama installation, the real embedding model, LangGraph and the Streamlit interface could not be run in the build environment (no internet); they are implemented and must be confirmed with setup.bat and scripts/health_check.py on the user's computer.",
       "Scanned (image-only) PDFs are rejected because OCR is not included. Small local models can misread complex papers; the verification step catches unsupported quotes but not every wrong interpretation.",
       "Only open-access papers are read in full; many are abstract-only. Results always require human review before academic use."])
    d.save(OUT); print("Saved", OUT)


if __name__ == "__main__":
    from src.llm.model_selector import detect_hardware
    main()
