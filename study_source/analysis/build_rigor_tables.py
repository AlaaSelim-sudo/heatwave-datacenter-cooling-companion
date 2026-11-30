"""Bind revision prose, selected tables and claims to completed result files."""
from pathlib import Path
from decimal import Decimal, ROUND_CEILING
import argparse, csv, hashlib, json
import numpy as np
import pandas as pd

ROOT=Path(__file__).resolve().parents[1]
EXT=ROOT/'extensions/rigor_revision_v1';PAPER=ROOT/'manuscript/rigor_revision_v1'
CASES=[('2019_aug','Dallas','Dallas 2019','Dal 2019'),('2019_aug','Houston','Houston 2019','Hou 2019'),('2022_jul','Dallas','Dallas 2022','Dal 2022'),('2023_sep','Dallas','Dallas 2023','Dal 2023')]

def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def fmt(x,d=2):
    value=float(x)
    if abs(value)<.5*10**(-d):value=0.
    return f'{value:,.{d}f}'
def upper(x,d=3):
    unit=Decimal(10)**(-d)
    return str(Decimal(str(abs(float(x)))).quantize(unit,rounding=ROUND_CEILING))
def cell(frame,event,city,model='manufacturer_map',config='baseline'):
    rows=frame[frame.event.eq(event)&frame.location.eq(city)&frame.model.eq(model)&frame.config.eq(config)]
    assert len(rows)==1,(event,city,model,config)
    return rows.iloc[0]

