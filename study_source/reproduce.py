"""Public workflows: cached arithmetic, source-built baseline, bounded revision.

No author executable or private input is required. Install the documented public
compiler/library dependencies for native stages. Use a short output directory.
"""
from __future__ import annotations
import argparse,hashlib,json,os,shutil,subprocess,sys
from pathlib import Path


PUB=Path(__file__).resolve().parent


def invoke(script,args,log):
    log.parent.mkdir(parents=True,exist_ok=True)
    with log.open('w',encoding='utf-8') as stream:
        result=subprocess.run([sys.executable,'-u',str(script),*map(str,args)],stdout=stream,stderr=subprocess.STDOUT,
            creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    if result.returncode:raise RuntimeError(str(log)+'\n'+log.read_text(errors='replace')[-4000:])


def copy_inputs(out):
    for folder in ['extensions/same_provider_weather_v1','extensions/broader_events_v1']:
        shutil.copytree(PUB/folder,out/folder,dirs_exist_ok=True)
    source=PUB/'data/manufacturer/carrier_30XWP1012_gross_25knots.csv'
    destination=out/'data/raw/manufacturer/extended'/source.name;destination.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(source,destination)


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--stage',choices=['cached','baseline','revision','figures','notebook','all'],default='cached')
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--openmodelica-home',type=Path)
    p.add_argument('--buildings-package',type=Path)
    p.add_argument('--tectonic',type=Path)
    p.add_argument('--cached-only-tex',action='store_true')
    p.add_argument('--workers',type=int,choices=[1,2,3,4],default=2,help='Independent baseline native workers; each case owns its outputPath.')
    a=p.parse_args(argv);out=a.output.resolve()
    if out==PUB or PUB in out.parents:raise ValueError('Use a separate short output directory; retained public evidence is read only')
    if a.stage in ['baseline','revision','all'] and len(str(out))>90:raise ValueError('Choose a shorter absolute output path for Windows native filenames')
    out.mkdir(parents=True,exist_ok=True);logs=out/'logs';logs.mkdir(exist_ok=True)
    record={'stage':a.stage,'all_passed':False,'author_binary_used':False,'private_inputs_required':False,'steps':[]}
    def run(name,script,args):
        print('Running',name,flush=True);invoke(script,args,logs/(name+'.log'));record['steps'].append(name)
    try:
        if a.stage in ['cached','all']:
            run('cached_tables',PUB/'code/reproduce_cached_tables.py',['--artifact',PUB,'--output',out/'results/cached_reproduction.json'])
            run('catalog_fits',PUB/'code/recheck_catalog_fits.py',['--source-csv',PUB/'data/manufacturer/carrier_30XWP1012_gross_25knots.csv','--output',out/'results/catalog_fit_check.json'])
            run('tower_catalog',PUB/'code/reproduce_tower.py',['--project',out,'--data-root',PUB/'data/manufacturer/tower','--transcription-only'])
        if a.stage in ['baseline','revision','all']:
            if not a.openmodelica_home or not a.buildings_package:p.error('Native stages require --openmodelica-home and --buildings-package')
            copy_inputs(out)
        if a.stage in ['baseline','all']:
            common=['--artifact',PUB,'--output',out,'--openmodelica-home',a.openmodelica_home,'--buildings-package',a.buildings_package]
            for mode in ['build','smoke','all']:
                run('baseline_'+mode,PUB/'code/public_source_build.py',[*common,'--mode',mode,'--workers',str(a.workers)])
            run('baseline_native_audit',PUB/'analysis/audit_native_campaign.py',['--project',out,'--manufacturer-csv',PUB/'data/manufacturer/carrier_30XWP1012_gross_25knots.csv',
                '--price-csv',out/'extensions/broader_events_v1/processed/ercot_prices_4episode_15min.csv','--campaign','provider_v4',
                '--expected-primary','444','--expected-refined','8','--weather-registry',out/'extensions/same_provider_weather_v1/processed/profiles.csv','--skip-smoke'])
            run('baseline_equivalence',PUB/'code/check_public_baseline.py',['--artifact',PUB,'--output',out])
            common=['--project',PUB,'--baseline-root',out,'--output-root',out/'extensions/rigor_revision_v1']
            run('baseline_cache_audit',PUB/'extensions/rigor_revision_v1/analysis/audit_baseline_cache.py',
                [*common,'--proof-mode','instrumented-public','--manufacturer-csv',PUB/'data/manufacturer/carrier_30XWP1012_gross_25knots.csv',
                 '--physical-protocol',PUB/'protocols/public_baseline_protocol.json'])
            run('baseline_diagnostics',PUB/'extensions/rigor_revision_v1/analysis/analyze_cached_diagnostics.py',common)
            run('baseline_publication_views',PUB/'code/build_public_baseline_views.py',['--project',out])
            run('baseline_price_audit',PUB/'extensions/rigor_revision_v1/analysis/audit_price_accounting.py',
                [*common,'--archive-2023',PUB/'data/raw/ercot_RTMLZHBSPP_2023.zip','--archive-source-metadata',PUB/'data/prices/ercot_source_metadata.json'])
        if a.stage in ['revision','all']:
            revision=out/'extensions/rigor_revision_v1';revision.mkdir(parents=True,exist_ok=True)
            for folder in ['scaffold','code']:
                shutil.copytree(PUB/'extensions/rigor_revision_v1'/folder,revision/folder,dirs_exist_ok=True)
            shutil.copy2(PUB/'extensions/rigor_revision_v1/protocol_frozen.json',revision/'protocol_frozen.json')
            (revision/'results').mkdir(exist_ok=True)
            shutil.copy2(PUB/'protocols/revision_planned_cases.csv',revision/'results/planned_run_manifest.csv')
            common=['--project',PUB,'--root',revision,'--profiles-csv',out/'extensions/same_provider_weather_v1/processed/profiles.csv',
                '--price-csv',out/'extensions/broader_events_v1/processed/ercot_prices_4episode_15min.csv',
                '--manufacturer-csv',PUB/'data/manufacturer/carrier_30XWP1012_gross_25knots.csv','--physical-source',PUB/'modelica/MCSCUSWaterPhysics.mo',
                '--scaffold-root',PUB/'modelica/base','--baseline-root',out,'--compile-workdir',out/'revision_compile',
                '--openmodelica-home',a.openmodelica_home,'--buildings-package',a.buildings_package]
            run('revision_native',PUB/'extensions/rigor_revision_v1/code/run_revision.py',['--all',*common])
            run('revision_followup_and_preservation',PUB/'code/finish_public_revision.py',
                ['--artifact',PUB,'--output',out,'--openmodelica-home',a.openmodelica_home,'--buildings-package',a.buildings_package])
            run('revision_native_audit',PUB/'extensions/rigor_revision_v1/analysis/audit_revision_results.py',
                ['--project',PUB,'--root',revision,'--profiles-csv',out/'extensions/same_provider_weather_v1/processed/profiles.csv',
                 '--price-csv',out/'extensions/broader_events_v1/processed/ercot_prices_4episode_15min.csv'])
            run('revision_calibration_equivalence',PUB/'extensions/rigor_revision_v1/analysis/audit_revision_calibration_equivalence.py',
                ['--root',revision,'--manufacturer-csv',PUB/'data/manufacturer/carrier_30XWP1012_gross_25knots.csv'])
            run('revision_preservation_audit',PUB/'extensions/rigor_revision_v1/analysis/audit_revision_preservation.py',['--root',revision])
        if a.stage in ['figures','all']:
            if not a.tectonic:p.error('--tectonic is required for the figure stage')
            # This stage rebuilds the reviewed publication from its retained
            # public machine-readable tables. Fresh-run plotting can explicitly
            # select another --data-root through code/render_public.py.
            run('publication_render',PUB/'code/render_public.py',['--artifact',PUB,'--data-root',PUB,
                '--paper-root',out/'paper','--tectonic',a.tectonic,'--compile'])
            record['figure_data_scope']='Retained public publication tables; fresh physical replay is reported separately.'
        if a.stage in ['notebook','all']:
            run('notebook',PUB/'code/build_public_notebook.py',['--artifact',PUB,'--validate','--output',out/'paper_walkthrough.ipynb','--proof-output',out/'notebook_validation.json'])
        record['all_passed']=True
    finally:
        record['script_sha256']=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
        (out/('public_workflow_'+a.stage+'.json')).write_text(json.dumps(record,indent=2)+'\n')
    print(json.dumps({'all_passed':True,'stage':a.stage,'steps':record['steps']}))
    return record


if __name__=='__main__':main()
