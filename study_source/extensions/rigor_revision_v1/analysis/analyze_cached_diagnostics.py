"""Read-only diagnostics of the frozen provider baseline, including warmup.

Electricity/water use native cumulative integrals. Tracer is a passive diagnostic
from saved integrated flows and basin mass, with no feedback to the native model.
Saved-output control durations and thermal-rate quadrature are explicitly labeled.
"""
import argparse
import csv
from datetime import datetime,timedelta
import gzip
import hashlib
import io
import json
import math
from pathlib import Path
import sys

RHO=997.;CP=4184.;WARM=10800.
SELECTED={('2019_aug','Dallas'),('2022_jul','Dallas'),('2019_aug','Houston'),('2023_sep','Dallas')}
ELECTRIC={'cooling_MWh':'z_ECooling','unit_MWh':'z_EUnit','pump_MWh':'z_EPumps','fan_MWh':'z_EFans',
          'primary_pump_MWh':'z_EPrimaryPump','condenser_pump_MWh':'z_ECondenserPump'}
WATER={'makeup_m3':'z_EMakeup','evaporation_m3':'z_EEvap','drift_m3':'z_EDrift','blowdown_m3':'z_EBlow'}


def sha(p):
    h=hashlib.sha256()
    with Path(p).open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    return h.hexdigest()


def read(p):return json.loads(Path(p).read_bytes())


def save(p,x):p.write_text(json.dumps(x,indent=2,allow_nan=False)+'\n',encoding='utf-8')


