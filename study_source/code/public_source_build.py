"""Compile the public Modelica source and run implementation smokes/selected cases."""
from __future__ import annotations
import argparse,hashlib,importlib.util,json,os,subprocess,sys
from pathlib import Path


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--artifact',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--openmodelica-home',type=Path,required=True);p.add_argument('--buildings-package',type=Path,required=True)
    p.add_argument('--mode',choices=['build','smoke','all','postprocess'],default='build')
    p.add_argument('--workers',type=int,choices=[1,2,3,4],default=1)
    a=p.parse_args(argv);pub=a.artifact.resolve();out=a.output.resolve();out.mkdir(parents=True,exist_ok=True)
    helper=pub/'analysis/run_chiller_structure_probe.py'
    cmd=[sys.executable,'-u',str(helper),'--project',str(out),'--data-root',str(out/'data/processed'),
        '--protocol',str(pub/'protocols/public_baseline_protocol.json'),'--manufacturer-csv',str(pub/'data/manufacturer/carrier_30XWP1012_gross_25knots.csv'),
        '--physical-source',str(pub/'modelica/MCSCUSWaterPhysics.mo'),'--scaffold-root',str(pub/'modelica'),
        '--openmodelica-home',str(a.openmodelica_home),'--buildings-package',str(a.buildings_package),
        '--profiles-csv',str(pub/'extensions/same_provider_weather_v1/processed/profiles.csv'),
        '--price-csv',str(pub/'extensions/broader_events_v1/processed/ercot_prices_4episode_15min.csv'),
        '--campaign','provider_v4','--campaign-protocol',str(pub/'extensions/same_provider_weather_v1/protocol_v4_frozen.json')]
    mode={'build':'--build-only','smoke':'--smoke','all':'--all','postprocess':'--postprocess-only'}[a.mode]
    prefill=None
    if a.mode=='all' and a.workers>1:
        spec=importlib.util.spec_from_file_location('parallel_native_prefill',pub/'code/parallel_public_baseline.py')
        module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        prefill=module.main(['--artifact',str(pub),'--output',str(out),'--openmodelica-home',str(a.openmodelica_home),'--workers',str(a.workers)])
        mode='--postprocess-only'
    cmd.append(mode)
    if a.mode in ['all','postprocess']:
        cmd.extend(['--refinement-profiles','2019_aug_Houston_provider_actual','2019_aug_Houston_historical_2017',
                    '2023_sep_Dallas_provider_actual','2023_sep_Dallas_historical_2011'])
    env=os.environ.copy();env['PYTHONHASHSEED']='0'
    log=out/('public_source_'+a.mode+'.log')
    with log.open('w',encoding='utf-8') as stream:
        result=subprocess.run(cmd,stdout=stream,stderr=subprocess.STDOUT,env=env,
            creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    report={'all_passed':result.returncode==0,'mode':a.mode,'source_compilation_claimed':a.mode=='build' and result.returncode==0,
        'command':cmd,'returncode':result.returncode,'artifact':str(pub),'output':str(out),
        'script_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'parallel_prefill_native_executions':prefill['new_native_executions'] if prefill else None,
        'parallel_runtime_immutable':prefill['runtime_all_files_sha_mtime_unchanged'] if prefill else None,
        'scope':'Source-build/implementation check only. Full baseline reproduction is claimed only after --mode all and its comparison/audits pass.'}
    (out/('public_source_'+a.mode+'_report.json')).write_text(json.dumps(report,indent=2)+'\n')
    if result.returncode:raise RuntimeError(log.read_text(errors='replace')[-4000:])
    print(json.dumps({'all_passed':True,'mode':a.mode,'source_compilation_claimed':report['source_compilation_claimed']}))
    return report


if __name__=='__main__':main()
