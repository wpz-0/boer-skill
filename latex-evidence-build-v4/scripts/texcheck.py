#!/usr/bin/env python3
"""Conservative TeX inventory, diagnostic parsing and fresh reproducible builds.

No TeX expansion, scientific inference, source repair or fabricated compiler state.
"""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time


GENERATED = {'.aux', '.bcf', '.blg', '.log', '.out', '.toc', '.lof', '.lot',
             '.fls', '.fdb_latexmk', '.synctex', '.nav', '.snm', '.vrb', '.xdv'}
SKIP_DIRS = {'.git', '__pycache__', 'node_modules', '.venv', 'venv'}


def dump(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + '.tmp')
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')
    temporary.replace(path)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read(path):
    return Path(path).read_text(encoding='utf-8-sig', errors='replace')


def mask(text):
    """Keep line numbers while removing comments and common verbatim content."""
    def blank(m):
        return ''.join('\n' if c == '\n' else ' ' for c in m.group())
    text = re.sub(r'\\begin\{(verbatim\*?|Verbatim|lstlisting|minted)\}.*?\\end\{\1\}', blank, text, flags=re.S)
    text = re.sub(r'\\verb\*?([^\w\s])(.*?)\1', blank, text)
    output = []
    for line in text.split('\n'):
        end = len(line)
        for i, c in enumerate(line):
            if c == '%':
                j = i - 1
                while j >= 0 and line[j] == '\\':
                    j -= 1
                if (i-j-1) % 2 == 0:
                    end = i
                    break
        output.append(line[:end])
    return '\n'.join(output)


def loc(text, match):
    return text.count('\n', 0, match.start()) + 1


def inside(root, path):
    try:
        Path(path).resolve().relative_to(Path(root).resolve())
        return True
    except ValueError:
        return False


def inventory(root, exclusions=()):
    root = Path(root).resolve()
    if not root.is_dir():
        raise ValueError('Project/input directory does not exist: ' + str(root))
    files = []
    issues = []
    exclusions = [Path(p).resolve() for p in exclusions]
    for directory, dirs, names in os.walk(root, followlinks=False):
        base = Path(directory)
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS
                          and not (base / d).is_symlink()
                          and not (base / d / '.texcheck-build').exists()
                          and not any(inside(p, base / d) for p in exclusions))
        for name in sorted(names):
            p = base / name
            if any(inside(excluded, p) for excluded in exclusions):
                continue
            if p.is_symlink():
                issues.append({'kind': 'symlink_not_followed', 'file': str(p)})
            elif p.is_file():
                files.append({'path': p.relative_to(root).as_posix(), 'bytes': p.stat().st_size, 'sha256': sha(p)})
    return files, issues


