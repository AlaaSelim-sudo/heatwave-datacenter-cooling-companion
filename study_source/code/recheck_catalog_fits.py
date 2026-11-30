"""Independent selected-unit calibration check; imports no study benchmark code."""
from __future__ import annotations
import argparse,csv,hashlib,json,statistics
from pathlib import Path


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source-csv',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args(argv)
    with a.source_csv.open(newline='',encoding='utf-8') as f:raw=list(csv.DictReader(f))
    rows={float(r['condenser_entering_C']):r for r in raw if r['unit']=='30XW-P1012'
          and r['boundary']=='gross_excludes_pump_correction' and float(r['evaporator_leaving_C'])==18}
    assert set(rows)=={25.,30.,35.,40.,45.}
    q={t:float(r['cooling_capacity_kW']) for t,r in rows.items()}
    cop={t:float(r['EER_kW_per_kW']) for t,r in rows.items()}
    power={t:q[t]/cop[t] for t in rows}
    # Literal2K full-module approaches, condenserOUT=IN+5K.
    ideal=lambda t:289.15/(t+5-18+4)
    nominal_eta=cop[30]/ideal(30)
    train=[25.,35.,45.];test=[30.,40.]
    x=[(q[t]/ideal(t))/power[t] for t in train]
    alpha=sum(x)/sum(v*v for v in x);common_eta=1/alpha
    predictions=[]
    for t in test:
        lower=max(v for v in train if v<t);upper=min(v for v in train if v>t)
        fraction=(t-lower)/(upper-lower)
        qhat=q[lower]+fraction*(q[upper]-q[lower])
        phat=power[lower]+fraction*(power[upper]-power[lower])
        lookup_cop=qhat/phat;fitted_cop=common_eta*ideal(t)
        predictions.append(dict(condenser_in_C=t,source_capacity_kW=q[t],source_power_kW=power[t],source_COP=cop[t],
            common_training_Carnot_COP=fitted_cop,interpolation_COP=lookup_cop,
            Carnot_COP_error_pct=100*(fitted_cop/cop[t]-1),lookup_COP_error_pct=100*(lookup_cop/cop[t]-1),
            Carnot_equal_target_power_error_pct=100*((q[t]/fitted_cop)/power[t]-1),
            lookup_equal_target_power_error_pct=100*((q[t]/lookup_cop)/power[t]-1),
            lookup_direct_full_rating_power_error_pct=100*(phat/power[t]-1)))
    errors={field:statistics.fmean(abs(r[field]) for r in predictions) for field in predictions[0] if field.endswith('error_pct')}
    assert abs(nominal_eta-.5185543835379561)<1e-12 and abs(common_eta-.5500555513411715)<1e-12
    assert abs(errors['Carnot_COP_error_pct']-8.189510952)<1e-7
    assert abs(errors['lookup_COP_error_pct']-2.018033124)<1e-7
    report=dict(all_passed=True,source_csv_sha256=hashlib.sha256(a.source_csv.read_bytes()).hexdigest(),
        script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        nominal_eta=nominal_eta,nominal_COP=nominal_eta*ideal(30),common_training_eta=common_eta,
        common_training_nominal_COP=common_eta*ideal(30),training_cond_in_C=train,heldout_cond_in_C=test,
        objective='Minimize squared relative unit-power errors on exactly three training observations; alpha=1/eta.',
        comparison='Same two heldouts; power errors use the same source target capacity. Direct full-rating lookup power error is separate.',
        mean_absolute_errors_pct=errors,predictions=predictions,
        limitation='Two within-catalog heldouts; interpolation has more source information. Neither fit is field calibration. Renormalizing the single-parameter curve to COP7.14 reproduces the nominal fit.')
    a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:report[k] for k in ['all_passed','nominal_eta','common_training_eta','common_training_nominal_COP','mean_absolute_errors_pct']}))
    return report


if __name__=='__main__':main()