def main(argv=None):
    global ROOT,EXT,PAPER
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data-root',type=Path,default=ROOT)
    parser.add_argument('--paper-root',type=Path)
    parser.add_argument('--revision-results',type=Path,help='Qualified revision tables; baseline audit tables remain under the data root.')
    parser.add_argument('--claim-evidence-output',type=Path,help='Write the claim index here rather than under the data root.')
    args=parser.parse_args(argv)
    ROOT=args.data_root.resolve();EXT=ROOT/'extensions/rigor_revision_v1'
    PAPER=(args.paper_root or ROOT/'manuscript/rigor_revision_v1').resolve()
    revision=(args.revision_results or EXT/'results').resolve()
    summary=json.loads((revision/'campaign_summary.json').read_text());assert summary['all_completed'],'Partial campaigns cannot populate final prose'
    paired=pd.read_csv(revision/'paired_effects.csv');paired=paired[paired.excluded_initial_hours.eq(0)]
    robust=pd.read_csv(revision/'robustness_summary.csv');robust=robust[robust.excluded_initial_hours.eq(0)]
    case=pd.read_csv(revision/'case_metrics.csv');case=case[case.excluded_initial_hours.eq(0)]
    retained=pd.read_csv(EXT/'results/baseline_pair_diagnostics.csv');retained=retained[retained.excluded_initial_hours.eq(0)&retained.model.eq('table_gross')]
    quality=json.loads((EXT/'results/baseline_diagnostics_quality.json').read_text());assert quality['all_passed']
    old_case=pd.read_csv(EXT/'results/baseline_case_diagnostics.csv');old_case=old_case[old_case.excluded_initial_hours.eq(0)]
    numerical=pd.read_csv(revision/'numerical_comparison.csv');assert len(numerical)>0 and numerical.all_passed.all()
    equivalence=pd.read_csv(revision/'baseline_equivalence.csv');assert len(equivalence)==372 and equivalence.all_passed.all()
    costs=pd.read_csv(EXT/'results/cost_decomposition.csv')
    sourcecheck=json.loads((EXT/'results/cost_source_and_identity_audit.json').read_text());assert sourcecheck['all_passed']
    failure=json.loads((EXT/'results/failure_diagnostics.json').read_text())
    entries={};evidence={}
    def add(name,text,sources,limitation=''):
        assert name not in entries;entries[name]=text;evidence[name]={'sources':sources,'limitation':limitation}
    d19=cell(paired,'2019_aug','Dallas');d22=cell(paired,'2022_jul','Dallas');d23=cell(paired,'2023_sep','Dallas')
    r19=retained[retained.event.eq('2019_aug')&retained.location.eq('Dallas')].iloc[0]
    r22=retained[retained.event.eq('2022_jul')&retained.location.eq('Dallas')].iloc[0]
    add('RevisionMechanismDiscussion',
        'Figure~\\ref{fig:mechanism}(a) shows why the resource signs differ. In Dallas August 2019, unit input rises by '+fmt(d19.unit_MWh_difference)+'~MWh while fan input falls by '+fmt(-d19.fan_MWh_difference)+'~MWh; the net electricity increase is '+fmt(d19.cooling_MWh_difference)+'~MWh. Dallas July 2022 reverses this pattern: unit input falls by '+fmt(-d22.unit_MWh_difference)+'~MWh while fan input rises by '+fmt(d22.fan_MWh_difference)+'~MWh. Pump changes are smaller. The Dallas 2019 withdrawal reduction of '+fmt(-r19.makeup_m3_difference)+'~m$^3$ remains a '+fmt(-r19.inventory_adjusted_losses_m3_difference)+'~m$^3$ loss reduction after inventory correction. Dallas 2022 retains a loss increase of '+fmt(r22.inventory_adjusted_losses_m3_difference)+'~m$^3$. Ending inventory therefore does not explain away these opposite signs. With positive blowdown at four nominal cycles, total losses equal four-thirds of evaporation, so these loss signs follow evaporation in the model. The outputs do not independently validate a sensible-versus-latent mechanism.',
        ['results/paired_effects.csv','results/baseline_pair_diagnostics.csv','figure:mechanism_sensitivity'],
        'Aggregate fixed-heat model and assumed nominal-cycle blowdown; component outcomes are coupled, not independent causal contributions.')
    screening=robust[robust.metric.eq('cooling_MWh')]
    water_screen=robust[robust.metric.eq('makeup_m3')]
    missing=int(screening.failed_or_unevaluable_configurations.sum());maxdev=float(screening.max_deviation_from_baseline_percentage_points.max())
    flips=screening[~screening.sign_stable_among_evaluable.astype(bool)]
    waterflips=water_screen[~water_screen.sign_stable_among_evaluable.astype(bool)]
    sens='Across the four map cases, tested settings change electricity effects by at most '+upper(maxdev,2)+' percentage points from baseline. '
    if len(flips):sens+='The electricity sign changes for '+', '.join(f'{r.location} {r.event[:4]}' for r in flips.itertuples())+'. '
    else:sens+='Electricity signs persist among the evaluable settings. '
    if len(waterflips):sens+='Withdrawal signs change for '+', '.join(f'{r.location} {r.event[:4]}' for r in waterflips.itertuples())+'. '
    else:sens+='Withdrawal signs also persist among the evaluable settings. '
    floor_fractions=[]
    for event in ['2019_aug','2023_sep']:
        selected=case[case.config.eq('baseline')&case.model.eq('manufacturer_map')&case.event.eq(event)&case.location.eq('Dallas')]
        assert float(selected[selected.role.eq('actual')].floor_active_fraction.iloc[0])<1e-8
        floor_fractions.append(100*selected[selected.role.eq('historical_reference')].floor_active_fraction.mean())
    sens+='In Dallas 2019 and 2023, the baseline floor is inactive during the event but active for '+fmt(floor_fractions[0],1)+'\\% and '+fmt(floor_fractions[1],1)+'\\% of mean historical duration, respectively. '
    if missing:
        failed=paired[paired.model.eq('manufacturer_map')&~paired.status.eq('success')]
        if len(failed)==1 and failed.iloc[0].event=='2023_sep' and failed.iloc[0].location=='Dallas' and failed.iloc[0].config=='floor_lower':
            assert failure['followup']['status']=='failed' and failure['followup']['modelica_assert_stopped_integrator']
            sens+='The Dallas 2023 result at a 25.5$^\\circ$C floor is unevaluable: historical 2010 reaches the 25$^\\circ$C condenser-inlet table limit during a transient. Tighter solver settings give the same stop. This map limit does not demonstrate hardware failure. An in-domain target does not guarantee an in-domain trajectory; the year is retained as failed. '
        else:sens+=str(missing)+' of the 20 case/configuration comparisons are unevaluable because a constituent run fails; the supplement retains these failures. '
    else:sens+='All 20 case/configuration comparisons are evaluable. '
    common=paired[paired.model.eq('common_training_carnot')&paired.status.eq('success')]
    assert len(common)==4
    shifts=[];energychanges=[]
    for r in common.itertuples():
        nominal=cell(paired,r.event,r.location,'nominal_fitted_carnot')
        shifts.append(r.cooling_MWh_difference_pct-nominal.cooling_MWh_difference_pct)
        energychanges.append(100*(r.cooling_MWh_actual/nominal.cooling_MWh_actual-1))
    assert all(v<0 for v in energychanges),'Revise the calibration interpretation if energy does not decrease'
    sens+='Changing only Carnot calibration lowers absolute event electricity by '+fmt(-max(energychanges),2)+'--'+fmt(-min(energychanges),2)+'\\%, while shifting paired electricity effects by $'+fmt(min(shifts),2)+'$ to $'+('+' if max(shifts)>0 else '')+fmt(max(shifts),2)+'$ percentage points. Absolute electricity is therefore more sensitive to this calibration change than the paired event effect. The fit has nominal COP~7.574, so it also changes nominal efficiency.'
    add('RevisionSensitivityDiscussion',sens,['results/robustness_summary.csv','results/paired_effects.csv','results/failure_diagnostics.json'],'Four selected city-periods; map-only fan/floor screen. Sensitivity ranges are not probabilistic bounds.')
    abstract=('A paired four-case sensitivity screen '+('identifies control-dependent near-zero signs' if len(flips) or len(waterflips) else 'retains the resource signs across the evaluable control settings')+' and separates calibration effects from equipment-response effects.')
    add('RevisionAbstractSensitivity',abstract,['results/robustness_summary.csv','results/paired_effects.csv'],'Any unevaluable configurations remain explicit in the main discussion and supplement.')
    add('RevisionMechanismCaption',
        r'(a) Baseline map component changes relative to the corresponding mean historical response; opposing bars show offsets. (b,c) Open markers show each evaluable map setting, gray lines span their sensitivity ranges, and orange squares mark baseline. The five settings vary fan input or target floor one at a time. These ranges are descriptive engineering scenarios, not confidence intervals.',
        ['results/paired_effects.csv','results/robustness_summary.csv'],'Each setting has its own complete historical mean; failed settings are excluded from a range and separately labeled.')
    hou=costs[costs.event.eq('2019_aug')&costs.location.eq('Houston')&costs.model.eq('table_gross')&costs.excluded_initial_hours.eq(0)].iloc[0]
    hou_screen=paired[paired.event.eq('2019_aug')&paired.location.eq('Houston')&paired.model.eq('manufacturer_map')]
    hou_stable=len(hou_screen)==5 and hou_screen.status.eq('success').all() and (hou_screen.cooling_MWh_difference>0).all() and (hou_screen.cooling_energy_cost_usd_difference<0).all()
    hou_sensitivity=' All five map settings for this case retain higher electricity and lower recorded-price cost.' if hou_stable else ' The supplement shows which tested settings retain the cost reversal.'
    add('RevisionHoustonDiscussion',
        'The highest-price 10\\% of intervals contribute $'+fmt(hou.top_price_incremental_cost_usd,0)+'$~USD to the difference; lower event demand during these expensive intervals outweighs positive contributions elsewhere.'+hou_sensitivity,
        ['results/cost_decomposition.csv','results/explanatory_pair_intervals.csv','results/paired_effects.csv'],'Signed price exposure at recorded prices, not a contracted bill or market counterfactual.')
    nt=~numerical.metric.str.endswith('_C');maxrelative=float(numerical.loc[nt,'relative_change'].abs().max()*100)
    maxwater=float(case.mass_residual_kg.abs().max());nmin=float(old_case.passive_N_min.min());nmax=float(old_case.passive_N_max.max())
    numericaltext='Accepted runs meet the water-loop cooling target without capacity saturation or table extrapolation. DASSL runs at relative tolerance $10^{-7}$ and maximum internal step 60~s; 16 preselected refinements use $10^{-9}$ and 15~s with unchanged 60-s output. Resource totals change by at most '+upper(maxrelative,3)+'\\%. '
    # Scientific notation is generated with a complete exponent, never a string replacement in TeX.
    bound=10**np.ceil(np.log10(quality['maximum_absolute_mass_residual_kg']))
    exponent=int(np.log10(bound))
    numericaltext+='Baseline mass residual is below $10^{'+str(exponent)+'}$~kg. Baseline passive concentration spans '+fmt(nmin,2)+'--'+fmt(nmax,2)+' during scoring and peaks at '+fmt(old_case.passive_N_warmup_max.max(),2)+' in warmup. Water results therefore remain conditional on the nominal blowdown closure.'
    add('RevisionNumericalDiscussion',numericaltext,['results/numerical_comparison.csv','results/baseline_equivalence.csv','results/baseline_diagnostics_quality.json','results/baseline_case_diagnostics.csv'],'Numerical consistency and catalog agreement do not demonstrate field accuracy; passive tracer has no feedback.')
    add('RevisionConclusionFinding',
        ('The bounded screen identifies which near-zero signs depend on controls, while the calibration test separates a nominal-efficiency change from a change in response form.' if len(flips) or len(waterflips) else 'The resource signs persist across the evaluable settings in the four-case screen, while the calibration test separates efficiency calibration from response form.'),
        ['results/robustness_summary.csv','results/paired_effects.csv'],'Limit robustness to these four cases and evaluable map settings.')
    PAPER.mkdir(parents=True,exist_ok=True)
    (PAPER/'revision_values.tex').write_text('% Generated from the completed campaign; do not edit numbers manually.\n'+'\n'.join('\\newcommand{\\'+k+'}{'+v+'}' for k,v in entries.items())+'\n',encoding='utf-8')
    table=[r'\begin{table}[t]\centering\small',r'\caption{Baseline map totals: event / mean historical response.}',r'\label{tab:absolute}',r'\begin{tabular}{lrrr}\toprule',r'Case & Electricity & Makeup & Price exposure\\',r' & MWh & $10^3$ m$^3$ & $10^3$ USD\\\midrule']
    for event,city,_,short in CASES:
        row=retained[retained.event.eq(event)&retained.location.eq(city)].iloc[0]
        values=[]
        for metric,scale,digits in [('cooling_MWh',1,1),('makeup_m3',1000,2),('cooling_energy_cost_usd',1000,1)]:
            values.append(fmt(row[metric+'_event']/scale,digits)+' / '+fmt(row[metric+'_reference']/scale,digits))
        table.append(short+' & '+' & '.join(values)+r'\\')
    table += [r'\bottomrule\end{tabular}\end{table}']
    (PAPER/'absolute_resources.tex').write_text('\n'.join(table)+'\n',encoding='utf-8')
    supplement=[r'\section{Regenerated diagnostics and interpretation}',r'The following values are generated from the completed run and audit tables, rather than copied from an earlier manuscript.']
    for name in ['RevisionMechanismDiscussion','RevisionSensitivityDiscussion','RevisionHoustonDiscussion','RevisionNumericalDiscussion']:
        text=entries[name]
        if name=='RevisionHoustonDiscussion':text='For Houston August 2019 under the baseline map, '+text[0].lower()+text[1:]
        supplement.append(text)
    supplement='\n\n'.join(supplement).replace(r'Figure~\ref{fig:mechanism}(a)','The component comparison').replace(r'\ref{fig:mechanism}','the main paper')
    (PAPER/'revision_supplement_results.tex').write_text(supplement+'\n',encoding='utf-8')
    claims=[]
    for name,text in entries.items():claims.append({'claim_id':name,'claim':text,'evidence':'; '.join(evidence[name]['sources']),'limitation':evidence[name]['limitation']})
    claims += [dict(claim_id='Primary12',claim='Map electricity -0.32 to +2.95%; map makeup -0.44 to +16.70% against mean historical responses.',evidence='baseline/baseline_table.csv; baseline/baseline_metrics_snapshot.json; figure:historical_response',limitation='Selected correlated cases from four episodes; retrospective reference, no causal attribution.'),dict(claim_id='CatalogCommonSplit',claim='COP MAPE2.02% lookup versus8.19% common-training Carnot on same two holdouts.',evidence='release_audit/catalog_fit_independent_recheck.json; figure:catalog_check',limitation='Two within-catalog heldouts; lookup has more source information; not field validation.'),dict(claim_id='Averaging',claim='Within-provider average-weather simulation differs from average of historical responses; NOAA comparison includes additional changes.',evidence='results/strengthened_study_averaging.csv; figure:reference_comparison',limitation='Nonlinear response and state evolution; no claim that nonlinear averaging itself is novel.'),dict(claim_id='DallasSourcePrice',claim='LZ_NORTH 2023-09-06 19:00CDT quarterprice5189.40/MWh.',evidence='results/cost_source_and_identity_audit.json',limitation='Source archive and interval convention checked; recorded price exposure only.'),dict(claim_id='BaselineReproduction',claim='All retained baseline primary comparisons reproduce exactly.',evidence='baseline_manifest.json; baseline/baseline_table.csv',limitation='Qualified cached native outputs, not new field observations.'),dict(claim_id='PublicAvailability',claim='Versioned MIT-code companion is prepared for public release.',evidence='release_audit/public_artifact/VERSION; release_audit/public_artifact/LICENSE; release_audit/public_artifact/manifest.json',limitation='Public repository visibility and publication remain author actions; third-party rights separate.')]
    claims += [
        dict(claim_id='PlantBoundary',claim='Fixed60MW server heat; three24MW aggregate banks;18C target; shared source capacity, rated5K flows and controls.',evidence='protocol_frozen.json; scaffold/RatedBankCampus.template.mo; source/HeatwaveTabularChiller.mo',limitation='Aggregate ideal fractional-module dispatch; generic hydraulics; no rack temperature or throughput prediction.'),
        dict(claim_id='ThreeCalibrationLabels',claim='Nominal eta0.518554/COP7.14 versus common-training eta0.550056/nominalCOP7.574; common fit is calibration sensitivity.',evidence='protocol_frozen.json; release_audit/catalog_fit_independent_recheck.json; results/revision_calibration_equivalence_independent_audit.json',limitation='Renormalizing the single-parameter common fit toCOP7.14 recreates the nominal fit.'),
        dict(claim_id='TowerCatalogCheck',claim='Tower cold-water RMSE0.51K at41 valid withheld EVAPCO ratings after one fit, saturated inlet air at101.325kPa.',evidence='results/tower_manufacturer_benchmark.json; data/processed/tower_manufacturer_points.csv',limitation='Saturated INLET assumption; does not validate campus UA, fan power, withdrawal or field performance.'),
        dict(claim_id='StartupQualification',claim='Initial-hour exclusions shift map electricity effects by at most0.129pp and nominalCarnot by0.395pp; near-zero Houston2011Carnot sign changes.',evidence='results/strengthened_study_startup.csv; results/strengthened_study_startup_by_reference.csv',limitation='Summaries of the same trajectories; correlated retrospective weather references.'),
        dict(claim_id='ProviderOverlap',claim='Original-NetCDF/provider overlap resources differ by less than0.094%.',evidence='results/strengthened_study_provider_overlap.csv',limitation='Six event/city overlaps; not input byte identity or proof of general provider interchangeability.'),
        dict(claim_id='WaterClosureAndTracer',claim='Inventory correction retains all baseline withdrawal/loss signs; Npassive spans3.91–4.19 scored, warmup peak4.49; losses equal4/3evaporation under positive-blowdown closure.',evidence='results/baseline_case_diagnostics.csv; results/baseline_pair_diagnostics.csv; results/baseline_diagnostics_quality.json; results/revision_independent_audit.json',limitation='Nominal four-cycle blowdown assumption; passive tracer has no feedback and does not validate chemistry.'),
        dict(claim_id='AbsoluteResourceTable',claim='Selected-case absolute cooling energy, withdrawal and recorded-price exposure use event/mean historical totals.',evidence='results/baseline_pair_diagnostics.csv; manuscript/rigor_revision_v1/absolute_resources.tex',limitation='Cooling electricity excludes server/hall/CDU input; exposure excludes contracts/demand charges/water tariffs.'),
        dict(claim_id='CompleteNativeAccounting',claim='450 declared attempts plus1 post-diagnosis check yield451 outputs:449success2domain-failed trajectories; cache-only postprocessing executes0natives and preserves all hashes/mtimes.',evidence='results/final_campaign_proof.json; results/revision_preservation_independent_audit.json; results/failure_diagnostics.json',limitation='The tighter failed check is separate from the predeclared16; failed year is never dropped or substituted.'),
        dict(claim_id='IndependentVerification',claim='Raw counters, all-bank eta, service/domain/heat/water gates,84 paired/crop records,120 sensitivity summaries and576 true-refinement comparisons pass independent reconstruction.',evidence='results/revision_independent_audit.json; results/revision_calibration_equivalence_independent_audit.json',limitation='Numerical and source consistency, not field validation.'),
    ]
    if (revision/'output_repair_proof.json').exists():
        clock_proof=json.loads((revision/'output_repair_proof.json').read_text())
        assert clock_proof['all_passed'] and clock_proof['strict_regular60_and_price900_grid_all_qualified']
        claims.append(dict(claim_id='OutputGridQualification',claim='All449 successful selected trajectories have complete60s and900s native grids;61 output-clock replays qualify the same451 trajectory identifiers while originals are preserved.',evidence=(revision/'output_repair_proof.json').relative_to(ROOT).as_posix(),limitation='Passive output instrumentation only; original arithmetic/closure audits alone do not establish saved-grid completeness.'))
    qualified_audit=revision/'qualified_revision_independent_audit.json'
    if qualified_audit.exists():
        independent=json.loads(qualified_audit.read_text());assert independent['all_passed']
        for claim in claims:
            if claim['claim_id'] in ['IndependentVerification','OutputGridQualification']:
                claim['evidence']+='; '+qualified_audit.relative_to(ROOT).as_posix()
    claim_output=(args.claim_evidence_output or EXT/'results/claim_evidence.csv').resolve()
    claim_output.parent.mkdir(parents=True,exist_ok=True)
    with claim_output.open('w',newline='',encoding='utf-8') as f:
        writer=csv.DictWriter(f,fieldnames=['claim_id','claim','evidence','limitation']);writer.writeheader();writer.writerows(claims)
    input_paths=[revision/name for name in ['paired_effects.csv','robustness_summary.csv','case_metrics.csv','numerical_comparison.csv','baseline_equivalence.csv']]
    input_paths += [EXT/'results'/name for name in ['baseline_pair_diagnostics.csv','baseline_case_diagnostics.csv','baseline_diagnostics_quality.json','cost_decomposition.csv','cost_source_and_identity_audit.json','failure_diagnostics.json']]
    if (revision/'output_repair_proof.json').exists():input_paths.append(revision/'output_repair_proof.json')
    if qualified_audit.exists():input_paths.append(qualified_audit)
    report={'all_passed':True,'source_hashes':{path.relative_to(ROOT).as_posix():sha(path) for path in input_paths},'entries':evidence,'screen_unevaluable_pairs':missing,'electricity_sign_changes':flips[['event','location']].to_dict('records'),'withdrawal_sign_changes':waterflips[['event','location']].to_dict('records'),'maximum_screen_electricity_deviation_pp':maxdev,'common_training_absolute_event_energy_change_pct':energychanges,'common_training_effect_shift_pp':shifts,'maximum_refinement_relative_resource_change_percent':maxrelative,'maximum_revision_mass_residual_kg':maxwater,'generated_macros':len(entries),'script_sha256':sha(Path(__file__))}
    (PAPER/'revision_value_manifest.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:report[k] for k in ['all_passed','generated_macros','screen_unevaluable_pairs','electricity_sign_changes','withdrawal_sign_changes']}))

if __name__=='__main__':main()
