"""Readable entry points for learning, checking and rebuilding the paper.

Start: python run_study.py results
Help:  python run_study.py --help
"""
from __future__ import annotations

import argparse
from pathlib import Path
import shutil
import subprocess
import sys
from get_study import get_study_root

REPO = Path(__file__).resolve().parent
STAGES = {'check': 'cached', 'notebook': 'notebook', 'figures': 'figures',
          'simulate': 'baseline', 'sensitivity': 'revision'}


def prepare_tex(study, output, executable):
    """Let Tectonic obtain its standard fonts before the offline paper build."""
    scratch = output / 'tex_setup'
    shutil.copytree(study / 'paper', scratch, dirs_exist_ok=True)
    logs = output / 'logs'
    logs.mkdir(exist_ok=True)
    print('Preparing TeX resources. The first run needs internet access.', flush=True)
    for name, folder in [('main.tex', scratch), ('calibration_contrast.tex', scratch / 'images')]:
        log = logs / ('tex_setup_' + Path(name).stem + '.log')
        with log.open('w', encoding='utf-8') as stream:
            result = subprocess.run([str(executable), '--keep-logs', name], cwd=folder,
                                    stdout=stream, stderr=subprocess.STDOUT,
                                    creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        if result.returncode:
            raise ValueError('TeX setup did not finish. Read ' + str(log))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('step', choices=['results', *STAGES], help='results: learn the calculations; check: verify saved tables; notebook: rebuild the full notebook; figures: rebuild the PDFs; simulate/sensitivity: run the physical model.')
    parser.add_argument('--study', type=Path, help='Use an existing extracted study instead of downloading it.')
    parser.add_argument('--output', type=Path, default=REPO / 'outputs', help='Separate output folder (default: outputs). Use a short absolute path for native runs.')
    parser.add_argument('--tectonic', type=Path, help='Tectonic executable, needed for figures.')
    parser.add_argument('--openmodelica-home', type=Path, help='OpenModelica installation, needed for simulate/sensitivity.')
    parser.add_argument('--buildings-package', type=Path, help='Buildings 14 package.mo, needed for simulate/sensitivity.')
    parser.add_argument('--workers', type=int, choices=[1, 2, 3, 4], default=2)
    args = parser.parse_args(argv)
    if args.step == 'figures' and not args.tectonic:
        parser.error('figures requires --tectonic; see docs/WORKFLOW.md for setup.')
    if args.step in ['simulate', 'sensitivity'] and (not args.openmodelica_home or not args.buildings_package):
        parser.error('simulate/sensitivity require --openmodelica-home and --buildings-package; see docs/WORKFLOW.md.')
    try:
        study = args.study.resolve() if args.study else get_study_root()
        if not (study / 'reproduce.py').is_file():
            raise ValueError('--study must point to the complete extracted paper package.')
        output = args.output.resolve()
        if output == study or study in output.parents:
            raise ValueError('Choose an output folder outside the downloaded study.')
        output.mkdir(parents=True, exist_ok=True)
        if args.step == 'results':
            command = [sys.executable, str(REPO / 'examples/paper_results.py'),
                       '--study', str(study), '--output', str(output / 'learning_results.json')]
        else:
            command = [sys.executable, str(study / 'reproduce.py'), '--stage', STAGES[args.step], '--output', str(output)]
            for name in ['tectonic', 'openmodelica_home', 'buildings_package']:
                value = getattr(args, name)
                if value is not None:
                    resolved = Path(shutil.which(str(value)) or value).resolve() if name == 'tectonic' else value.resolve()
                    if name == 'tectonic':
                        prepare_tex(study, output, resolved)
                    command += ['--' + name.replace('_', '-'), str(resolved)]
            command += ['--workers', str(args.workers)]
        print('Running ' + args.step + '. New files will be written to ' + str(output), flush=True)
        result = subprocess.run(command, cwd=REPO, stdout=sys.stdout, stderr=sys.stderr,
                                creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        if result.returncode:
            parser.exit(result.returncode, 'This step did not finish. Read the message above and the logs in the selected output folder.\n')
        print('Finished ' + args.step + '.', flush=True)
    except (OSError, ValueError) as error:
        parser.exit(1, f'Could not run this step: {error}\n')


if __name__ == '__main__':
    main()