def scan(root, main=None, exclusions=()):
    root = Path(root).resolve()
    all_files, issues = inventory(root, exclusions)
    texts = {f['path']: mask(read(root / f['path'])) for f in all_files if Path(f['path']).suffix == '.tex'}
    roots = [p for p, t in texts.items() if re.search(r'\\documentclass\b', t)]
    main = Path(main).as_posix() if main else (roots[0] if len(roots) == 1 else None)
    if main and main not in texts:
        raise ValueError('main file not found inside project: ' + main)
    if not main:
        issues.append({'kind': 'main_ambiguous', 'roots': roots})
    reachable = set()
    links = []
    labels, refs, cites, bibkeys, numbers, packages = [], [], [], [], [], []
    def visit(name):
        if name in reachable:
            return
        reachable.add(name)
        t = texts[name]
        for m in re.finditer(r'\\(?:input|include|subfile)\s*\{([^{}]+)\}', t):
            raw = m.group(1)
            candidates = [root / raw, root / (raw + '.tex'), root / Path(name).parent / raw,
                          root / Path(name).parent / (raw + '.tex')]
            target = next((p for p in candidates if inside(root, p) and p.is_file()), None)
            link = {'source': name, 'line': loc(t, m), 'literal': raw, 'target': None}
            if target:
                target_name = target.resolve().relative_to(root).as_posix()
                link['target'] = target_name
                if target_name in texts:
                    visit(target_name)
            else:
                issues.append({'kind': 'missing_or_dynamic_input', **link})
            links.append(link)
    if main:
        visit(main)
    else:
        reachable.update(texts)
    classes = []
    for name in sorted(reachable):
        t = texts[name]
        for command, dest in [('label', labels), ('(?:ref|eqref|pageref|autoref|cref|Cref|vref|Vref)', refs)]:
            for m in re.finditer(r'\\' + command + r'\*?\s*\{([^{}]+)\}', t):
                for key in m.group(1).split(','):
                    dest.append({'key': key.strip(), 'file': name, 'line': loc(t, m)})
        for m in re.finditer(r'\\(?:[A-Za-z]*cite[A-Za-z]*|nocite)\*?(?:\s*\[[^\]]*\]){0,2}\s*\{([^{}]+)\}', t):
            for key in m.group(1).split(','):
                if key.strip() != '*':
                    cites.append({'key': key.strip(), 'file': name, 'line': loc(t, m)})
        for m in re.finditer(r'\\(?:usepackage|RequirePackage)(?:\[[^\]]*\])?\s*\{([^{}]+)\}', t):
            packages.extend(m.group(1).split(','))
        for m in re.finditer(r'\\documentclass(?:\[([^\]]*)\])?\s*\{([^{}]+)\}', t):
            classes.append({'name': m.group(2), 'options': m.group(1), 'file': name, 'line': loc(t, m)})
        for m in re.finditer(r'(?<![A-Za-z])[-+]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?', t):
            numbers.append({'value': m.group(), 'file': name, 'line': loc(t, m)})
        for m in re.finditer(r'\\bibitem(?:\[[^\]]*\])?\s*\{([^{}]+)\}', t):
            bibkeys.append({'key': m.group(1), 'file': name, 'line': loc(t, m)})
    # Only declared bibliography databases are relevant; unrelated .bib files
    # must not conceal an unresolved key. Dynamic paths stay explicitly uncertain.
    bibs = set()
    for name in reachable:
        t = texts[name]
        for m in re.finditer(r'\\(?:bibliography|addbibresource)(?:\[[^\]]*\])?\s*\{([^{}]+)\}', t):
            for raw in m.group(1).split(','):
                raw = raw.strip()
                raw = raw if raw.endswith('.bib') else raw + '.bib'
                p = root / raw
                if not p.is_file():
                    p = root / Path(name).parent / raw
                if inside(root, p) and p.is_file():
                    bibs.add(p)
                else:
                    issues.append({'kind': 'missing_or_dynamic_bibliography', 'file': name, 'line': loc(t, m), 'path': raw})
    for p in sorted(bibs):
        t = read(p)
        for m in re.finditer(r'@(?!comment\b|preamble\b|string\b)[A-Za-z]+\s*[{(]\s*([^,\s]+)\s*,', t, re.I):
            bibkeys.append({'key': m.group(1), 'file': p.relative_to(root).as_posix(), 'line': loc(t, m)})
    for group, kind in [(labels, 'duplicate_label'), (bibkeys, 'duplicate_bib_key')]:
        for key, n in Counter(x['key'] for x in group).items():
            if n > 1:
                issues.append({'kind': kind, 'key': key, 'locations': [x for x in group if x['key'] == key]})
    for group, targets, kind in [(refs, labels, 'undefined_label_candidate'), (cites, bibkeys, 'undefined_citation_candidate')]:
        keys = {x['key'] for x in targets}
        issues.extend({'kind': kind, **x} for x in group if x['key'] not in keys)
    joined = '\n'.join(texts[n] for n in reachable)
    directive = None
    if main:
        dm = re.search(r'^\s*%\s*!\s*TeX\s+(?:TS-)?program\s*=\s*([\w-]+)', read(root / main), re.I | re.M)
        directive = dm.group(1).lower() if dm else None
    engine_hint = directive or ('xelatex' if re.search(r'fontspec|unicode-math|xeCJK|ctex', joined) else 'pdflatex')
    return {'status': 'inventory_only', 'root': str(root), 'main': main, 'roots': roots,
            'reachable_tex': sorted(reachable), 'files': all_files, 'includes': links,
            'classes': classes, 'packages_declared': sorted(set(packages)), 'engine_hint': engine_hint,
            'bibliography_hint': 'biber' if re.search(r'\\(?:usepackage(?:\[[^\]]*\])?\{biblatex\}|addbibresource)', joined) else 'bibtex',
            'labels': labels, 'references': refs, 'citations': cites, 'bibliography_keys': bibkeys,
            'number_candidates': numbers, 'issues': issues,
            'limits': 'Lexical candidates, not TeX expansion or scientific verification.'}


