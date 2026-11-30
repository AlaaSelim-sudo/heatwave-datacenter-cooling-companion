"""Build the compact calibration contrast from qualified paired results.

This is presentation-only: no simulation or scientific-result file is changed.
The CSV and eight-label audit are generated from the same selected source rows.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path
import subprocess

import pypdfium2 as pdfium
import build_strengthened_assets as base


ROOT = Path(__file__).resolve().parents[1]
CASES = [('2019_aug', 'Dallas', 'Dallas 2019'),
         ('2019_aug', 'Houston', 'Houston 2019'),
         ('2022_jul', 'Dallas', 'Dallas 2022'),
         ('2023_sep', 'Dallas', 'Dallas 2023')]


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def values(source):
    with source.open(newline='', encoding='utf-8-sig') as stream:
        records = list(csv.DictReader(stream))
    result = []
    for event, location, label in CASES:
        selected = [r for r in records if r['event'] == event
                    and r['location'] == location and r['config'] == 'baseline'
                    and int(r['excluded_initial_hours']) == 0]
        models = {}
        for model in ['nominal_fitted_carnot', 'common_training_carnot']:
            candidates = [r for r in selected if r['model'] == model]
            assert len(candidates) == 1, (event, location, model, len(candidates))
            row = candidates[0]
            assert row['status'] == 'success', row
            assert int(float(row['reference_year_count'])) in [14, 15], row
            actual = float(row['cooling_MWh_actual'])
            reference = float(row['cooling_MWh_reference_mean'])
            effect = 100 * (actual-reference)/reference
            assert abs(effect-float(row['cooling_MWh_difference_pct'])) < 1e-10
            models[model] = dict(event_MWh=actual, reference_MWh=reference,
                                 paired_effect_pct=effect)
        nominal, common = (models[m] for m in ['nominal_fitted_carnot', 'common_training_carnot'])
        absolute = 100 * (common['event_MWh']-nominal['event_MWh'])/nominal['event_MWh']
        shift = common['paired_effect_pct']-nominal['paired_effect_pct']
        result.append(dict(event=event, location=location, label=label,
            nominal_event_MWh=nominal['event_MWh'], common_event_MWh=common['event_MWh'],
            nominal_reference_MWh=nominal['reference_MWh'], common_reference_MWh=common['reference_MWh'],
            nominal_paired_effect_pct=nominal['paired_effect_pct'], common_paired_effect_pct=common['paired_effect_pct'],
            event_electricity_change_pct=absolute, paired_effect_shift_percentage_points=shift,
            event_value_label=f'{absolute:.2f}', paired_value_label=f'{shift:+.3f}'))
    return result


def figure(rows):
    lines = [r'\begin{tikzpicture}[x=1mm,y=1mm]',
             r'\definecolor{commoncolor}{HTML}{357A6A}',
             r'\path[use as bounding box](0,0) rectangle(85,29);',
             r'\node[font=\fontsize{7.5}{8.5}\selectfont] at(31.25,26.8){Event electricity};',
             r'\node[font=\fontsize{7.5}{8.5}\selectfont] at(70.25,26.8){Paired event effect};',
             r'\node[font=\fontsize{7.5}{8.5}\selectfont] at(31.25,1.5){Change (\%)};',
             r'\node[font=\fontsize{7.5}{8.5}\selectfont] at(70.25,1.5){Shift (percentage points)};']
    common = (r'anchor=south west,scale only axis,width=25.5mm,height=16.6mm,'
              r'axis x line*=bottom,axis y line*=left,ymin=-.5,ymax=3.5,'
              r'ytick={0,1,2,3},tick label style={font=\fontsize{7.5}{8.5}\selectfont},'
              r'yticklabel style={font=\fontsize{7.5}{8.5}\selectfont},'
              r'label style={font=\fontsize{7.4}{8.4}\selectfont},'
              r'xmajorgrids,grid style={black!11},clip=false,')
    panels = [dict(x=18.5, field='event_electricity_change_pct', label='event_value_label',
                   axis=r'xmin=-6,xmax=0,xtick={-6,-3,0},yticklabels={Dallas 2023,Dallas 2022,Houston 2019,Dallas 2019},'),
              dict(x=57.5, field='paired_effect_shift_percentage_points', label='paired_value_label',
                   axis=r'xmin=-.12,xmax=.065,xtick={-.1,0,.05},xticklabel style={/pgf/number format/fixed,/pgf/number format/precision=2},yticklabels={,,,},')]
    for index, panel in enumerate(panels):
        lines.append(r'\begin{axis}[at={('+str(panel['x'])+r'mm,7mm)},'+common+panel['axis']+']')
        if index == 1:
            lines.append(r'\addplot[black!40,dashed,line width=.45pt] coordinates{(0,-.5)(0,3.5)};')
        for i, row in enumerate(rows):
            x, y = row[panel['field']], 3-i
            lines.append(r'\addplot[only marks,mark=*,mark size=1.6pt,commoncolor] coordinates{('+f'{x:.15g},{y}'+')};')
            # The positive shift is labeled on its left to stay inside the panel.
            right = index == 0 or x < 0
            anchor = 'west' if right else 'east'
            shift = '2.3pt' if right else '-2.3pt'
            lines.append(r'\node[anchor='+anchor+r',xshift='+shift+r',fill=white,inner sep=.5pt,font=\fontsize{7.5}{8.5}\selectfont,text=commoncolor] at(axis cs:'+f'{x:.15g},{y}'+r'){$'+row[panel['label']]+'$};')
        lines.append(r'\end{axis}')
    lines.append(r'\end{tikzpicture}')
    return '\n'.join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data-root', type=Path, default=ROOT)
    parser.add_argument('--revision-results', type=Path,
                        help='Directory containing the explicitly selected paired_effects.csv; no fallback.')
    parser.add_argument('--paper-root', type=Path, default=ROOT/'manuscript/submission_polish_v4')
    parser.add_argument('--tectonic', required=True)
    parser.add_argument('--cached-only', action='store_true')
    args = parser.parse_args(argv)
    results = args.revision_results or args.data_root/'extensions/rigor_revision_v1/output_grid_repair_v1/results'
    source = results.resolve()/'paired_effects.csv'
    if not source.is_file():
        raise FileNotFoundError(source)
    original_source_sha = sha(source)
    rows = values(source)
    out = args.paper_root.resolve()/'images'
    out.mkdir(parents=True, exist_ok=True)
    name = 'calibration_contrast'
    tex, pdf, png, table = (out/(name+'.'+ext) for ext in ['tex', 'pdf', 'png', 'csv'])
    with table.open('w', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    tex.write_text(base.PREAMBLE.replace('border=2pt', 'border=0pt')+figure(rows)+base.END, encoding='utf-8')
    command = [args.tectonic, '--keep-logs']+(['-C'] if args.cached_only else [])+[tex.name]
    result = subprocess.run(command, cwd=out, capture_output=True, text=True,
                            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    (out/(name+'_build.log')).write_text(result.stdout+result.stderr, encoding='utf-8')
    if result.returncode:
        raise RuntimeError(result.stdout+result.stderr)
    fonts = base.fonts(pdf)
    assert fonts['all_passed'], fonts
    font_types = sorted({str(ref.get_object().get('/Subtype'))
                         for p in base.PdfReader(pdf).pages
                         for ref in p['/Resources']['/Font'].get_object().values()})
    assert '/Type3' not in font_types
    document = pdfium.PdfDocument(str(pdf))
    page = document[0]
    width, height = page.get_size()
    textpage = page.get_textpage()
    extracted = textpage.get_text_range().replace('\u2212', '-')
    compact_text = ''.join(extracted.split())
    boxes = [textpage.get_charbox(i) for i in range(textpage.count_chars())
             if textpage.get_text_range(i, 1).strip()]
    text_bounds = dict(left=min(b[0] for b in boxes), bottom=min(b[1] for b in boxes),
                       right=max(b[2] for b in boxes), top=max(b[3] for b in boxes))
    assert text_bounds['left'] >= -.05 and text_bounds['bottom'] >= -.05
    assert text_bounds['right'] <= width+.05 and text_bounds['top'] <= height+.05
    assert 'Change(%)' in compact_text and 'Shift(percentagepoints)' in compact_text
    textpage.close()
    page.render(scale=300/72).to_pil().save(png)
    page.close()
    document.close()
    audit_labels = []
    tex_text = tex.read_text(encoding='utf-8')
    for row in rows:
        for field, label in [('event_electricity_change_pct', 'event_value_label'),
                             ('paired_effect_shift_percentage_points', 'paired_value_label')]:
            assert '$'+row[label]+'$' in tex_text
            assert row[label] in compact_text
            audit_labels.append(dict(event=row['event'], location=row['location'],
                source_derived_metric=field, unrounded_value=row[field],
                printed_label=row[label], label_present_in_TeX=True, label_present_in_PDF=True))
    assert len(audit_labels) == 8
    assert sha(source) == original_source_sha
    try:
        source_label = source.relative_to(args.data_root.resolve()).as_posix()
    except ValueError:
        source_label = source.name
    report = dict(all_passed=True, figure=name, source_csv=source_label,
        source_selection='explicit --revision-results' if args.revision_results else 'qualified revision under --data-root',
        source_sha256=original_source_sha,
        source_rows_selected=8, plotted_value_labels=8, all_labels_recomputed_from_source=True,
        plotted_values=rows, label_audit=audit_labels, font_setup=['T1', 'mathptmx', 'amsmath'],
        font_audit=fonts, font_types=font_types, text_bounds_pt=text_bounds,
        text_within_PDF_bounds=True, both_complete_xlabels_in_PDF=True,
        size_mm=dict(width=width*25.4/72, height=height*25.4/72),
        formulas=dict(event_electricity_change_pct='100*(common event MWh - nominal event MWh)/nominal event MWh',
                      paired_effect_shift_percentage_points='common event-vs-own-historical-mean percent - nominal event-vs-own-historical-mean percent'),
        scope='Four selected baseline city-periods, full scored windows, common-training versus nominal-fitted Carnot. Calibration sensitivity only; no native execution or field validation.',
        input_unchanged=True, helper_sha256=sha(Path(__file__)),
        outputs={p.name: sha(p) for p in [tex, pdf, png, table]})
    (out/(name+'_audit.json')).write_text(json.dumps(report, indent=2, allow_nan=False)+'\n', encoding='utf-8')
    print(json.dumps({'all_passed':True,'value_labels':8,'size_mm':report['size_mm'],'pdf':str(pdf)}))
    return report


if __name__ == '__main__':
    main()