def write_csv(p,rows):
    with p.open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for r in rows for k in r)));w.writeheader();w.writerows(rows)


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--project',type=Path,default=Path(__file__).resolve().parents[3])
    p.add_argument('--baseline-root',type=Path,required=True)
    p.add_argument('--output-root',type=Path)
    a=p.parse_args(argv);project=a.project.resolve();base=a.baseline_root.resolve()
    out=a.output_root or project/'extensions/rigor_revision_v1';results=out/'results';results.mkdir(parents=True,exist_ok=True)
    sys.path.insert(0,str(project/'.deps'))
    import numpy as np
    import pandas as pd
    manifest=read(out/'baseline_manifest.json');assert manifest['all_passed']
    with (out/'baseline/baseline_run_manifest.csv').open(newline='',encoding='utf-8') as f:cache=list(csv.DictReader(f))
    cache=[r for r in cache if '/cases/provider_v4/' in r['native_file'] and float(r['step_s'])==60]
    assert len(cache)==444
    registry_path=base/'extensions/same_provider_weather_v1/processed/profiles.csv'
    registry={r['weather_id']:r for r in pd.read_csv(registry_path,keep_default_na=False).to_dict('records')}
    prices=pd.read_csv(base/'extensions/broader_events_v1/processed/ercot_prices_4episode_15min.csv')
    price={(r.event,r.city,pd.Timestamp(r.interval_start_utc).to_pydatetime()):float(r.price_usd_per_mwh) for r in prices.itertuples()}
    additional=['time','z_BasinVolume','z_BasinMass','z_StoredEnergy','z_ERejected','z_EIT',
        'z_Outdoor','z_RH','z_Pressure','z_WetBulb','z_TowerTarget','z_TowerSpeed','z_WetEnabled',
        'z_BasinTemperature','z_TEvaIn','z_EvaFlow','z_ConFlow','z_Cooling','z_UnitPower','z_Pumps','z_Fans',
        'z_PrimaryPumpPower','z_CondenserPumpPower','z_PrimaryPumpHeat','z_CondenserPumpHeat','z_PumpAmbientHeat',
        'z_MakeupRate','z_EvapRate','z_DriftRate','z_BlowRate','z_QAir','z_HMakeup','z_HLiquidLoss']
    additional += [f'{n}[{j}]' for n in ['z_QEva','z_QCon','z_TEvaOut','z_TConIn','z_TConOut','z_AvailableCapacity','z_ActiveModuleEquivalent','z_SourceModules'] for j in (1,2,3)]
    wanted=set(additional+list(ELECTRIC.values())+list(WATER.values()))
    cases=[];explanatory=[];native_hashes={};tracer_max_coarsening=0.;max_mass_residual=0.;max_heat_residual=0.
    bulk_unphysical=0;bulk_states=0;header=None
    gzpath=results/'baseline_interval_diagnostics.csv.gz'
    # mtime=0 makes the gzip wrapper independent of execution date.
    with gzpath.open('wb') as raw,gzip.GzipFile(fileobj=raw,mode='wb',mtime=0) as zipped,io.TextIOWrapper(zipped,encoding='utf-8',newline='') as text:
        writer=None
        for number,record in enumerate(cache,1):
            native=base/record['native_file'];assert sha(native)==record['native_sha256'];native_hashes[record['native_file']]=record['native_sha256']
            data=pd.read_csv(native,usecols=lambda c:c in wanted).drop_duplicates('time',keep='last')
            t=data.time.to_numpy();assert np.all(np.diff(t)>0) and np.isfinite(data.to_numpy()).all()
            arrays={c:data[c].to_numpy() for c in data};M=arrays.get('z_BasinMass',arrays['z_BasinVolume']*RHO)
            end=float(t[-1]);start_utc=datetime.fromisoformat(record['start_utc']);ref=registry[record['weather_id']]
            def at(col,x):return np.interp(x,t,arrays[col])
            def delta(col,l,r):return float(at(col,r)-at(col,l))
            def trace(indices):
                n=np.empty(len(indices));n[0]=4.
                for k in range(1,len(indices)):
                    i,j=indices[k-1],indices[k];dt=t[j]-t[i]
                    if dt<1e-7:n[k]=n[k-1]*M[i]/M[j];continue
                    incoming=(arrays['z_EMakeup'][j]-arrays['z_EMakeup'][i])/dt
                    liquid_out=((arrays['z_EDrift'][j]-arrays['z_EDrift'][i])+(arrays['z_EBlow'][j]-arrays['z_EBlow'][i]))/dt
                    q=(M[j]-M[i])/dt
                    L=dt/M[i] if q==0 else math.log1p((M[j]-M[i])/M[i])/q
                    g=(liquid_out+q)*L;factor=1. if abs(g)<1e-14 else -math.expm1(-g)/g
                    n[k]=n[k-1]*math.exp(-g)+incoming*L*factor
                return n
            N=trace(np.arange(len(t)));coarse_indices=np.unique(np.r_[np.arange(0,len(t),2),len(t)-1]);coarse=trace(coarse_indices)
            coarsening=float(np.max(np.abs(N[coarse_indices]-coarse)));tracer_max_coarsening=max(tracer_max_coarsening,coarsening)
            assert np.isfinite(N).all() and np.min(N)>0
            edges=np.arange(0,end+1,900.);assert edges[-1]==end
            # Add all scoring boundaries before integrating saved-output rates
            # or threshold duration; this preserves exact phase/crop alignment.
            x=np.unique(np.r_[t,edges]);dx=np.diff(x)
            def rate_integral(col):
                v=np.interp(x,t,arrays[col]);return np.r_[0,np.cumsum((v[:-1]+v[1:])*.5*dx)]
            def below_integral(values,threshold):
                v=np.interp(x,t,values);left=v[:-1];right=v[1:]
                f=np.where((left<=threshold)&(right<=threshold),1.,0.)
                cross=(left<=threshold)!=(right<=threshold)
                ratio=np.divide(threshold-left,right-left,out=np.zeros_like(left),where=right!=left)
                f[cross]=np.where(left[cross]<=threshold,ratio[cross],1-ratio[cross])
                return np.r_[0,np.cumsum(np.clip(f,0,1)*dx)]
            floor=below_integral(arrays['z_WetBulb']+5,299.15)
            fan_sat=below_integral(-arrays['z_TowerSpeed'],-(1-1e-6))
            duty=np.max(np.column_stack([arrays[f'z_ActiveModuleEquivalent[{j}]']/arrays[f'z_SourceModules[{j}]'] for j in (1,2,3)]),axis=1)
            capacity_sat=below_integral(-duty,-(1-1e-6))
            te=np.column_stack([arrays[f'z_TEvaOut[{j}]'] for j in (1,2,3)])
            tc=np.column_stack([arrays[f'z_TConIn[{j}]'] for j in (1,2,3)])
            domain=np.maximum.reduce([np.maximum(278.15-te.min(axis=1),0),np.maximum(te.max(axis=1)-291.15,0),
                                      np.maximum(298.15-tc.min(axis=1),0),np.maximum(tc.max(axis=1)-318.15,0)])
            requested=arrays['z_EvaFlow']*CP*np.maximum(0,arrays['z_TEvaIn']-291.15)
            served=np.column_stack([arrays[f'z_QEva[{j}]'] for j in (1,2,3)]).sum(axis=1)
            unmet=np.maximum(0,requested-served);target_violation=below_integral(-np.max(te-291.15,axis=1),-1e-4)
            # Recorded electrical/water integrals stay authoritative. These
            # rate/state means are explicitly saved-output quadrature only.
            quadrature={c:rate_integral(c) for c in ['z_Outdoor','z_RH','z_Pressure','z_WetBulb','z_TowerTarget','z_TowerSpeed','z_BasinTemperature','z_QAir','z_PrimaryPumpHeat','z_CondenserPumpHeat','z_PumpAmbientHeat']}
            for c in ['z_TConIn[1]','z_TConOut[1]']:quadrature[c]=rate_integral(c)
            wi=.621945*np.minimum(.95*arrays['z_Pressure'],arrays['z_RH']*611.21*np.exp((18.678-(arrays['z_Outdoor']-273.15)/234.5)*(arrays['z_Outdoor']-273.15)/(257.14+arrays['z_Outdoor']-273.15)))/(arrays['z_Pressure']-np.minimum(.95*arrays['z_Pressure'],arrays['z_RH']*611.21*np.exp((18.678-(arrays['z_Outdoor']-273.15)/234.5)*(arrays['z_Outdoor']-273.15)/(257.14+arrays['z_Outdoor']-273.15))))
            ma=2800*np.clip(arrays['z_TowerSpeed'],0,1)*arrays['z_WetEnabled'];valid=ma>1e-8
            hout=1006*(arrays['z_Outdoor']-273.15)+wi*(2501000+1860*(arrays['z_Outdoor']-273.15))+np.divide(arrays['z_QAir'],ma,out=np.zeros_like(ma),where=valid)
            wo=wi+np.divide(arrays['z_EvapRate'],ma,out=np.zeros_like(ma),where=valid)
            to=(hout-wo*2501000)/(1006+wo*1860)
            pv=arrays['z_Pressure']*wo/(.621945+wo);rhout=pv/(611.21*np.exp((18.678-to/234.5)*to/(257.14+to)))
            bad=valid&((rhout>1+1e-6)|(rhout<0));bulk_unphysical+=int(np.sum(bad));bulk_states+=int(np.sum(valid))
            identity=dict(event=record['event'],location=record['location'],model=record['model'],parameter_configuration='baseline',weather_id=record['weather_id'],reference_type=record['reference_type'],reference_year=ref['source_year'] or None,run_status='verified_cached')
            case_interval_costs=[]
            for l,r in zip(edges[:-1],edges[1:]):
                interval=dict(**identity,phase='warmup' if l<WARM else 'scored',native_start_s=l,native_end_s=r,interval_start_utc=(start_utc+timedelta(seconds=float(l-WARM))).isoformat(),interval_hours=.25)
                for field,col in ELECTRIC.items():interval[field]=delta(col,l,r)/3.6e9 if col in arrays else None
                for field,col in WATER.items():interval[field]=delta(col,l,r)/RHO
                m0=float(np.interp(l,t,M));m1=float(np.interp(r,t,M));inventory=(m1-m0)/RHO
                residual=(m1-m0)-RHO*(interval['makeup_m3']-interval['evaporation_m3']-interval['drift_m3']-interval['blowdown_m3'])
                interval.update(initial_basin_mass_kg=m0,final_basin_mass_kg=m1,basin_inventory_change_m3=inventory,
                    inventory_adjusted_losses_m3=interval['makeup_m3']-inventory,water_loss_components_m3=interval['evaporation_m3']+interval['drift_m3']+interval['blowdown_m3'],
                    mass_residual_kg=residual,passive_N_start=float(np.interp(l,t,N)),passive_N_end=float(np.interp(r,t,N)),
                    floor_condition_fraction=float(np.interp(r,x,floor)-np.interp(l,x,floor))/900,
                    fan_saturation_fraction=float(np.interp(r,x,fan_sat)-np.interp(l,x,fan_sat))/900,
                    capacity_saturation_fraction=float(np.interp(r,x,capacity_sat)-np.interp(l,x,capacity_sat))/900)
                for col,vals in quadrature.items():interval[col+'_mean']=float(np.interp(r,x,vals)-np.interp(l,x,vals))/900
                interval['mean_cooling_MW']=interval['cooling_MWh']/.25
                interval['price_usd_per_mwh']=price[(record['event'],record['location'],start_utc+timedelta(seconds=float(l-WARM)))] if l>=WARM else None
                interval['cooling_cost_usd']=interval['cooling_MWh']*interval['price_usd_per_mwh'] if l>=WARM else None
                if writer is None:header=list(interval);writer=csv.DictWriter(text,fieldnames=header);writer.writeheader()
                writer.writerow(interval)
                if (record['event'],record['location']) in SELECTED:explanatory.append(interval)
                if l>=WARM:case_interval_costs.append((l,interval['cooling_cost_usd']))
            for cut in [0,3,6]:
                l=WARM+cut*3600;duration=end-l;mask=t>=l;row=dict(**identity,excluded_initial_hours=cut,scored_hours=duration/3600)
                for field,col in ELECTRIC.items():row[field]=delta(col,l,end)/3.6e9 if col in arrays else None
                for field,col in WATER.items():row[field]=delta(col,l,end)/RHO
                m0=float(np.interp(l,t,M));m1=float(M[-1]);inventory=(m1-m0)/RHO
                losses=row['evaporation_m3']+row['drift_m3']+row['blowdown_m3'];residual=(m1-m0)-RHO*(row['makeup_m3']-losses)
                heat=(delta('z_EIT',l,end)+delta('z_ECooling',l,end)-delta('z_ERejected',l,end)-delta('z_StoredEnergy',l,end))/(delta('z_EIT',l,end)+delta('z_ECooling',l,end))
                max_mass_residual=max(max_mass_residual,abs(residual));max_heat_residual=max(max_heat_residual,abs(heat))
                assert abs(residual)<.001 and abs(heat)<1e-6
                assert abs(row['cooling_MWh']-row['unit_MWh']-row['pump_MWh']-row['fan_MWh'])<1e-6
                row.update(mean_cooling_MW=row['cooling_MWh']/(duration/3600),peak_cooling_MW=float(arrays['z_Cooling'][mask].max()/1e6),
                    cooling_energy_cost_usd=math.fsum(value for time,value in case_interval_costs if time>=l),
                    initial_basin_mass_kg=m0,final_basin_mass_kg=m1,basin_inventory_change_m3=inventory,
                    inventory_adjusted_losses_m3=row['makeup_m3']-inventory,water_loss_components_m3=losses,mass_residual_kg=residual,
                    mass_residual_relative_to_external_throughput=residual/(RHO*max(row['makeup_m3'],losses)),heat_balance_relative_residual=heat,
                    passive_N_start=float(np.interp(l,t,N)),passive_N_end=float(N[-1]),passive_N_min=float(N[mask].min()),passive_N_max=float(N[mask].max()),
                    passive_N_max_abs_departure_from4=float(np.max(abs(N[mask]-4))),passive_N_warmup_min=float(N[t<=WARM].min()),passive_N_warmup_max=float(N[t<=WARM].max()),
                    tracer_native_vs120s_coarsening_max_abs=coarsening,
                    floor_condition_fraction=float(floor[-1]-np.interp(l,x,floor))/duration,
                    fan_saturation_fraction=float(fan_sat[-1]-np.interp(l,x,fan_sat))/duration,
                    capacity_saturation_fraction=float(capacity_sat[-1]-np.interp(l,x,capacity_sat))/duration,
                    target_excess_max_K=float(np.maximum(te[mask]-291.15,0).max()),target_violation_fraction=float(target_violation[-1]-np.interp(l,x,target_violation))/duration,
                    unmet_water_cooling_proxy_max_W=float(unmet[mask].max()),served_evaporator_heat_min_MW=float(served[mask].min()/1e6),
                    actual_condenser_in_min_C=float(arrays['z_TConIn[1]'][mask].min()-273.15),actual_condenser_in_max_C=float(arrays['z_TConIn[1]'][mask].max()-273.15),
                    actual_condenser_out_min_C=float(arrays['z_TConOut[1]'][mask].min()-273.15),actual_condenser_out_max_C=float(arrays['z_TConOut[1]'][mask].max()-273.15),
                    actual_evaporator_out_min_C=float(te[mask].min()-273.15),actual_evaporator_out_max_C=float(te[mask].max()-273.15),
                    source_table_domain_excess_max_K=float(domain[mask].max()),recorded_domain_violation_count=int(np.sum(domain[mask]>1e-4)),
                    basin_temperature_min_C=float(arrays['z_BasinTemperature'][mask].min()-273.15),basin_temperature_max_C=float(arrays['z_BasinTemperature'][mask].max()-273.15),
                    wet_enabled_min=float(arrays['z_WetEnabled'][mask].min()),separate_pump_electricity_available='z_EPrimaryPump' in arrays,
                    equivalent_air_state_supersaturated_recorded_fraction=float(np.sum(bad[mask])/max(1,np.sum(valid[mask]))))
                cases.append(row)
            if number%50==0:print('Diagnosed cached case',number,'of',len(cache),flush=True)
    write_csv(results/'baseline_case_diagnostics.csv',cases)
    fields=list(ELECTRIC)+list(WATER)+['inventory_adjusted_losses_m3','water_loss_components_m3','basin_inventory_change_m3','cooling_energy_cost_usd','floor_condition_fraction','fan_saturation_fraction','capacity_saturation_fraction','passive_N_start','passive_N_end']
    pairs=[]
    for event,city,model,cut in sorted(set((r['event'],r['location'],r['model'],r['excluded_initial_hours']) for r in cases)):
        group=[r for r in cases if (r['event'],r['location'],r['model'],r['excluded_initial_hours'])==(event,city,model,cut)]
        actual=next(r for r in group if r['reference_type']=='actual');hist=[r for r in group if r['reference_type']=='historical_reference']
        row=dict(event=event,location=city,model=model,parameter_configuration='baseline',excluded_initial_hours=cut,scored_hours=actual['scored_hours'],reference_year_count=len(hist),reference_definition='mean of separately simulated historical totals')
        for field in fields:
            mean=math.fsum(r[field] for r in hist)/len(hist) if actual[field] is not None else None
            row[field+'_event']=actual[field];row[field+'_reference']=mean;row[field+'_difference']=actual[field]-mean if mean is not None else None
            row[field+'_difference_pct']=100*(actual[field]-mean)/mean if mean not in [None,0] else None
        bound=abs(actual['mass_residual_kg'])+math.fsum(abs(r['mass_residual_kg']) for r in hist)/len(hist)
        row['paired_water_residual_bound_kg']=bound
        row['residual_bound_relative_to_loss_difference']=bound/abs(RHO*row['inventory_adjusted_losses_m3_difference']) if row['inventory_adjusted_losses_m3_difference'] else None
        sign=lambda value:(value>0)-(value<0)
        row['withdrawal_and_inventory_adjusted_loss_sign_agree']=sign(row['makeup_m3_difference'])==sign(row['inventory_adjusted_losses_m3_difference'])
        row['passive_N_scoring_initial_state_spread']=max(r['passive_N_start'] for r in group if r['reference_type'] in ['actual','historical_reference'])-min(r['passive_N_start'] for r in group if r['reference_type'] in ['actual','historical_reference'])
        pairs.append(row)
    write_csv(results/'baseline_pair_diagnostics.csv',pairs)
    # Four explanatory cases: actual interval versus aligned historical mean.
    small=[];groups={}
    for r in explanatory:
        if r['phase']!='scored' or r['reference_type'] not in ['actual','historical_reference']:continue
        groups.setdefault((r['event'],r['location'],r['model'],r['interval_start_utc']),[]).append(r)
    interval_fields=[f for f in header if f in fields or f.endswith('_mean') or f in ['mean_cooling_MW','passive_N_start','passive_N_end']]
    for (event,city,model,time),group in sorted(groups.items()):
        actual=next(r for r in group if r['reference_type']=='actual');hist=[r for r in group if r['reference_type']=='historical_reference']
        row=dict(event=event,location=city,model=model,interval_start_utc=time,price_usd_per_mwh=actual['price_usd_per_mwh'])
        for field in interval_fields:
            mean=math.fsum(r[field] for r in hist)/len(hist) if actual[field] is not None else None
            row[field+'_event']=actual[field];row[field+'_reference']=mean;row[field+'_difference']=actual[field]-mean if mean is not None else None
        small.append(row)
    write_csv(results/'explanatory_pair_intervals.csv',small)
    report=dict(all_passed=True,native_execution_count=0,primary_cases=len(cache),run_horizon_rows=len(cases),paired_horizon_rows=len(pairs),
        maximum_absolute_mass_residual_kg=max_mass_residual,maximum_absolute_relative_heat_residual=max_heat_residual,
        water_residual_definition='M_end-M_start-integral(makeup-evaporation-drift-blowdown)dt',water_density_kg_m3=RHO,
        inventory_adjusted_loss_definition='makeup_volume-(M_end-M_start)/997',
        tracer=dict(initialization='S(0)=4*M(0),includingthefull3hactual-weatherwarmup;makeupconcentrationnormalizedto1',
            equation='dS/dt=makeup_rate-(S/M)*(drift_rate+blowdown_rate);N_passive=S/M',
            integration='Exact linear ODE step for interval-average native cumulative makeup/liquid-outflow and linear saved basin mass. No physical feedback. Diagnostic only; the native N=4 blowdown law has no dissolved-solids state.',
            maximum_N_difference_after_coarsening_to_approximately120s=tracer_max_coarsening,
            inference='This coarsening checks the passive postprocessor approximation, not native solver convergence or a concentration controller.'),
        control_duration_method='Time weighted under piecewise linear interpolation of saved states; floor is wetbulb+5K<=26C, distinct from actual condenser or basin temperature. Fan saturation y>=1-1e-6; capacity duty>=1-1e-6; target violation>1e-4K.',
        service_definition='Requested-water-cooling proxy=mEva*4184*max(TEvaIn-18C,0); compare sumQEva and actualTEvaOut. This does not predict server throughput or rack temperature.',
        component_availability=('Separate primary/condenser pump electrical energies are exported as native cumulative integrals.' if all(r['separate_pump_electricity_available'] for r in cases) else
            'Separate primary/condenser pump electrical energy is unavailable in some or all saved files and remains null there. Pump-to-water heat is not relabeled electricity.'),
        air_partition=dict(equivalent_bulk_air_states=bulk_states,supersaturated_equivalent_states=bulk_unphysical,
            meaning='Air outlet humidity/enthalpy can be inferred algebraically from QAir/mDryAir and evaporation/mDryAir. This is not a directly exported outlet state; supersaturation is explicitly checked. No unqualified sensible-versus-latent conclusion is made.'),
        native_sha256=native_hashes,baseline_manifest_sha256=sha(out/'baseline_manifest.json'),script_sha256=sha(__file__),
        outputs={name:sha(results/name) for name in ['baseline_case_diagnostics.csv','baseline_pair_diagnostics.csv','baseline_interval_diagnostics.csv.gz','explanatory_pair_intervals.csv']})
    save(results/'baseline_diagnostics_quality.json',report)
    print(json.dumps({k:report[k] for k in ['all_passed','primary_cases','run_horizon_rows','paired_horizon_rows','maximum_absolute_mass_residual_kg','maximum_absolute_relative_heat_residual']}))
    return report


if __name__=='__main__':main()