def diagnose(text):
    diagnostics = []
    lines = text.splitlines()
    current_file = None
    for i, line in enumerate(lines):
        msg = line.strip()
        category, severity, file, line_no = None, 'error', current_file, None
        fm = re.match(r'(.+?\.(?:tex|sty|cls|bib)):(\d+):\s*(.+)', msg)
        if fm:
            file, line_no, msg = fm.group(1), int(fm.group(2)), fm.group(3)
            current_file = file
        if msg.startswith('!') or fm:
            category = 'tex_error'
            if msg == '! Emergency stop.':
                category = 'cascade_stop'
            if 'Undefined control sequence' in msg:
                category = 'undefined_command'
            if any(s in msg for s in ('Missing $', 'Extra }', 'Missing }', 'Runaway argument', 'ended by')):
                category = 'syntax_or_environment'
        if re.search(r'(?:File|file) [\x27`"]?[^\n]+\.(?:sty|cls|tex|bib)[\x27`"]? (?:not found|can.t be found)', msg) or 'I can\'t find file' in msg:
            category = 'missing_dependency'
        if 'Option clash' in msg:
            category = 'package_option_clash'
        if re.search(r'font.*(?:cannot be found|not found)|fontspec.*requires|requires either XeTeX or LuaTeX', msg, re.I):
            category = 'font_or_engine'
        if 'Missing character:' in msg:
            category = 'missing_glyph'
        if re.search(r'(?:Citation|Reference) .+ undefined|undefined (?:references|citations)', msg, re.I):
            category, severity = 'unresolved_reference', 'warning'
        if re.search(r'multiply[- ]defined|multiply defined', msg, re.I):
            category, severity = 'duplicate_reference', 'warning'
        if re.search(r'Rerun to get|Rerun LaTeX|Please \(re\)run|Label\(s\) may have changed|rerunfilecheck.*Warning', msg, re.I):
            category, severity = 'rerun_needed', 'warning'
        if re.search(r'(?:Over|Under)full \\[hv]box', msg):
            category, severity = 'layout', 'warning'
        if 'Warning' in msg and not category:
            category, severity = 'other_warning', 'warning'
        if re.search(r'I couldn.t open (?:database|style) file|I found no \\bibdata|ERROR -|There were \d+ error messages', msg):
            category = 'bibliography_error'
        if not category:
            continue
        if line_no is None:
            lm = re.search(r'(?:on input line |at lines? )(\d+)', msg)
            if lm:
                line_no = int(lm.group(1))
            else:
                for near in lines[i+1:i+5]:
                    lm = re.match(r'l\.(\d+)\s', near.strip())
                    if lm:
                        line_no = int(lm.group(1))
                        break
        diagnostics.append({'category': category, 'severity': severity, 'file': file,
                            'line': line_no, 'log_line': i+1, 'message': msg,
                            'context': '\n'.join(lines[max(0, i-1):i+3])[:1200]})
    # Preserve every occurrence and classify cascades without pretending to prove
    # dependency between errors. The first root candidate is only a triage aid.
    errors = [x for x in diagnostics if x['severity'] == 'error' and x['category'] != 'cascade_stop']
    return {'diagnostics': diagnostics, 'first_root_candidate': errors[0] if errors else None,
            'errors': len(errors), 'warnings': sum(x['severity'] == 'warning' for x in diagnostics)}


