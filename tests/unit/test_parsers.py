from rvc_parsers import parse_bibtex, parse_latex_project, parse_markdown, parse_notebook
from rvc_parsers.documents import diff_notebooks

MAIN = r"""
\documentclass{article}
\usepackage{booktabs}
\newcommand{\method}{NormRL}
\newcommand{\acc}[1]{#1\%}
\title{Reward Normalization for Low-Resource QA}
\begin{document}
\maketitle
\begin{abstract}
We study reward normalization. % a comment with 99.9 that must be ignored
\end{abstract}
\input{sections/intro}
\section{Results}\label{sec:results}
\method{} reaches \acc{71.2} accuracy on Bengali (Table~\ref{tab:main}), outperforming the baseline by 4.2 points \citep{smith2020,doe2021}.
Escaped percent 50\% stays.
\begin{table}[t]
\centering
\caption{Main results on MLQA.}\label{tab:main}
\begin{tabular}{lcc}
\toprule
Method & Bengali & Hindi \\
\midrule
Baseline & 67.0 & 70.1 \\
\textbf{\method} & \textbf{71.2} & 70.4 \\
\bottomrule
\end{tabular}
\end{table}
\begin{figure}
\includegraphics[width=\linewidth]{figures/curve.pdf}
\caption{Training curve.}
\label{fig:curve}
\end{figure}
\begin{equation}\label{eq:loss}
L = -\sum_i r_i
\end{equation}
See Figure~\ref{fig:curve} and Section~\ref{sec:missing}.
\bibliography{refs}
\end{document}
"""

INTRO = r"""\section{Introduction}\label{sec:intro}
Multilingual QA is hard. We propose \method{}.
\subsection{Contributions}
\unknownmacro{kept text} works.
\input{../../etc/passwd}
"""


def files():
    return {"paper/main.tex": MAIN, "paper/sections/intro.tex": INTRO}


def test_latex_structure_and_source_maps():
    fs = files()
    doc = parse_latex_project("paper/main.tex", fs.get)
    assert doc.title == "Reward Normalization for Low-Resource QA"
    assert doc.files == ["paper/main.tex", "paper/sections/intro.tex"]
    assert [(s.number, s.title) for s in doc.sections] == [("1", "Introduction"), ("1.1", "Contributions"),
                                                           ("2", "Results")]
    assert doc.sections[0].file == "paper/sections/intro.tex" and doc.sections[0].line == 1
    assert doc.labels["tab:main"]["kind"] == "table"
    assert doc.labels["fig:curve"]["kind"] == "figure"
    assert doc.labels["eq:loss"]["kind"] == "equation"
    assert doc.labels["sec:results"]["kind"] == "section"
    assert {r["label"] for r in doc.refs} == {"tab:main", "fig:curve", "sec:missing"}
    assert doc.citations[0]["keys"] == ["smith2020", "doe2021"]
    assert doc.bibliography == ["paper/refs.bib"]
    assert "99.9" not in doc.abstract and doc.abstract.startswith("We study")
    assert any("outside project" in w for w in doc.warnings)
    assert doc.unknown_macros.get("unknownmacro") == 1


def test_latex_macro_expansion_and_sentences():
    doc = parse_latex_project("paper/main.tex", files().get)
    s = [x for x in doc.sentences if "Bengali" in x["text"]][0]
    assert "NormRL reaches 71.2% accuracy on Bengali" in s["text"]
    assert s["file"] == "paper/main.tex" and s["line"] == 14 and s["section"] == "2"
    assert "[tab:main]" in s["text"]


def test_latex_tables():
    doc = parse_latex_project("paper/main.tex", files().get)
    tab = [f for f in doc.floats if f.kind == "table"][0]
    assert tab.label == "tab:main" and tab.caption == "Main results on MLQA."
    assert tab.rows == [["Method", "Bengali", "Hindi"], ["Baseline", "67.0", "70.1"], ["NormRL", "71.2", "70.4"]]
    cell = [n for n in tab.numbers if n["row_label"] == "NormRL" and n["col_label"] == "Bengali"][0]
    assert cell["value"] == 71.2 and cell["decimals"] == 1
    fig = [f for f in doc.floats if f.kind == "figure"][0]
    assert fig.graphics == ["figures/curve.pdf"] and fig.label == "fig:curve"


def test_include_cycle_safe():
    fs = {"a.tex": "\\input{b}\n\\section{A}", "b.tex": "\\input{a}"}
    doc = parse_latex_project("a.tex", fs.get)
    assert any("cycle" in w for w in doc.warnings)


def test_bibtex():
    bib = parse_bibtex('@inproceedings{smith2020,\n title={Reward {Shaping}},\n year=2020,\n author="Smith, A."}\n')
    assert bib["smith2020"]["title"] == "Reward Shaping" and bib["smith2020"]["year"] == "2020"


def test_markdown():
    md = "# Paper\n\n## Results {#sec:res}\n\nWe get 71.2% on Bengali. It is good.\n\n| Method | bn |\n|---|---|\n| Ours | 71.2 |\n"
    doc = parse_markdown(md, "paper.md")
    assert [s.title for s in doc.sections] == ["Paper", "Results"]
    assert doc.sections[1].label == "sec:res"
    assert doc.sentences[0]["text"] == "We get 71.2% on Bengali." and doc.sentences[0]["line"] == 5
    assert doc.floats[0].rows == [["Method", "bn"], ["Ours", "71.2"]]


def test_notebook_parse_and_diff():
    import json

    nb1 = {"cells": [{"cell_type": "code", "source": ["print('acc')"], "outputs": [{"text": ["accuracy: 0.70\n"]}]}]}
    nb2 = {"cells": [{"cell_type": "code", "source": ["print('acc')"], "outputs": [{"text": ["accuracy: 0.74\n"]}]},
                     {"cell_type": "markdown", "source": "# new"}]}
    a, b = parse_notebook(json.dumps(nb1), "a.ipynb"), parse_notebook(json.dumps(nb2), "a.ipynb")
    d = diff_notebooks(a, b)
    assert d["metric_changes"]["accuracy"]["delta"] == 0.74 - 0.70
    assert d["output_changes"] == [0] and d["source_changes"][0]["op"] == "insert"
