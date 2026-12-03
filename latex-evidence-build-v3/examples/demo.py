#!/usr/bin/env python3
"""Generate labeled development fixtures; run real mechanical positive/negative controls.

No official cases/answers. Outputs must be outside the submitted Skill directory.
"""
import argparse
import json
from pathlib import Path
import shutil
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from texcheck import scan, diagnose, build, dump, mask, sha, compare
from delivery import finalize, prepare, changes, evidence_check, contract_schema

TEX = r'''\documentclass{article}
\usepackage{amsmath,booktabs}
\listfiles
\title{Synthetic diffusion fixture}
\author{Development example}
\date{}
\begin{document}
\maketitle
\section{Model}\label{sec:model}
This generated example uses $D=0.25$ and $t=2.0$; it is not a reported experiment.
\input{sections/equation}
Equation~\eqref{eq:diffusion} defines the illustrative model.

\begin{table}[ht]
\centering
\caption{Generated values only}\label{tab:values}
\begin{tabular}{lrr}\toprule
Quantity & Reference & Repaired \\
\midrule
Coefficient & 0.25 & 0.25 \\
Time & 2.0 & 2.0 \\
\bottomrule\end{tabular}
\end{table}

Table~\ref{tab:values} preserves the illustrative values.
The source is the supplied development record~\cite{fixture}.
\bibliographystyle{plain}
\bibliography{refs}
\end{document}
'''
EQ = r'''\begin{equation}\label{eq:diffusion}
u(x,t)=\frac{1}{\sqrt{4\pi D t}}\exp\left(-\frac{x^2}{4Dt}\right).
\end{equation}
'''
BIB = '''@misc{fixture,
  author = {Development Example},
  title = {Synthetic diffusion fixture: generated example only},
  year = {2026},
  note = {Not a scientific publication}
}
'''


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--engine', choices=['pdflatex', 'xelatex', 'lualatex', 'tectonic'])
    p.add_argument('--offline', action='store_true')
    p.add_argument('--bundle')
    a = p.parse_args()
    out = a.out.resolve(); out.mkdir(parents=True, exist_ok=True)
    if ROOT == out or ROOT in out.parents:
        raise ValueError('Development outputs must be outside the Skill.')
    tests = []
    def check(name, passed, detail=None):
        tests.append({'name': name, 'passed': bool(passed), 'detail': detail})
        print(('PASS ' if passed else 'FAIL ') + name, flush=True)
        dump(out / 'verification.json', {'official_benchmark': False, 'tests': tests})
    project = out / 'reference-source'
    (project / 'sections').mkdir(parents=True, exist_ok=True)
    (project / 'main.tex').write_text(TEX, encoding='utf-8')
    (project / 'sections/equation.tex').write_text(EQ, encoding='utf-8')
    (project / 'refs.bib').write_text(BIB, encoding='utf-8')
    (project / 'facts.txt').write_text('Generated coefficient D=0.25; time t=2.0.\nNo experimental or paper-derived claim.\n', encoding='utf-8')
    original = scan(project)
    check('literal include graph and unique root', original['main'] == 'main.tex' and len(original['reachable_tex']) == 2)
    check('cross-file equation target and bibliography resolve', not original['issues'])
    check('scientific number candidates retain 0.25 and 2.0', {'0.25', '2.0'} <= {x['value'] for x in original['number_candidates']})
    check('identical scientific block identity preserved', compare(project, project)['literal_scientific_blocks_equal'])
    altered = out / 'altered-source'; shutil.copytree(project, altered, dirs_exist_ok=True)
    (altered / 'main.tex').write_text(TEX.replace('0.25', '0.35'), encoding='utf-8')
    delta = compare(project, altered)
    check('unintended table and coefficient mutation exposed', delta['number_candidates_removed'].get('0.25') == 3 and delta['number_candidates_added'].get('0.35') == 3 and not delta['literal_scientific_blocks_equal'])
    check('comment masking preserves escaped percent', mask('a\\%b % hidden\nc\\\\% hidden') == 'a\\%b \nc\\\\')
    check('verbatim fake references excluded', 'fake' not in mask('\\begin{verbatim}\\ref{fake}\\end{verbatim}'))
    broken = out / 'broken-source'; shutil.copytree(project, broken, dirs_exist_ok=True)
    (broken / 'main.tex').write_text(TEX.replace('\\cite{fixture}', '\\cite{missing}').replace('\\label{tab:values}', '\\label{eq:diffusion}'), encoding='utf-8')
    bad = scan(broken)
    check('duplicate labels and missing citation detected', {'duplicate_label', 'undefined_label_candidate', 'undefined_citation_candidate'} <= {x['kind'] for x in bad['issues']})
    (broken / 'unused.bib').write_text('@misc{missing,title={Unrelated record}}', encoding='utf-8')
    check('undeclared bibliography cannot conceal missing cite', any(x['kind'] == 'undefined_citation_candidate' for x in scan(broken)['issues']))
    (broken / 'extra.tex').write_text('\\documentclass{article}', encoding='utf-8')
    check('ambiguous main requires explicit choice', scan(broken)['main'] is None)
    (broken / 'extra.tex').unlink()
    (broken / 'sections/equation.tex').unlink()
    check('missing include path reported', any(x['kind'] == 'missing_or_dynamic_input' for x in scan(broken)['issues']))
    log = "./sections/model.tex:17: Undefined control sequence.\nl.17 \\badcmd\n! Emergency stop.\nLaTeX Warning: Reference `eq:no' on page 1 undefined on input line 23.\nOverfull \\hbox (12.0pt too wide) in paragraph at lines 24--25\nMissing character: There is no 中 in font cmr10!\n"
    d = diagnose(log)
    check('diagnosis retains root file and line', d['first_root_candidate']['file'] == './sections/model.tex' and d['first_root_candidate']['line'] == 17)
    check('diagnosis distinguishes cascade and layout/glyph/reference', {'cascade_stop', 'layout', 'missing_glyph', 'unresolved_reference'} <= {x['category'] for x in d['diagnostics']})
    check('missing template diagnosed', diagnose("! LaTeX Error: File `required.cls' not found.")['first_root_candidate']['category'] == 'missing_dependency')
    ev = [{'file': str(project / 'facts.txt'), 'line_start': 1, 'line_end': 1, 'quote': 'D=0.25; time t=2.0.'}]
    check('exact source quote at real line accepted', evidence_check(ev)[0]['passed'])
    evbad = [{**ev[0], 'quote': 'D=0.35'}]
    check('changed measurement quote rejected', not evidence_check(evbad)[0]['passed'])
    check('wrong source line rejected', not evidence_check([{**ev[0], 'line_start': 2, 'line_end': 2}])[0]['passed'])
    case = out / 'case.json'
    schema = {'type': 'object', 'properties': {'case_id': {'const': 'generated-demo'}, 'status': {'enum': ['partial', 'success']}, 'manuscript': {'type': 'object', 'properties': {'artifact_path': {'type': 'string'}}, 'required': ['artifact_path'], 'additionalProperties': False}}, 'required': ['case_id', 'status', 'manuscript'], 'additionalProperties': False}
    dump(case, {'case_id': 'generated-demo', 'output_contract': schema})
    deliver = out / 'delivery'; prepare(case, project, deliver)
    check('early partial result saved', json.loads((deliver / 'result.json').read_text())['status'] == 'partial')
    (deliver / 'main.tex').write_text(TEX, encoding='utf-8')
    values = out / 'values.json'
    value = {'case_id': 'generated-demo', 'status': 'partial', 'manuscript': {'artifact_path': 'main.tex'}}
    dump(values, value); dump(out / 'evidence.json', ev)
    check('exact schema and real artifact accepted', finalize(case, values, deliver, evidence_path=out / 'evidence.json')['passed'])
    dump(values, {**value, 'invented_extra': 2})
    check('forbidden extra contract key rejected', not finalize(case, values, deliver)['passed'])
    dump(values, {**value, 'case_id': 'wrong'})
    check('wrong original case_id rejected', not finalize(case, values, deliver)['passed'])
    dump(values, {**value, 'manuscript': {'artifact_path': '../case.json'}})
    check('artifact outside deliverable rejected', not finalize(case, values, deliver)['passed'])
    dump(values, {**value, 'manuscript': 'not-an-object'})
    check('wrong field type rejected', not finalize(case, values, deliver)['passed'])
    dump(values, {**value, 'status': 'success'})
    check('unbuilt success claim rejected', not finalize(case, values, deliver)['passed'])
    check('field descriptor contracts retain structure', contract_schema([{'name': 'table', 'type': 'array'}])['properties']['table']['type'] == 'array')
    engine = a.engine or next((n for n in ['pdflatex', 'xelatex', 'lualatex', 'tectonic'] if shutil.which(n)), None)
    builds = {}
    if engine:
        for name in ['reference', 'repaired']:
            source = project if name == 'reference' else out / 'repaired-source'
            if name == 'repaired':
                shutil.copytree(project, source, dirs_exist_ok=True)
                # Actual recorded repair: restore only the misspelled label and
                # citation from the supplied generated source; numbers unchanged.
                (source / 'main.tex').write_text(TEX.replace('\\ref{tab:values}', '\\ref{tab:typo}').replace('\\cite{fixture}', '\\cite{typo}'), encoding='utf-8')
                before = out / 'repair-before'; shutil.copytree(source, before, dirs_exist_ok=True)
                t = (source / 'main.tex').read_text(encoding='utf-8').replace('\\ref{tab:typo}', '\\ref{tab:values}').replace('\\cite{typo}', '\\cite{fixture}')
                (source / 'main.tex').write_text(t, encoding='utf-8')
                changes(before, source, out / 'actual-repair-diff.json')
            builds[name] = build(source, 'main.tex', engine, out / ('build-' + name), timeout=150, bundle=a.bundle, offline=a.offline)
            check('real ' + name + ' compilation and reference convergence', builds[name]['status'] == 'success', builds[name]['issues'])
        if all(v['status'] == 'success' for v in builds.values()):
            import pymupdf
            docs = [pymupdf.open(builds[n]['pdf']) for n in ['reference', 'repaired']]
            check('clean rebuild preserves actual PDF text and page count', len(docs[0]) == len(docs[1]) and [p.get_text() for p in docs[0]] == [p.get_text() for p in docs[1]])
            images = [d[0].get_pixmap(dpi=120, alpha=False) for d in docs]
            for i, im in enumerate(images):
                im.save(out / ('reference-preview.png' if i == 0 else 'repaired-preview.png'))
            check('reference/repaired actual rendered page pixels agree', images[0].samples == images[1].samples)
            for d in docs: d.close()
            b = builds['reference']
            dump(values, {**value, 'status': 'success'})
            check('actual converged build permits success', finalize(case, values, deliver, Path(b['out']) / 'build-report.json', out / 'evidence.json')['passed'])
            (project / 'facts.txt').write_text('Changed after build\n', encoding='utf-8')
            check('source mutation after build rejected', not finalize(case, values, deliver, Path(b['out']) / 'build-report.json')['passed'])
            (project / 'facts.txt').write_text('Generated coefficient D=0.25; time t=2.0.\nNo experimental or paper-derived claim.\n', encoding='utf-8')
        fault = out / 'compile-fault'; shutil.copytree(project, fault, dirs_exist_ok=True)
        (fault / 'main.tex').write_text(TEX.replace('\\maketitle', '\\maketitle\n\\UndefinedFixtureCommand'), encoding='utf-8')
        failed = build(fault, 'main.tex', engine, out / 'build-fault', timeout=90, bundle=a.bundle, offline=a.offline)
        check('actual undefined TeX command is diagnosed and cannot claim success', not failed['compile_success'] and failed['status'] != 'success' and any(x['category'] == 'undefined_command' for x in failed.get('diagnosis', {}).get('diagnostics', [])))
    missing = build(project, 'main.tex', 'deliberately-unavailable-tex-engine', out / 'build-no-compiler')
    check('missing compiler produces honest partial', missing['status'] == 'partial' and not missing['compile_success'])
    try:
        build(project, 'main.tex', engine or 'pdflatex', project / 'unsafe-build')
        check('build inside source project rejected', False)
    except ValueError:
        check('build inside source project rejected', True)
    summary = {'official_benchmark': False, 'engine': engine,
               'passed': sum(x['passed'] for x in tests), 'total': len(tests),
               'tests': tests, 'builds_executed': list(builds),
               'limitations': ['Generated development inputs only.', 'No official score or scientific accuracy/model quality estimate.', 'PNG creation does not imply visual inspection.']}
    dump(out / 'verification.json', summary)
    print(json.dumps({k: summary[k] for k in ['engine', 'passed', 'total']}, ensure_ascii=False))
    return 0 if all(x['passed'] for x in tests) else 1


if __name__ == '__main__':
    sys.exit(main())