def compare(before, after):
    """Flag literal numeric/math/table changes for evidence-based Agent review."""
    scans = [scan(before), scan(after)]
    counters = [Counter(x['value'] for x in s['number_candidates']) for s in scans]
    blocks = []
    for base, s in zip([Path(before), Path(after)], scans):
        items = []
        for name in s['reachable_tex']:
            text = mask(read(base / name))
            for m in re.finditer(r'\\begin\{(equation\*?|align\*?|gather\*?|multline\*?|tabular\*?|tabularx|longtable)\}(.*?)\\end\{\1\}', text, re.S):
                items.append({'kind': m.group(1), 'file': name, 'line': loc(text, m),
                              'raw': m.group(), 'sha256': hashlib.sha256(m.group().encode()).hexdigest()})
        blocks.append(items)
    result = {'number_candidates_removed': dict(counters[0]-counters[1]),
              'number_candidates_added': dict(counters[1]-counters[0]),
              'before_scientific_blocks': blocks[0], 'after_scientific_blocks': blocks[1],
              'literal_scientific_blocks_equal': Counter(x['sha256'] for x in blocks[0]) == Counter(x['sha256'] for x in blocks[1]),
              'before_classes': scans[0]['classes'], 'after_classes': scans[1]['classes'],
              'limits': 'Literal lexical candidates, including non-scientific numbers. Reordering or format edits can change blocks; unchanged counts do not establish semantic equivalence. Agent must justify actual differences with sources.'}
    return result


def run(argv, cwd, timeout, records):
    start = time.monotonic()
    rec = {'argv': [str(x) for x in argv], 'cwd': str(cwd)}
    try:
        r = subprocess.run(argv, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           timeout=max(1, timeout), text=True, errors='replace', shell=False)
        rec.update(exit_code=r.returncode, output=r.stdout)
    except subprocess.TimeoutExpired as exc:
        output = exc.stdout or b''
        rec.update(exit_code=124, output=output.decode(errors='replace') if isinstance(output, bytes) else output,
                   error='timeout')
    except OSError as exc:
        rec.update(exit_code=127, output=str(exc), error=type(exc).__name__)
    rec['wall_seconds'] = round(time.monotonic()-start, 4)
    records.append(rec)
    return rec


