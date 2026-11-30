"""Isolated, resumable instrumentation/sensitivity revision. Never edits baseline.

Portable replay accepts explicit input registry, price/catalog files and frozen
runtime; source-only rebuild accepts --physical-source, --scaffold-root,
--buildings-package and --openmodelica-home. The frozen protocol is immutable.
"""
from __future__ import annotations
import argparse, hashlib, importlib.util, json, os, re, shutil, subprocess, sys, time
from pathlib import Path
import xml.etree.ElementTree as ET
import numpy as np
import pandas as pd

HERE=Path(__file__).resolve().parent
PROJECT=HERE.parents[2]
GROUPS={('2019_aug','Dallas'),('2022_jul','Dallas'),('2019_aug','Houston'),('2023_sep','Dallas')}
REFINE_IDS=['2023_sep_Dallas_provider_actual','2023_sep_Dallas_historical_2011',
            '2019_aug_Houston_provider_actual','2019_aug_Houston_historical_2017']
MODELS={'manufacturer_map':0,'nominal_fitted_carnot':1,'common_training_carnot':1}
OUTPUT_FILTER='(z_.*|tower[.]core[.]IQAir|tower[.]core[.]IQLoop|tower[.]core[.]IHLiquidLoss|tower[.]core[.]IHMakeup)'
CONFIGS=[('baseline','manufacturer_map',2.4e6,26.),('baseline','nominal_fitted_carnot',2.4e6,26.),
         ('fan_lower','manufacturer_map',1.8e6,26.),('fan_higher','manufacturer_map',3e6,26.),
         ('floor_lower','manufacturer_map',2.4e6,25.5),('floor_higher','manufacturer_map',2.4e6,27.),
         ('baseline','common_training_carnot',2.4e6,26.)]
REFINE_CONFIGS={('baseline','manufacturer_map'),('floor_lower','manufacturer_map'),
                ('floor_higher','manufacturer_map'),('baseline','common_training_carnot')}

def sha(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda:stream.read(1048576),b''):h.update(block)
    return h.hexdigest()

def save(path,value):
    Path(path).parent.mkdir(parents=True,exist_ok=True)
    Path(path).write_text(json.dumps(value,indent=2,allow_nan=False,default=lambda x:x.item() if isinstance(x,np.generic) else str(x))+'\n',encoding='utf-8')

