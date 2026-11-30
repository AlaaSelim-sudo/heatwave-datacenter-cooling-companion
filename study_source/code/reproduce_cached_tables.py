"""Recompute paired statistics and balances from permitted public summary tables.

This is cached-summary verification, not a raw-native simulation or field check.
"""
from __future__ import annotations
import argparse,csv,hashlib,json,math
from pathlib import Path
import numpy as np
import pandas as pd


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--artifact',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args(argv);pub=a.artifact.resolve();folder=pub/'extensions/rigor_revision_v1/results'
    qualified=pub/'extensions/rigor_revision_v1/output_grid_repair_v1/results'
    revision_names={'case_metrics.csv','paired_effects.csv','run_manifest.csv','robustness_summary.csv','numerical_comparison.csv','refinement_metrics.csv','baseline_equivalence.csv','interval_metrics.csv.gz'}
    sources={};checks=0;maximum=0.
    def load(name):
        path=(qualified if qualified.exists() and name in revision_names else folder)/name
        sources[path.relative_to(pub).as_posix()]=hashlib.sha256(path.read_bytes()).hexdigest();return pd.read_csv(path)
    def close(x,y,label):
        nonlocal checks,maximum
        checks+=1;error=abs(float(x)-float(y));maximum=max(maximum,error)
        assert error<=1e-7+1e-10*abs(float(y)),(label,error)
    baseline=load('baseline_case_diagnostics.csv');pairs=load('baseline_pair_diagnostics.csv')
    assert len(baseline)==1332 and len(pairs)==72
    for row in pairs.itertuples():
        g=baseline[baseline.model.eq(row.model)&baseline.event.eq(row.event)&baseline.location.eq(row.location)&baseline.excluded_initial_hours.eq(row.excluded_initial_hours)]
        actual=g[g.reference_type.eq('actual')];hist=g[g.reference_type.eq('historical_reference')]
        assert len(actual)==1 and len(hist)==row.reference_year_count
        for field in ['cooling_MWh','unit_MWh','pump_MWh','fan_MWh','makeup_m3','evaporation_m3','drift_m3','blowdown_m3','inventory_adjusted_losses_m3','cooling_energy_cost_usd']:
            x=float(actual[field].iloc[0]);r=math.fsum(hist[field])/len(hist)
            close(x,getattr(row,field+'_event'),field+' event');close(r,getattr(row,field+'_reference'),field+' reference')
            close(x-r,getattr(row,field+'_difference'),field+' delta');close(100*(x-r)/r,getattr(row,field+'_difference_pct'),field+' percent')
    metrics=load('case_metrics.csv');effects=load('paired_effects.csv');runs=load('run_manifest.csv');plan=load('planned_run_manifest.csv')
    assert len(runs)==len(plan)==450 and runs.status.isin(['success','failed']).all()
    coarse=runs[runs.refined.astype(str).str.lower().eq('false')]
    unevaluable=0
    for row in effects.itertuples():
        statuses=coarse[coarse.config.eq(row.config)&coarse.model.eq(row.model)&coarse.event.eq(row.event)&coarse.location.eq(row.location)]
        g=metrics[metrics.config.eq(row.config)&metrics.model.eq(row.model)&metrics.event.eq(row.event)&metrics.location.eq(row.location)&metrics.excluded_initial_hours.eq(row.excluded_initial_hours)]
        if statuses.status.ne('success').any():
            assert row.status=='unevaluable';unevaluable+=1
            continue
        assert row.status=='success' and len(g)==len(statuses)
        actual=g[g.role.eq('actual')];hist=g[g.role.eq('historical_reference')]
        assert len(actual)==1 and len(hist) in [14,15]
        for field in ['cooling_MWh','unit_MWh','primary_pump_MWh','condenser_pump_MWh','fan_MWh','makeup_m3','total_losses_m3','evaporation_m3','blowdown_m3','cooling_energy_cost_usd']:
            x=float(actual[field].iloc[0]);r=math.fsum(hist[field])/len(hist)
            for suffix,value in [('_actual',x),('_reference_mean',r),('_difference',x-r),('_difference_pct',100*(x-r)/r)]:close(value,getattr(row,field+suffix),field+suffix)
    for data in [baseline,metrics]:
        for row in data.itertuples():
            close(row.cooling_MWh,row.unit_MWh+row.pump_MWh+row.fan_MWh,'component closure')
            loss=row.makeup_m3-(row.final_basin_mass_kg-row.initial_basin_mass_kg)/997
            reported=row.inventory_adjusted_losses_m3 if hasattr(row,'inventory_adjusted_losses_m3') else row.total_losses_m3
            close(loss,reported,'inventory corrected loss')
    cost=load('cost_decomposition.csv')
    for row in cost.itertuples():
        close(row.mean_price_energy_term_usd+row.centered_price_timing_term_usd,row.incremental_cost_usd,'plus timing identity')
    intervals=load('explanatory_pair_intervals.csv')
    for (event,city,model),g in intervals.groupby(['event','location','model']):
        price=g.price_usd_per_mwh.to_numpy();delta=g.cooling_MWh_difference.to_numpy();mean=float(price.mean())
        r=cost[cost.event.eq(event)&cost.location.eq(city)&cost.model.eq(model)&cost.excluded_initial_hours.eq(0)].iloc[0]
        close(float(np.dot(price,delta)),r.incremental_cost_usd,'interval cost')
        close(mean*float(delta.sum()),r.mean_price_energy_term_usd,'mean price term')
        close(float(np.dot(price-mean,delta)),r.centered_price_timing_term_usd,'timing term')
    report={'all_passed':True,'scope':'Public cached-summary arithmetic only; no native process, source fitting or private-file fallback.',
        'checks':checks,'baseline_primary_case_horizons':len(baseline),'baseline_pairs':len(pairs),'revision_pairs':len(effects),
        'unevaluable_pair_horizons_retained':unevaluable,'planned_attempts':len(plan),'failed_planned_attempts':int(runs.status.eq('failed').sum()),
        'maximum_absolute_roundoff_difference':maximum,'source_table_sha256':sources,
        'statistic':'(event total-mean historical total)/mean historical total; never mean individual percentages.',
        'native_executions':0,'script_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:report[k] for k in ['all_passed','checks','baseline_pairs','revision_pairs','unevaluable_pair_horizons_retained','failed_planned_attempts']}))
    return report


if __name__=='__main__':main()