def build(root, main, engine, out, bib='auto', passes=5, timeout=180, bundle=None, offline=False,
          engine_path=None, bib_path=None, workdir=None):
    start = time.monotonic()
    root, out = Path(root).resolve(), Path(out).resolve()
    if root == out or inside(out, root):
        raise ValueError('build output cannot equal or contain the source project')
    out.mkdir(parents=True, exist_ok=True)
    (out / '.texcheck-build').write_text('Managed fresh build runs; excluded from source inventory.\n', encoding='utf-8')
    destination = out
    run_number = 1
    while (out / f'run-{run_number:04d}').exists():
        run_number += 1
    out = out / f'run-{run_number:04d}'
    out.mkdir()
    report = {'status': 'partial', 'compile_success': False, 'reference_converged': False,
              'root': str(root), 'out': str(out), 'report_path': str(destination / 'build-report.json'),
              'commands': [], 'issues': [], 'pdf': None,
              'visual_review': 'not_performed', 'scientific_fidelity': 'requires_source_review'}
    dump(out / 'build-report.json', report)
    dump(destination / 'build-report.json', report)
    info = scan(root, main, exclusions=[destination])
    dump(out / 'source-scan.json', info)
    main = info['main']
    if not main:
        report['issues'].append('Ambiguous main file; pass --main explicitly.')
        dump(out / 'build-report.json', report)
        dump(destination / 'build-report.json', report)
        return report
    engine = info['engine_hint'] if engine == 'auto' else engine
    report.update(engine=engine, main=main)
    exe = str(Path(engine_path).resolve()) if engine_path else shutil.which(engine)
    if not exe:
        report['issues'].append('Required compiler unavailable: ' + engine)
        dump(out / 'build-report.json', report)
        dump(destination / 'build-report.json', report)
        return report
    stage = out / 'project'
    stage.mkdir()
    job = Path(main).stem
    for f in info['files']:
        p = root / f['path']
        if p.suffix in GENERATED or p.name.endswith(('.synctex.gz', '.run.xml')) or f['path'] == Path(main).with_suffix('.pdf').as_posix():
            continue
        dest = stage / f['path']
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(p, dest)
    report['input_manifest'] = [{'path': f['path'], 'sha256': f['sha256']} for f in info['files']
                                if (stage / f['path']).is_file()]
    run_dir = stage / workdir if workdir else stage / Path(main).parent
    if not inside(stage, run_dir) or not run_dir.is_dir():
        raise ValueError('working directory must exist inside the staged project')
    main_argument = os.path.relpath(stage / main, run_dir)
    report['compile_cwd'] = str(run_dir)
    version = run([exe, '--version'], run_dir, min(10, timeout), report['commands'])
    report['engine_version'] = version['output'].splitlines()[:2]
    # All aux and generated files live in the fresh stage. This keeps include
    # subdirectories and BIBINPUTS semantics compatible with manual builds.
    tex_passes = 0
    bib_runs = []
    aux_previous = None
    bib_signature = None
    def remaining():
        return max(1, timeout - (time.monotonic()-start))
    for _ in range(min(8, max(2, passes))):
        if remaining() <= 1:
            report['issues'].append('Total build time budget exhausted.')
            break
        if engine == 'tectonic':
            argv = [exe, '--untrusted', '--keep-logs', '--keep-intermediates', '--outdir', str(run_dir)]
            if bundle:
                argv += ['--bundle', str(Path(bundle).resolve())]
            if offline:
                argv += ['--only-cached']
            argv += [main_argument]
        else:
            argv = [exe, '-no-shell-escape', '-interaction=nonstopmode', '-file-line-error', '-recorder', main_argument]
        r = run(argv, run_dir, remaining(), report['commands'])
        tex_passes += 1
        log = read(run_dir / (job + '.log')) if (run_dir / (job + '.log')).is_file() else ''
        parsed = diagnose(log + '\n' + r['output'])
        for diagnostic in parsed['diagnostics']:
            if diagnostic['file'] is None and diagnostic['line'] is not None:
                diagnostic['file'] = main
        report['diagnosis'] = parsed
        if r['exit_code'] != 0 or parsed['errors']:
            report['issues'].append('Compiler failure; inspect exact diagnostics and command output.')
            break
        aux = run_dir / (job + '.aux')
        bcf = run_dir / (job + '.bcf')
        aux_text = read(aux) if aux.exists() else ''
        all_aux_text = '\n'.join(read(p) for p in sorted(stage.rglob('*.aux')))
        backend = 'biber' if bcf.exists() else ('bibtex' if '\\bibdata' in all_aux_text else None)
        if bib != 'auto':
            backend = None if bib == 'none' else bib
        # Tectonic handles BibTeX itself; do not run a redundant external tool.
        if engine == 'tectonic' and backend == 'bibtex':
            backend = None
        if engine == 'tectonic' and backend == 'biber':
            report['issues'].append('Tectonic/biber requires an explicit compatible external workflow; use the supplied XeLaTeX/LuaLaTeX toolchain.')
            break
        if backend:
            # bibtex signature ignores labels/toc changes, includes all declared
            # bib bytes; biber signature uses the actual bcf control document.
            sigtext = read(bcf) if backend == 'biber' else '\n'.join(re.findall(r'\\(?:citation|bibdata|bibstyle)\{[^}]*\}', all_aux_text))
            sigtext += ''.join(f['sha256'] for f in info['files'] if f['path'].endswith('.bib'))
            signature = hashlib.sha256(sigtext.encode()).hexdigest()
            if signature != bib_signature:
                bexe = str(Path(bib_path).resolve()) if bib_path else shutil.which(backend)
                if not bexe:
                    report['issues'].append('Required bibliography backend unavailable: ' + backend)
                    break
                br = run([bexe, job], run_dir, remaining(), report['commands'])
                bib_runs.append(backend)
                bib_signature = signature
                if br['exit_code'] != 0:
                    report['issues'].append('Bibliography backend failed; inspect backend stdout and .blg.')
                    break
                aux_previous = None
                continue
        aux_state = [(p.relative_to(stage).as_posix(), sha(p)) for p in sorted(stage.rglob('*'))
                     if p.is_file() and p.suffix in {'.aux', '.toc', '.out', '.bcf'}]
        categories = {d['category'] for d in parsed['diagnostics']}
        unresolved = bool(categories & {'unresolved_reference', 'duplicate_reference', 'rerun_needed', 'missing_glyph'})
        if aux_previous == aux_state and not unresolved:
            report['reference_converged'] = True
            break
        aux_previous = aux_state
    pdf = run_dir / (job + '.pdf')
    report['tex_driver_calls'] = tex_passes
    report['bibliography_runs'] = bib_runs
    report['compile_success'] = pdf.is_file() and bool(report['commands']) and report['commands'][-1]['exit_code'] == 0 and not report.get('diagnosis', {}).get('errors') and not report['issues']
    if pdf.is_file():
        report['pdf'] = str(pdf)
        report['pdf_sha256'] = sha(pdf)
    if not report['reference_converged'] and not report['issues']:
        report['issues'].append('Auxiliary state or references did not converge within the pass budget.')
    report['status'] = 'success' if report['compile_success'] and report['reference_converged'] else 'partial'
    report['recorder_dependencies'] = []
    fls = run_dir / (job + '.fls')
    if fls.is_file():
        for raw in sorted(set(re.findall(r'^INPUT (.+)$', read(fls), re.M))):
            p = Path(raw) if Path(raw).is_absolute() else run_dir / raw
            if p.is_file():
                report['recorder_dependencies'].append({'path': str(p.resolve()), 'sha256': sha(p)})
    # Keep original outputs in stage and put compact stdout next to the report.
    for i, rec in enumerate(report['commands']):
        name = f'command-{i+1:02d}.txt'
        (out / name).write_text(rec.pop('output'), encoding='utf-8')
        rec['output_file'] = str(out / name)
    report['wall_seconds'] = round(time.monotonic()-start, 4)
    dump(out / 'build-report.json', report)
    dump(destination / 'build-report.json', report)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    p = sub.add_parser('scan'); p.add_argument('root', type=Path); p.add_argument('--main'); p.add_argument('--out', type=Path, required=True)
    p = sub.add_parser('log'); p.add_argument('log', type=Path); p.add_argument('--out', type=Path, required=True)
    p = sub.add_parser('compare'); p.add_argument('before', type=Path); p.add_argument('after', type=Path); p.add_argument('--out', type=Path, required=True)
    p = sub.add_parser('build'); p.add_argument('root', type=Path); p.add_argument('--main'); p.add_argument('--out', type=Path, required=True)
    p.add_argument('--engine', choices=['auto', 'pdflatex', 'xelatex', 'lualatex', 'tectonic'], default='auto')
    p.add_argument('--bib', choices=['auto', 'bibtex', 'biber', 'none'], default='auto')
    p.add_argument('--passes', type=int, default=5); p.add_argument('--timeout', type=int, default=180)
    p.add_argument('--bundle'); p.add_argument('--offline', action='store_true')
    p.add_argument('--engine-path', help='Actual compiler path supplied by the runtime manifest')
    p.add_argument('--bib-path', help='Actual BibTeX/biber executable path')
    p.add_argument('--working-dir', help='Project-relative compiler cwd; default main file directory')
    a = parser.parse_args()
    try:
        if a.command == 'scan':
            result = scan(a.root, a.main); dump(a.out, result)
            print(json.dumps({k: result[k] for k in ('main', 'roots', 'engine_hint', 'issues')}, ensure_ascii=False)); return 0
        if a.command == 'log':
            result = diagnose(read(a.log)); dump(a.out, result)
            print(json.dumps(result, ensure_ascii=False)); return 0
        if a.command == 'compare':
            result = compare(a.before, a.after); dump(a.out, result)
            print(json.dumps({k: result[k] for k in ['number_candidates_removed', 'number_candidates_added', 'literal_scientific_blocks_equal']}, ensure_ascii=False)); return 0
        result = build(a.root, a.main, a.engine, a.out, a.bib, a.passes, a.timeout, a.bundle, a.offline,
                       a.engine_path, a.bib_path, a.working_dir)
        print(json.dumps({k: result[k] for k in ('status', 'compile_success', 'reference_converged', 'issues', 'pdf')}, ensure_ascii=False))
        return 0 if result['status'] == 'success' else 2
    except (OSError, ValueError) as exc:
        print(json.dumps({'status': 'failed', 'reason': str(exc)}, ensure_ascii=False)); return 2


if __name__ == '__main__':
    sys.exit(main())
