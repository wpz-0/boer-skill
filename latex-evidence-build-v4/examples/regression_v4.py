#!/usr/bin/env python3
"""Behavioral regression controls for repaired delivery/build workflows.

Uses generated development inputs only. Real Tectonic checks and injected
bibliography-protocol controls are explicitly distinguished in the report.
"""
import argparse
import importlib.util
import json
from pathlib import Path
import shutil
import sys
from unittest.mock import patch
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import texcheck
import delivery
from project import unpack, prepare as prepare_project


TEX = r'''\documentclass{article}
\usepackage{amsmath}
\begin{document}
Generated nested-project control; not scientific evidence.
\input{../parts/model}
Equation~\eqref{eq:model} preserves the generated coefficient.
\end{document}
'''
MODEL = r'''\begin{equation}\label{eq:model}
y=0.25x^2.
\end{equation}
'''


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--baseline', type=Path)
    p.add_argument('--engine', default='tectonic')
    p.add_argument('--offline', action='store_true')
    p.add_argument('--cjk-font', help='An actually installed CJK font; omit to leave this optional control untested')
    a = p.parse_args()
    out = a.out.resolve(); out.mkdir(parents=True, exist_ok=True)
    if ROOT == out or ROOT in out.parents:
        raise ValueError('Keep development artifacts outside the submitted Skill.')
    tests = []
    def check(name, condition, mode='mechanical', detail=None):
        tests.append({'name': name, 'passed': bool(condition), 'mode': mode, 'detail': detail})
        texcheck.dump(out / 'verification.json', {'official_benchmark': False, 'tests': tests})
        print(('PASS ' if condition else 'FAIL ') + name, flush=True)
    source = out / 'nested-source'
    (source / 'paper').mkdir(parents=True, exist_ok=True)
    (source / 'parts').mkdir(exist_ok=True)
    (source / 'paper/main.tex').write_text(TEX, encoding='utf-8')
    (source / 'parts/model.tex').write_text(MODEL, encoding='utf-8')
    original_hash = texcheck.sha(source / 'paper/main.tex')
    first = texcheck.build(source, 'paper/main.tex', 'missing-control-engine', out / 'repeat-missing')
    second = texcheck.build(source, 'paper/main.tex', 'missing-control-engine', out / 'repeat-missing')
    check('same documented build command can be repeated', first['out'] != second['out'] and first['status'] == second['status'] == 'partial')
    check('prior failure report retained', (Path(first['out']) / 'build-report.json').is_file())
    check('stable report pointer contains latest run', delivery.load(out / 'repeat-missing/build-report.json')['out'] == second['out'])
    if a.baseline:
        oldtex = load_module('baseline_tex', a.baseline / 'scripts/texcheck.py')
        oldtex.build(source, 'paper/main.tex', 'missing-control-engine', out / 'old-repeat')
        try:
            oldtex.build(source, 'paper/main.tex', 'missing-control-engine', out / 'old-repeat')
            old_blocked = False
        except ValueError:
            old_blocked = True
        check('v3 retry failure reproduced on identical generated input', old_blocked, detail='v3 raises ValueError, v4 records another fresh run.')
    case = out / 'case.json'
    schema = {'type': 'object', 'properties': {'case_id': {'const': 'workflow-fixture'},
              'status': {'enum': ['partial', 'success']}, 'manuscript': {'type': 'string'}},
              'required': ['case_id', 'status', 'manuscript'], 'additionalProperties': False}
    texcheck.dump(case, {'case_id': 'workflow-fixture', 'output_contract': schema})
    values = out / 'values.json'
    actual_text = 'Actual authored generated content retained despite a schema error.'
    texcheck.dump(values, {'case_id': 'workflow-fixture', 'status': 'success', 'manuscript': actual_text, 'unexpected': 'audit error'})
    result_out = out / 'delivery'
    delivery.prepare(case, source, result_out)
    validation = delivery.finalize(case, values, result_out)
    result = delivery.load(result_out / 'result.json')
    check('failed audit retains actual authored result content', not validation['passed'] and result.get('manuscript') == actual_text)
    check('unverified success downgraded without erasing answers', result['status'] == 'partial')
    check('unmodified rejected candidate retained for repair', delivery.load(result_out / 'candidate-result.json')['status'] == 'success')
    if a.baseline:
        olddel = load_module('baseline_delivery', a.baseline / 'scripts/delivery.py')
        olddel.prepare(case, source, out / 'old-delivery')
        olddel.finalize(case, values, out / 'old-delivery')
        old = delivery.load(out / 'old-delivery/result.json')
        check('v3 stale empty checkpoint reproduced', 'manuscript' not in old and result['manuscript'] == actual_text)
    desc = delivery.contract_schema([{'name': 'metadata', 'type': 'object', 'required': True}])
    check('field descriptor boolean does not become invalid JSON Schema', 'required' not in desc['properties']['metadata'])
    mapping = delivery.contract_schema({'latex_source': 'editable source', 'build_log': 'actual command evidence'})
    check('field-to-description contract preserves exact required names', set(mapping['required']) == {'latex_source', 'build_log'})
    prose = out / 'prose-case.json'
    texcheck.dump(prose, {'case_id': 'prose-fixture', 'output_contract': 'Return actual manuscript and honest status.'})
    texcheck.dump(values, {'case_id': 'prose-fixture', 'status': 'partial', 'manuscript': actual_text})
    pv = delivery.finalize(prose, values, result_out)
    check('prose contract keeps useful result with manual validation pending', not pv['passed'] and not pv['errors'] and delivery.load(result_out / 'result.json')['manuscript'] == actual_text)
    pv = delivery.finalize(prose, values, result_out, manual_contract_checked=True)
    check('explicit prose contract check does not claim JSON Schema certification', pv['passed'] and pv['schema_check'] == 'manual_required')
    check('malformed source evidence handled as a report', not delivery.evidence_check(['not-an-evidence-object'])[0]['passed'])
    archive = out / 'input.zip'
    with zipfile.ZipFile(archive, 'w') as z:
        z.writestr('paper/main.tex', TEX)
        z.writestr('parts/model.tex', MODEL)
    unpack(archive, out / 'unpacked')
    check('archive preserves relative project structure', (out / 'unpacked/parts/model.tex').read_text() == MODEL)
    unsafe = out / 'unsafe.zip'
    with zipfile.ZipFile(unsafe, 'w') as z:
        z.writestr('legitimate.tex', TEX)
        z.writestr('../escape.tex', TEX)
    try:
        unpack(unsafe, out / 'unsafe-unpacked'); rejected = False
    except ValueError:
        rejected = True
    check('unsafe archive rejected before any extraction', rejected and not (out / 'unsafe-unpacked/legitimate.tex').exists() and not (out / 'escape.tex').exists())
    exe = shutil.which(a.engine)
    if not exe:
        raise ValueError('Real engine required for workflow regression: ' + a.engine)
    import pymupdf
    actual_input = out / 'material-input'; actual_input.mkdir(exist_ok=True)
    shutil.copy2(archive, actual_input / 'project.zip')
    shutil.copy2(case, actual_input / 'case.json')
    (actual_input / 'source.md').write_text('Generated development materials, not a formal scientific case.\n', encoding='utf-8')
    with pymupdf.open() as pdf:
        page = pdf.new_page(); page.insert_text((50, 70), 'Generated coefficient D=0.25; not a reported measurement.')
        pdf.save(actual_input / 'source.pdf')
    resources = actual_input / 'resources.yaml'
    resources.write_text('compiler: "' + Path(exe).as_posix() + '"\n', encoding='utf-8')
    prepared = prepare_project(actual_input, out / 'prepared-work', out / 'prepared-out', actual_input / 'case.json', [resources])
    check('one-step preparation finds main inside actual unpacked archive', any(x['recommended_main'] == 'paper/main.tex' for x in prepared['projects']))
    check('actual supplied PDF extracted with physical-page provenance', prepared['pdf_materials'][0]['pages'][0]['page'] == 1 and 'D=0.25' in (Path(prepared['pdf_materials'][0]['text_directory']) / 'page-001.txt').read_text())
    check('runtime manifest executable path retained', bool(prepared['runtime']['declared_resources'][0]['existing_paths']))
    check('preparation preserves actual case identity in early checkpoint', delivery.load(out / 'prepared-out/result.json')['case_id'] == 'workflow-fixture')
    nested = texcheck.build(source, 'paper/main.tex', a.engine, source / 'build', offline=a.offline)
    check('actual nested-main project compiles in main directory', nested['status'] == 'success', 'real_compiler', nested['issues'])
    check('build subdirectory excluded from source inventory', not any(f['path'].startswith('build/') for f in nested['input_manifest']))
    with patch.object(texcheck.shutil, 'which', return_value=None):
        pinned = texcheck.build(source, 'paper/main.tex', a.engine, out / 'pinned-path', engine_path=exe, offline=a.offline)
    check('manifest compiler path works when PATH discovery fails', pinned['status'] == 'success', 'real_compiler', pinned['issues'])
    (source / 'paper/main.tex').write_text(TEX.replace('\\end{document}', '\\MissingWorkflowCommand\n\\end{document}'), encoding='utf-8')
    failed = texcheck.build(source, 'paper/main.tex', a.engine, out / 'repair-loop', offline=a.offline)
    check('actual broken manuscript fails truthfully', failed['status'] == 'partial' and not failed['compile_success'], 'real_compiler')
    (source / 'paper/main.tex').write_text(TEX, encoding='utf-8')
    repaired = texcheck.build(source, 'paper/main.tex', a.engine, out / 'repair-loop', offline=a.offline)
    check('actual repaired manuscript recompiles using same command', repaired['status'] == 'success' and failed['out'] != repaired['out'], 'real_compiler', repaired['issues'])
    check('workflow preserves original source bytes after reversible repair', texcheck.sha(source / 'paper/main.tex') == original_hash)
    with pymupdf.open(repaired['pdf']) as doc:
        doc[0].get_pixmap(dpi=120, alpha=False).save(out / 'nested-repaired.png')
        check('built nested PDF contains actual provided coefficient', '0.25' in doc[0].get_text(), 'real_compiler')
    if a.cjk_font:
        cjk = out / 'cjk-source'; cjk.mkdir(exist_ok=True)
        cjk_tex = r'''\documentclass{article}
\usepackage{fontspec,amsmath,booktabs}
\setmainfont{CJKFONT}
\title{中文科研排版：开发示例}
\author{Development control}\date{}
\begin{document}\maketitle
本文仅用于开发验证，不是正式科研结果。给定示例系数为 $D=0.25$。
\begin{equation}\label{eq:cjk}\begin{aligned}
y &= D x^2, \\
z &= y+1.
\end{aligned}\end{equation}
公式~\eqref{eq:cjk} 保留原始示例参数。

\begin{table}[ht]\centering\caption{生成的示例数据}\label{tab:cjk}
\begin{tabular}{lrr}\toprule
参数 & 数值 & 不确定度 \\
\midrule
示例 & 1.20 & 0.05 \\
\bottomrule\end{tabular}\end{table}

表~\ref{tab:cjk} 的精度和数字保持不变。
\end{document}
'''.replace('CJKFONT', a.cjk_font)
        (cjk / 'main.tex').write_text(cjk_tex, encoding='utf-8')
        chinese = texcheck.build(cjk, 'main.tex', a.engine, out / 'cjk-build', timeout=180, offline=a.offline)
        check('actual CJK manuscript with aligned math and editable table compiles', chinese['status'] == 'success', 'real_compiler', chinese['issues'])
        if chinese['pdf']:
            with pymupdf.open(chinese['pdf']) as doc:
                text = ''.join(page.get_text() for page in doc)
                check('actual CJK PDF retains Chinese and given numerical precision', all(s in text for s in ['中文', '0.25', '1.20', '0.05']), 'real_compiler')
                for i, page in enumerate(doc):
                    page.get_pixmap(dpi=120, alpha=False).save(out / f'cjk-page-{i+1}.png')
    # Controlled standard-engine/bibliography protocol checks. These inject
    # compiler responses, not actual pdfLaTeX/biber execution or scientific data.
    protocol_source = out / 'protocol-source'; protocol_source.mkdir(exist_ok=True)
    (protocol_source / 'main.tex').write_text('\\documentclass{article}\n\\begin{document}Control\\end{document}', encoding='utf-8')
    for backend in ['bibtex', 'biber']:
        counts = {'tex': 0, 'bib': 0}
        def protocol_run(argv, cwd, timeout, records):
            cwd = Path(cwd)
            if '--version' in argv:
                output = 'Injected protocol control, not a real engine'
            elif '-recorder' in argv:
                counts['tex'] += 1
                (cwd / 'main.aux').write_text('\\@input{parts/references.aux}\n', encoding='utf-8')
                (cwd / 'parts').mkdir(exist_ok=True)
                (cwd / 'parts/references.aux').write_text('\\citation{real}\n\\bibdata{refs}\n\\bibstyle{plain}\n', encoding='utf-8')
                if backend == 'biber':
                    (cwd / 'main.bcf').write_text('<controlfile>stable</controlfile>', encoding='utf-8')
                warning = "LaTeX Warning: Citation `real' on page 1 undefined." if not counts['bib'] else ''
                (cwd / 'main.log').write_text(warning, encoding='utf-8')
                (cwd / 'main.pdf').write_bytes(b'PROTOCOL-CONTROL-ONLY-NOT-A-REAL-PDF')
                output = warning
            else:
                counts['bib'] += 1
                (cwd / 'main.bbl').write_text('Injected bibliography control', encoding='utf-8')
                output = 'Injected backend success'
            rec = {'argv': argv, 'cwd': str(cwd), 'exit_code': 0, 'wall_seconds': 0, 'output': output}
            records.append(rec)
            return rec
        with patch.object(texcheck, 'run', side_effect=protocol_run), patch.object(texcheck.shutil, 'which', return_value='injected-compiler-path'):
            br = texcheck.build(protocol_source, 'main.tex', 'pdflatex', out / ('protocol-' + backend))
        check(backend + ' sequenced once from generated control files including sub-aux', counts == {'tex': 3, 'bib': 1} and br['bibliography_runs'] == [backend] and br['reference_converged'], 'injected_protocol')
    summary = {'official_benchmark': False, 'passed': sum(t['passed'] for t in tests), 'total': len(tests),
               'tests': tests, 'real_compiler': a.engine,
               'limits': 'Generated controls only. Injected protocol tests are not native pdfLaTeX/biber validation, model quality gains, or official scores.'}
    texcheck.dump(out / 'verification.json', summary)
    print(json.dumps({k: summary[k] for k in ['passed', 'total', 'real_compiler']}))
    return 0 if all(t['passed'] for t in tests) else 1


if __name__ == '__main__':
    sys.exit(main())