def helper(root):
    path=root/'code/legacy_probe_helpers.py'
    spec=importlib.util.spec_from_file_location('revision_helpers',path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    module.MODELS=MODELS
    return module

def fits(catalog):
    data=pd.read_csv(catalog)
    points=data[data.unit.eq('30XW-P1012') & data.boundary.eq('gross_excludes_pump_correction') & data.evaporator_leaving_C.eq(18)].sort_values('condenser_entering_C')
    assert len(points)==5
    te=291.15-2
    reference=points[points.condenser_entering_C.eq(30)].iloc[0]
    nominal_cop=float(reference.EER_kW_per_kW)
    nominal=nominal_cop*(303.15+5+2-te)/te
    train=points[points.condenser_entering_C.isin([25,35,45])]
    terms=train.EER_kW_per_kW.to_numpy()*(train.condenser_entering_C.to_numpy()+273.15+5+2-te)/te
    common=float(np.sum(terms**2)/np.sum(terms))
    assert abs(nominal-.5185543835379561)<1e-12 and abs(common-.5500555513411715)<1e-12
    return {'nominal_eta':float(nominal),'nominal_COP':nominal_cop,'common_training_eta':common,
            'common_training_nominal_COP':float(common*te/(303.15+5+2-te)),
            'objective':'minimize sum((P_pred/P_source-1)^2); alpha=1/eta=sum(r)/sum(r*r)',
            'training_condenser_in_C':[25,35,45],'heldout_condenser_in_C':[30,40],
            'source_rows':points.to_dict('records')}

def prepare(args):
    root=args.root;root.mkdir(parents=True,exist_ok=True)
    (root/'code').mkdir(exist_ok=True);(root/'scaffold').mkdir(exist_ok=True)
    original=args.project/'analysis/run_chiller_structure_probe.py'
    copied=root/'code/legacy_probe_helpers.py'
    if not copied.exists():shutil.copy2(original,copied)
    H=helper(root)
    if (root/'protocol_frozen.json').exists():
        declared=json.loads((root/'protocol_frozen.json').read_text())
        assert declared['version']==2
        paths={'registry':args.profiles_csv,'prices':args.price_csv,'catalog':args.manufacturer_csv,
               'physical_source':args.physical_source,'legacy_helpers':copied,
               'component_scaffold':root/'scaffold/HeatwaveTabularChiller.mo',
               'wrapper_scaffold':root/'scaffold/RatedBankCampus.template.mo'}
        assert all(sha(path)==declared['input_hashes'][name] for name,path in paths.items()),'Frozen input/source mismatch'
        assert fits(args.manufacturer_csv)==declared['fits']
        return declared,H
    source=args.scaffold_root/'HeatwaveTabularChiller.mo'
    text=source.read_text().replace('    final parameter Real sourceQReference=',
        '    parameter Real etaCalibration=1 annotation(Evaluate=false);\n    final parameter Real sourceQReference=')
    text=text.replace('final parameter Real etaCarnotFullModule=(sourceQReference/sourcePReference)*',
                      'final parameter Real etaCarnotFullModule=etaCalibration*(sourceQReference/sourcePReference)*')
    assert text!=source.read_text()
    component=root/'scaffold/HeatwaveTabularChiller.mo'
    wrapper=root/'scaffold/RatedBankCampus.template.mo'
    template=(args.scaffold_root/'RatedBankCampus.template.mo').read_text()
    template=template.replace('  parameter Real qTable', '  parameter Real etaCalibration=1 annotation(Evaluate=false);\n  parameter Real qTable')
    template=template.replace('each powerModel=powerModel,','each powerModel=powerModel,each etaCalibration=etaCalibration,')
    additions='''  output Real z_PrimaryPumpPower=primaryPump.P;
  output Real z_CondenserPumpPower=condenserPump.P;
  output Real z_BasinMass=tower.core.M;
  output Real z_DryAirFlow=tower.core.mDryAir;
  output Real z_AirInHumidityRatio=tower.core.wIn;
  output Real z_AirInEnthalpy=MCSCUSWaterPhysics.airEnthalpy(z_Outdoor,tower.core.wIn);
  output Real z_EffectiveTransferTemperature=tower.core.TEffective;
  output Real z_EffectiveSaturatedHumidityRatio=tower.core.wSatEffective;
  output Real z_TowerUAEffective=tower.core.UAEffective;
  output Real z_TowerNTU=tower.core.NTU;
  output Real z_TowerEffectiveness=tower.core.effectiveness;
  output Real z_QLoop=tower.core.QLoop;
  output Real z_TowerIn=tower.core.TIn;
  output Real z_FloorActive=if z_WetBulb+5<=towerFloor then 1 else 0;
  output Real z_FanSaturated=if z_TowerSpeed>=1-1e-8 then 1 else 0;
  output Real z_CapacitySaturated=if max(z_QEva./z_AvailableCapacity)>=1-1e-6 then 1 else 0;
  output Real z_RequestedWaterCooling_W=z_EvaFlow*cp*max(z_TEvaIn-291.15,0);
  output Real z_RequiredBoundaryCooling_W=bankHeat+z_PrimaryPumpHeat;
  output Real z_ServedCooling_W=sum(z_QEva);
  output Real z_UnmetCooling_W=max(0,z_RequestedWaterCooling_W-z_ServedCooling_W);
  output Real z_TargetViolation=if max(abs(z_TEvaOut-fill(291.15,3)))>1e-4 then 1 else 0;
  output Real z_EPrimaryPump(start=0,fixed=true);
  output Real z_ECondenserPump(start=0,fixed=true);
  output Real z_IFloorActive(start=0,fixed=true);
  output Real z_IFanSaturated(start=0,fixed=true);
  output Real z_ICapacitySaturated(start=0,fixed=true);
  output Real z_ITargetViolation(start=0,fixed=true);
  output Real z_EUnmet(start=0,fixed=true);
  output Real z_EServedCooling(start=0,fixed=true);
  output Real z_ERequestedCooling(start=0,fixed=true);
'''
    template=template.replace('\nequation\n','\n'+additions+'equation\n')
    template=template.replace('end RatedBankCampus;', '''  der(z_EPrimaryPump)=z_PrimaryPumpPower;
  der(z_ECondenserPump)=z_CondenserPumpPower;
  der(z_IFloorActive)=z_FloorActive;
  der(z_IFanSaturated)=z_FanSaturated;
  der(z_ICapacitySaturated)=z_CapacitySaturated;
  der(z_ITargetViolation)=z_TargetViolation;
  der(z_EUnmet)=z_UnmetCooling_W;
  der(z_EServedCooling)=z_ServedCooling_W;
  der(z_ERequestedCooling)=z_RequestedWaterCooling_W;
end RatedBankCampus;''')
    for target,value in [(component,text),(wrapper,template)]:
        if target.exists():assert target.read_text()==value,'Frozen scaffold cannot change'
        else:target.write_text(value,encoding='utf-8')
    registry=pd.read_csv(args.profiles_csv,keep_default_na=False)
    selected=registry[[((r.event,r.location) in GROUPS) and r.role in ('actual','historical_reference') for r in registry.itertuples()]]
    assert len(selected)==62
    protocol={'version':2,'created_utc':pd.Timestamp.now(tz='UTC').isoformat(),
      'implementation_amendment':'Before ANY native outcome: OMC classified derived eta as non-changeable; expose independent etaCalibration(default1) applied equally to all banks. Physical controls, fits, scenarios and gates unchanged. Preserve first frozen protocol/build/source.',
      'previous_protocol_sha256':sha(root/'protocol_v1_frozen.json') if (root/'protocol_v1_frozen.json').exists() else None,
      'scope':'Approved bounded rigor revision of active rated-flow bank, not original mixed-hall model.',
      'selected_city_periods':sorted([list(x) for x in GROUPS]),'weather_ids':selected.weather_id.tolist(),
      'warmup':'3h actual first weather within every config/model/pair, excluded; no startup retuning',
      'configurations':[dict(config=c,equipment_model=m,fan_nominal_W=f,tower_floor_C=t) for c,m,f,t in CONFIGS],
      'bounds_meaning':'Author-proposed engineering scenarios, not measured uncertainty or confidence bounds. Available unit tower benchmark does not establish campus fan input uncertainty; retain proposed bounds without calibration.',
      'fits':fits(args.manufacturer_csv),'primary_expected':434,'refinement_expected':16,
      'refinement_weather_ids':REFINE_IDS,'refinement_configurations':sorted([list(x) for x in REFINE_CONFIGS]),
      'solver':{'method':'dassl','primary_relative_tolerance':1e-7,'primary_max_internal_step_s':60,
                'refined_relative_tolerance':1e-9,'refined_max_internal_step_s':15,'output_interval_s_both':60,
                'absolute_tolerance':'Native DASSL vector mechanism; inspect solver diagnostic logs and initXML nominal states; no independent global absolute-tolerance override claimed.'},
      'equivalence_acceptance':{'relative_integrals':2e-5,'maximum_temperature_difference_K':.005},
      'refinement_acceptance':{'relative_integrals':.002,'sampled_peak_temperature_difference_K':.02},
      'service':{'evaporator_target_C':18,'target_deviation_tolerance_K':1e-4,'unmet_heat_tolerance_W':1,
                 'capacity_margin_tolerance_W':1,'temperature_domain_roundoff_K':1e-4},
      'report_all_horizons_excluded_initial_hours':[0,3,6],
      'failures':'Keep every failed native/log and explicit status; do not clip/extrapolate or change other parameters. A failed constituent means that configuration historical-mean effect is unevaluable.',
      'scope_limits':'Map-only fan/floor screen does not establish robustness of model-form gaps to those controls. Common-training Carnot is calibration sensitivity, not nominal-matched model-form contrast.',
      'input_hashes':{'registry':sha(args.profiles_csv),'prices':sha(args.price_csv),'catalog':sha(args.manufacturer_csv),
                     'physical_source':sha(args.physical_source),'legacy_helpers':sha(copied),
                     'component_scaffold':sha(component),'wrapper_scaffold':sha(wrapper)},
      'baseline_reference':'Validated H9 fresh provider_v4; values are equivalence checks, never tuning targets.'}
    protocol_path=root/'protocol_frozen.json'
    if protocol_path.exists():
        old=json.loads(protocol_path.read_text());protocol['created_utc']=old['created_utc'];assert old==protocol,'Frozen protocol mismatch'
    else:save(protocol_path,protocol)
    return protocol,H

def build(args,H):
    runtime=args.root/'runtime'
    if (runtime/'build_manifest.json').is_file():
        data=json.loads((runtime/'build_manifest.json').read_text())
        assert all(sha(runtime/name)==value for name,value in data['files'].items())
        return runtime,data
    if args.frozen_runtime:
        origin=args.frozen_runtime
        if (origin/'runtime').is_dir():origin=origin/'runtime'
        shutil.copytree(origin,runtime,dirs_exist_ok=True)
        return build(args,H)
    work=args.compile_workdir;work.mkdir(parents=True,exist_ok=True)
    build_args=argparse.Namespace(frozen_runtime=None,rebuild=False,postprocess_only=False,
       manufacturer_csv=args.manufacturer_csv,physical_source=args.physical_source,
       scaffold_root=args.root/'scaffold',buildings_package=args.buildings_package,openmodelica_home=args.openmodelica_home)
    built,manifest=H.build(build_args,work,args.root/'protocol_frozen.json')
    shutil.copytree(built,runtime,dirs_exist_ok=True)
    shutil.copytree(work/'source_snapshot',args.root/'source',dirs_exist_ok=True)
    variables={x.get('name'):x for x in ET.parse(runtime/'RatedWaterBank_init.xml').getroot().iter('ScalarVariable')}
    required=['tower.PFanNominal','towerFloor','etaCalibration']
    assert all(variables[x].get('isValueChangeable')=='true' for x in required),{x:variables[x].attrib for x in required}
    save(args.root/'runtime_override_audit.json',{x:variables[x].attrib for x in required})
    states=[]
    for name,variable in variables.items():
        if variable.get('classType')=='rSta':
            real=variable.find('Real');nominal=float(real.get('nominal','1'))
            states.append({'state':name,'nominal':nominal,'primary_atol':1e-7*max(abs(nominal),1e-32),
                           'refined_atol':1e-9*max(abs(nominal),1e-32),'xml_real_attributes':dict(real.attrib)})
    save(args.root/'solver_state_tolerances.json',{'method':'dassl','formula':'atol_i=rtol*max(abs(nominal_i),1e-32)',
         'source':'OpenModelica v1.27.1 dassl.c pinned under data/solver_provenance','states':states,
         'primary_max_internal_step_s':60,'refined_max_internal_step_s':15,'same_output_interval_s':60})
    return runtime,manifest

def case_run(args,H,protocol,runtime,manifest,record,configuration,refined=False):
    config,model,fan,floor=configuration;tol=1e-9 if refined else 1e-7;maxstep=15 if refined else 60
    folder=args.root/'cases'/config/model/(record['weather_id']+('_refined' if refined else ''))
    folder.mkdir(parents=True,exist_ok=True)
    end=H.weather_table(folder,record)
    controls={'weatherFile':(folder/'weather.txt').as_posix(),'powerModel':MODELS[model],'bankHeat':60e6,
              'towerFloor':floor+273.15,'tower.PFanNominal':fan}
    eta=protocol['fits']['common_training_eta' if model=='common_training_carnot' else 'nominal_eta']
    controls['etaCalibration']=eta/protocol['fits']['nominal_eta']
    override=folder/'override.txt';override.write_text('\n'.join(f'{k}={v}' for k,v in controls.items())+'\n')
    settings={k:record[k] for k in ['event','location','weather_id','role','actual_weather_id']}
    settings.update(config=config,model=model,source_year=record.get('source_year',''),step_s=60,tolerance=tol,
        max_internal_step_s=maxstep,solver='dassl',end_s=end,scored_hours=len(record['frame']),
        output_filter=OUTPUT_FILTER,
        start_utc=record['frame'].time_utc.iloc[0].isoformat(),controls=controls,
        weather_sha256=sha(folder/'weather.txt'),source_weather_sha256=record['source_weather_sha256'],
        runtime_sha256=manifest['files']['RatedWaterBank.exe'],protocol_sha256=sha(args.root/'protocol_frozen.json'))
    fingerprint=hashlib.sha256(json.dumps(settings,sort_keys=True).encode()).hexdigest();settings['input_fingerprint']=fingerprint
    native=folder/'native.csv';complete=folder/'completed.json'
    old=json.loads(complete.read_text()) if complete.exists() else {}
    reused=native.is_file() and old.get('input_fingerprint')==fingerprint and old.get('native_sha256')==sha(native)
    if reused and old.get('status')=='failed' and not args.retry_failed:
        raise RuntimeError('Retained failed native (no automatic retry): '+str(folder))
    save(folder/'settings.json',settings)
    if not reused or (old.get('status')=='failed' and args.retry_failed):
        if args.postprocess_only:raise RuntimeError('Missing matching cached case: '+str(folder))
        if native.exists():shutil.copy2(native,folder/f'previous_native_{time.time_ns()}.csv')
        command=[str(runtime/'RatedWaterBank.exe'),'-overrideFile='+str(override),f'-stopTime={end}',
                 '-stepSize=60',f'-tolerance={tol}',f'-maxStepSize={maxstep}','-s=dassl',
                 '-lv=LOG_STATS,LOG_SOLVER','-variableFilter='+OUTPUT_FILTER,'-r='+str(native)]
        if args.pilot:command[-3]='-lv=LOG_STATS,LOG_SOLVER,LOG_SOLVER_V,LOG_DASSL'
        elif refined:command[-3]='-lv=LOG_STATS,LOG_SOLVER,LOG_DASSL'
        command.append('-outputPath='+str(folder.resolve()))
        save(folder/'command.json',command);started=time.monotonic()
        with (folder/'native.log').open('w') as stream:
            result=subprocess.run(command,cwd=runtime,env=H.env(args.openmodelica_home),stdout=stream,
                                  stderr=subprocess.STDOUT,creationflags=H.NO_WINDOW,timeout=180)
        log=(folder/'native.log').read_text(errors='replace').lower()
        success=result.returncode==0 and 'simulation finished successfully' in log and not any(x in log for x in ['unknown override','not possible to override'])
        save(complete,{'input_fingerprint':fingerprint,'native_sha256':sha(native) if native.exists() else None,
                      'status':'success' if success else 'failed','returncode':result.returncode,'walltime_s':time.monotonic()-started})
        if not success:raise RuntimeError('Native execution failed: '+str(folder))
    return {'folder':folder,'native':native,'settings':settings,'reused':reused}

def extra_metrics(case,rows,quarter):
    data=pd.read_csv(case['native']);unique=data.drop_duplicates('time',keep='last');settings=case['settings']
    expected_eta=settings['controls']['etaCalibration']*.5185543835379561
    assert max(float(abs(data[f'z_EtaFit[{i}]']-expected_eta).max()) for i in (1,2,3))<1e-12,'Calibration control echo'
    log=(case['folder']/'native.log').read_text(errors='replace')
    assert f'maximum step size {settings["max_internal_step_s"]:g}' in log,'Internal maximum-step control not echoed'
    assert 'Configuration of the dassl code' in log,'DASSL method not echoed'
    last_steps=[float(x) for x in re.findall(r'step size used on last successful step:\s*([+0-9.eE-]+)',log)]
    if last_steps:assert max(last_steps)<=settings['max_internal_step_s']*(1+1e-6),'Observed solver step exceeds control'
    save(case['folder']/'solver_step_diagnostics.json',{'maximum_step_control_echoed':True,
        'configured_maximum_internal_step_s':settings['max_internal_step_s'],
        'observed_logged_successful_last_steps':len(last_steps),
        'maximum_observed_logged_internal_step_s':max(last_steps) if last_steps else None,
        'interpretation':'LOG_DASSL records last successful internal step at solver return; explicit runtime maximum constraint applies to every internal step. No internal-step trace claimed where logging disabled.'})
    for column in ['tower.core.IQAir','tower.core.IQLoop','tower.core.IHLiquidLoss','tower.core.IHMakeup']:
        assert column in data,'Required native tower energy counter missing: '+column
    def at(column,t):return np.interp(t,unique.time,unique[column])
    def diff(column,a,b):return float(at(column,b)-at(column,a))
    quarter['config']=settings['config'];quarter['role']=settings['role'];quarter['source_year']=settings['source_year'];quarter['status']='success'
    edges=10800+np.arange(len(quarter)+1)*900
    for name,column,scale in [('primary_pump_MWh','z_EPrimaryPump',3.6e9),('condenser_pump_MWh','z_ECondenserPump',3.6e9),
             ('makeup_m3','z_EMakeup',997),('evaporation_m3','z_EEvap',997),('drift_m3','z_EDrift',997),('blowdown_m3','z_EBlow',997)]:
        quarter[name]=np.diff(at(column,edges))/scale
    quarter['interval_end_utc']=quarter.interval_start_utc+pd.Timedelta(minutes=15)
    for row in rows:
        a=10800+row['excluded_initial_hours']*3600;b=settings['end_s'];duration=b-a;score=data[data.time.between(a,b)]
        row.update(config=settings['config'],source_year=settings['source_year'],status='success',solver='dassl',
                   relative_tolerance=settings['tolerance'],output_interval_s=60,max_internal_step_s=settings['max_internal_step_s'])
        row['primary_pump_MWh']=diff('z_EPrimaryPump',a,b)/3.6e9;row['condenser_pump_MWh']=diff('z_ECondenserPump',a,b)/3.6e9
        assert abs(row['pump_MWh']-row['primary_pump_MWh']-row['condenser_pump_MWh'])<1e-6
        row['mean_cooling_MW']=row['cooling_MWh']/row['scored_hours']
        row['initial_basin_mass_kg']=float(at('z_BasinMass',a));row['final_basin_mass_kg']=float(at('z_BasinMass',b))
        row['storage_change_kg']=row['final_basin_mass_kg']-row['initial_basin_mass_kg']
        row['total_losses_m3']=row['evaporation_m3']+row['drift_m3']+row['blowdown_m3']
        row['mass_residual_kg']=row['storage_change_kg']-997*(row['makeup_m3']-row['total_losses_m3'])
        row['mass_residual_relative_to_throughput']=row['mass_residual_kg']/max(1,997*row['makeup_m3'])
        for label,column in [('air_heat_gain_MWh','tower.core.IQAir'),('water_loop_heat_to_tower_MWh','tower.core.IQLoop'),
                             ('liquid_loss_enthalpy_MWh','tower.core.IHLiquidLoss'),('makeup_enthalpy_MWh','tower.core.IHMakeup')]:
            row[label]=diff(column,a,b)/3.6e9
        for name,column in [('floor_active_fraction','z_IFloorActive'),('fan_saturation_fraction','z_IFanSaturated'),
                            ('capacity_saturation_fraction','z_ICapacitySaturated'),('temperature_violation_fraction','z_ITargetViolation')]:row[name]=diff(column,a,b)/duration
        row['unmet_cooling_MWh']=diff('z_EUnmet',a,b)/3.6e9
        for prefix,columns in [('evaporator_out',[f'z_TEvaOut[{i}]' for i in (1,2,3)]),
                               ('condenser_in',[f'z_TConIn[{i}]' for i in (1,2,3)]),
                               ('condenser_out',[f'z_TConOut[{i}]' for i in (1,2,3)]),('basin',['z_BasinTemperature']),('tower_target',['z_TowerTarget'])]:
            row['min_'+prefix+'_C']=float(score[columns].to_numpy().min()-273.15)
            row['max_'+prefix+'_C']=float(score[columns].to_numpy().max()-273.15)
        row['maximum_target_deviation_K']=float(np.abs(score[[f'z_TEvaOut[{i}]' for i in (1,2,3)]].to_numpy()-291.15).max())
        row['maximum_unmet_cooling_W']=float(score.z_UnmetCooling_W.max())
        row['served_cooling_MWh']=diff('z_EServedCooling',a,b)/3.6e9
        row['requested_water_cooling_MWh']=diff('z_ERequestedCooling',a,b)/3.6e9
        row['service_definition']='Water-loop18C-target cooling request/served heat, not server throughput or rack service'
        assert row['maximum_unmet_cooling_W']<1 and row['maximum_target_deviation_K']<1e-4,'Water-loop cooling service failed'
    save(case['folder']/'metrics.json',rows)
    quarter.to_csv(case['folder']/'interval_metrics.csv',index=False)
    save(case['folder']/'diagnostics.json',{'all_passed':True,'config':settings['config'],'model':settings['model'],
        'weather_id':settings['weather_id'],'eta_each':expected_eta,'native_sha256':sha(case['native']),
        'solver_configuration_echoed':True,'max_internal_step_s':settings['max_internal_step_s'],
        'effective_air_states_are_bulk_outlet_measurements':False,
        'service_is_water_loop_proxy_not_server_throughput':True})
    return rows,quarter

def baseline_equivalence(rows,baseline):
    compared=[]
    totals=['cooling_MWh','unit_MWh','pump_MWh','fan_MWh','makeup_m3','evaporation_m3','cooling_energy_cost_usd']
    for row in rows:
        old_model={'manufacturer_map':'table_gross','nominal_fitted_carnot':'carnot_one_point_fit'}[row['model']]
        old=baseline[(old_model,row['weather_id'],row['excluded_initial_hours'])]
        item={key:row[key] for key in ['model','weather_id','event','location','excluded_initial_hours']}
        errors={field:(row[field]-old[field])/old[field] for field in totals}
        temperatures={field:row[field]-old[field] for field in ['max_evaporator_out_C','max_condenser_in_C','max_basin_C']}
        item.update({field+'_relative_change':value for field,value in errors.items()})
        item.update({field+'_difference_K':value for field,value in temperatures.items()})
        item.update(max_relative_integral_difference=max(abs(x) for x in errors.values()),
                    max_temperature_difference_K=max(abs(x) for x in temperatures.values()),
                    old_native_sha256=old['native_sha256'],instrumented_native_sha256=row['native_sha256'])
        item['all_passed']=item['max_relative_integral_difference']<=2e-5 and item['max_temperature_difference_K']<=.005
        compared.append(item)
    return compared

def summarize(args,rows,statuses,protocol):
    frame=pd.DataFrame(rows);frame.to_csv(args.root/'results/case_metrics.csv',index=False)
    fields=['cooling_MWh','unit_MWh','primary_pump_MWh','condenser_pump_MWh','fan_MWh','makeup_m3','total_losses_m3','evaporation_m3','blowdown_m3','cooling_energy_cost_usd']
    paired=[]
    for config,model,_,_ in CONFIGS:
        for event,city in sorted(GROUPS):
            expected=[x for x in protocol['weather_ids'] if x.startswith(event+'_'+city+'_')]
            for cut in (0,3,6):
                group=frame[(frame.config==config)&(frame.model==model)&(frame.event==event)&(frame.location==city)&(frame.excluded_initial_hours==cut)] if not frame.empty else frame
                item={'config':config,'model':model,'event':event,'location':city,'excluded_initial_hours':cut,'expected_runs':len(expected),'successful_runs':len(group),'status':'success' if len(group)==len(expected) else 'unevaluable'}
                if item['status']=='success':
                    actual=group[group.role=='actual'].iloc[0];historical=group[group.role=='historical_reference'];item['reference_year_count']=len(historical)
                    for field in fields:
                        baseline=float(historical[field].mean());value=float(actual[field])
                        item.update({field+'_actual':value,field+'_reference_mean':baseline,field+'_difference':value-baseline,field+'_difference_pct':100*(value-baseline)/baseline if baseline else None})
                paired.append(item)
    pd.DataFrame(paired).to_csv(args.root/'results/paired_effects.csv',index=False)
    robust=[]
    for event,city in sorted(GROUPS):
        for cut in (0,3,6):
            selected=[r for r in paired if r['model']=='manufacturer_map' and (r['event'],r['location'],r['excluded_initial_hours'])==(event,city,cut)]
            base=next(r for r in selected if r['config']=='baseline')
            for field in fields:
                valid=[r[field+'_difference_pct'] for r in selected if r['status']=='success']
                baseline=base.get(field+'_difference_pct')
                robust.append({'event':event,'location':city,'excluded_initial_hours':cut,'metric':field,
                    'baseline_effect_pct':baseline,'minimum_evaluable_effect_pct':min(valid) if valid else None,
                    'maximum_evaluable_effect_pct':max(valid) if valid else None,
                    'max_deviation_from_baseline_percentage_points':max(abs(v-baseline) for v in valid) if valid and baseline is not None else None,
                    'all_five_configurations_evaluable':len(valid)==5,'failed_or_unevaluable_configurations':5-len(valid),
                    'sign_stable_among_evaluable':all(v>0 for v in valid) or all(v<0 for v in valid) if valid else False,
                    'range_meaning':'Engineering sensitivity among evaluable settings; not confidence bounds'})
    pd.DataFrame(robust).to_csv(args.root/'results/robustness_summary.csv',index=False)
    pd.DataFrame(statuses).to_csv(args.root/'results/run_manifest.csv',index=False)
    save(args.root/'results/campaign_summary.json',{'all_completed':len(statuses)==450,'primary_expected':434,'refinement_expected':16,
          'status_counts':pd.Series([s['status'] for s in statuses]).value_counts().to_dict(),'case_metric_rows':len(rows),
          'protocol_sha256':sha(args.root/'protocol_frozen.json'),'failures_retained':True,'calibration_labels':protocol['fits']})

def numerical_comparison(args,primary,refined):
    index={(r['config'],r['model'],r['weather_id'],r['excluded_initial_hours']):r for r in primary};rows=[]
    for fine in refined:
        key=tuple(fine[k] for k in ['config','model','weather_id','excluded_initial_hours']);base=index.get(key)
        if base is None:continue
        for field in ['cooling_MWh','unit_MWh','primary_pump_MWh','condenser_pump_MWh','fan_MWh','makeup_m3','evaporation_m3','cooling_energy_cost_usd',
                      'max_evaporator_out_C','min_condenser_in_C','max_condenser_in_C','max_basin_C']:
            difference=fine[field]-base[field];temperature=field.endswith('_C');relative=difference/base[field] if base[field] else 0
            rows.append({'config':key[0],'model':key[1],'weather_id':key[2],'excluded_initial_hours':key[3],'metric':field,
                'primary':base[field],'refined':fine[field],'refined_minus_primary':difference,'relative_change':relative,
                'primary_rtol':1e-7,'refined_rtol':1e-9,'primary_maxStepSize_s':60,'refined_maxStepSize_s':15,
                'output_interval_s_both':60,'all_passed':abs(difference)<=.02 if temperature else abs(relative)<=.002})
    pd.DataFrame(rows).to_csv(args.root/'results/numerical_comparison.csv',index=False)

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);mode=parser.add_mutually_exclusive_group(required=True)
    for name in ['prepare','build','pilot','all','postprocess-only']:mode.add_argument('--'+name,action='store_true')
    parser.add_argument('--project',type=Path,default=PROJECT);parser.add_argument('--root',type=Path,default=HERE.parent)
    parser.add_argument('--profiles-csv',type=Path);parser.add_argument('--price-csv',type=Path);parser.add_argument('--manufacturer-csv',type=Path)
    parser.add_argument('--physical-source',type=Path);parser.add_argument('--scaffold-root',type=Path);parser.add_argument('--buildings-package',type=Path)
    parser.add_argument('--openmodelica-home',type=Path,default=Path(os.environ.get('REPRO_OPENMODELICA_HOME','C:/Program Files/OpenModelica1.27.1-64bit')))
    parser.add_argument('--compile-workdir',type=Path);parser.add_argument('--frozen-runtime',type=Path);parser.add_argument('--baseline-root',type=Path)
    parser.add_argument('--retry-failed',action='store_true');args=parser.parse_args(argv)
    args.project=args.project.resolve();args.root=args.root.resolve();args.compile_workdir=(args.compile_workdir or args.root/'build_work').resolve()
    args.profiles_csv=(args.profiles_csv or args.project/'extensions/same_provider_weather_v1/processed/profiles.csv').resolve()
    args.price_csv=(args.price_csv or args.project/'extensions/broader_events_v1/processed/ercot_prices_4episode_15min.csv').resolve()
    args.manufacturer_csv=(args.manufacturer_csv or args.project/'data/raw/manufacturer/extended/carrier_30XWP_net_gross_tables.csv').resolve()
    args.physical_source=(args.physical_source or args.project/'simulations/chiller_structure_study_v1/source_snapshot/MCSCUSWaterPhysics.mo').resolve()
    args.scaffold_root=(args.scaffold_root or args.project/'simulations/chiller_structure_study_v1/scaffold').resolve()
    args.buildings_package=(args.buildings_package or Path(os.environ.get('BUILDINGS_PACKAGE','dependencies/Buildings/package.mo'))).resolve()
    args.baseline_root=(args.baseline_root or args.root/'baseline').resolve()
    protocol,H=prepare(args)
    if args.prepare:print('Frozen protocol',sha(args.root/'protocol_frozen.json'));return
    runtime,manifest=build(args,H)
    if args.build:print('Frozen runtime',manifest['files']['RatedWaterBank.exe']);return
    records=H.profiles(args,args.root);records=[r for r in records if (r['event'],r['location']) in GROUPS and r['role'] in ('actual','historical_reference')]
    assert len(records)==62
    prices=pd.read_csv(args.price_csv);prices.interval_start_utc=pd.to_datetime(prices.interval_start_utc,utc=True,format='mixed')
    plan=[(c,r,False) for c in CONFIGS for r in records]+[(c,r,True) for c in CONFIGS if c[:2] in REFINE_CONFIGS for r in records if r['weather_id'] in REFINE_IDS]
    if args.pilot:plan=[(CONFIGS[0],next(r for r in records if r['weather_id']=='2023_sep_Dallas_provider_actual'),False)]
    (args.root/'results').mkdir(exist_ok=True);all_rows=[];status=[];intervals=[];fine_rows=[]
    baseline_records=json.loads((args.baseline_root/'results/chiller_structure_probe_metrics_provider_v4.json').read_text())
    baseline={(r['model'],r['weather_id'],r['excluded_initial_hours']):r for r in baseline_records};equivalence=[]
    before=H.native_inventory(args.root)
    for index,(configuration,record,refined) in enumerate(plan,1):
        if index==125 and not args.pilot:
            pd.DataFrame(equivalence).to_csv(args.root/'results/baseline_equivalence.csv',index=False)
            assert len(equivalence)==372 and all(x['all_passed'] for x in equivalence),'Instrumented baseline failed H9 equivalence; varied cases not launched'
        config,model,_,_=configuration
        entry={'config':config,'model':model,'event':record['event'],'location':record['location'],'weather_id':record['weather_id'],'role':record['role'],'source_year':record.get('source_year',''),'refined':refined}
        try:
            case=case_run(args,H,protocol,runtime,manifest,record,configuration,refined)
            values,quarter,hour,audit=H.collect(case,prices)
            values,quarter=extra_metrics(case,values,quarter)
            if configuration[0]=='baseline' and configuration[1] in ('manufacturer_map','nominal_fitted_carnot') and not refined:
                equivalence.extend(baseline_equivalence(values,baseline))
            entry.update(status='success',native_csv=str(case['native']),native_sha256=sha(case['native']),cached=case['reused'])
            if refined:fine_rows.extend(values)
            else:all_rows.extend(values);intervals.append(quarter)
        except Exception as exc:
            entry.update(status='failed',error=f'{type(exc).__name__}: {exc}')
            if args.pilot:save(args.root/'results/pilot_failure.json',entry);raise
        status.append(entry)
        if index%10==0 or index==len(plan):
            pd.DataFrame(status).to_csv(args.root/'results/run_manifest.csv',index=False)
            print(f'{index}/{len(plan)} completed; success={sum(s["status"]=="success" for s in status)} failed={sum(s["status"]=="failed" for s in status)}',flush=True)
    summarize(args,all_rows,status,protocol)
    pd.DataFrame(equivalence).to_csv(args.root/'results/baseline_equivalence.csv',index=False)
    numerical_comparison(args,all_rows,fine_rows)
    if intervals:pd.concat(intervals,ignore_index=True).to_csv(args.root/'results/interval_metrics.csv',index=False)
    pd.DataFrame(fine_rows).to_csv(args.root/'results/refinement_metrics.csv',index=False)
    after=H.native_inventory(args.root)
    save(args.root/'results/postprocessing_preservation.json',{'mode':'postprocess-only' if args.postprocess_only else 'native_execution',
          'all_prior_native_sha_mtime_unchanged':all(after.get(k)==v for k,v in before.items()),'before':before,'after':after})

if __name__=='__main__':main()
