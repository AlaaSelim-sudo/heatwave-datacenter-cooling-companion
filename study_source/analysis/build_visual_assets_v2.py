"""Clearer main-paper figures; postprocessing only, with unchanged study data.

Numeric labels use the same paired estimand as the paper. Historical-year
spreads remain separately available and are not confidence intervals.
"""
from pathlib import Path
import argparse, hashlib, importlib.util, json, subprocess
import numpy as np
import pandas as pd
import pypdfium2 as pdfium

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('rigor_assets', ROOT/'analysis/build_rigor_assets.py')
rigor = importlib.util.module_from_spec(spec); spec.loader.exec_module(rigor)
base = rigor.base
COLOR_LIMIT=20.0

def scale_legend(y):
    """The same signed -20..20 percent key for both quantitative matrices."""
    lines=[]
    for j in range(40):
        value=-COLOR_LIMIT+(j+.5)*2*COLOR_LIMIT/40
        fill=('mapcolor' if value>=0 else 'carnotcolor')+'!'+f'{abs(value)/COLOR_LIMIT*72:.6g}'
        lines.append(r'\fill['+fill+']('+f'{51+j*1.5:.12g},{y:.12g}'+')rectangle('+f'{51+(j+1)*1.5:.12g},{y+2.2:.12g}'+');')
    lines.append(r'\node[anchor=east,font=\fontsize{7.3}{8.3}\selectfont,text=ink] at(49,'+f'{y+1.1:.12g}'+r'){Decrease};')
    lines.append(r'\node[anchor=west,font=\fontsize{7.3}{8.3}\selectfont,text=ink] at(113,'+f'{y+1.1:.12g}'+r'){Increase};')
    for x,label in [(51,r'$-20$'),(81,r'$0$'),(111,r'$+20$')]:
        lines.append(r'\node[anchor=north,font=\fontsize{7}{8}\selectfont] at('+f'{x},{y-.3:.12g}'+r'){'+label+r'\%};')
    return '\n'.join(lines)

def signed(value, digits=2):
    if abs(value) < .5*10**(-digits) and value != 0:
        return ('+' if value > 0 else '-') + '<0.01'
    return f'{value:+.{digits}f}'

def primary_means(root, evidence):
    data = pd.read_csv(root/'results/strengthened_study_primary.csv')
    data = data[data.excluded_initial_hours.eq(0)]
    titles = [('cooling_MWh','(a) Cooling electricity'),('makeup_m3','(b) Makeup withdrawal'),('cooling_energy_cost_usd','(c) Price exposure')]
    lines=[r'\begin{tikzpicture}[x=1mm,y=1mm,font=\fontsize{8.3}{9.3}\selectfont]',r'\path[use as bounding box](-24,-10) rectangle(154,58.5);']
    for panel,(metric,title) in enumerate(titles):
        start=panel*52
        lines.append(r'\node[font=\fontsize{8.5}{9.5}\selectfont] at('+str(start+23.5)+r',57){'+title+r' (\%)};')
        for col,label in enumerate([r'Manufacturer\\map',r'Nominal-fitted\\Carnot']):
            lines.append(r'\node[align=center,font=\fontsize{7.7}{8.7}\selectfont] at('+f'{start+(col+.5)*23.5:.12g},51.9'+r'){'+label+r'};')
        for index,(event,city) in enumerate(base.ORDER):
            y=(11-index)*3.9
            if panel==0:lines.append(r'\node[anchor=east,font=\fontsize{8}{9}\selectfont] at(-1,'+f'{y+1.95:.12g}'+r'){'+city+' '+event[:4]+r'};')
            for col,(model,_,_) in enumerate(base.MODELS):
                row=data[data.model.eq(model)&data.event.eq(event)&data.location.eq(city)&data.metric.eq(metric)].iloc[0]
                value=float(row.delta_pct);x=start+col*23.5
                assert abs(value)<=COLOR_LIMIT
                fill=('mapcolor' if value>=0 else 'carnotcolor')+'!'+f'{abs(value)/COLOR_LIMIT*72:.6g}'
                lines.append(r'\filldraw[fill='+fill+r',draw=white,line width=.45pt]('+f'{x:.12g},{y:.12g}'+r')rectangle('+f'{x+23.5:.12g},{y+3.9:.12g}'+r');')
                lines.append(r'\node at('+f'{x+11.75:.12g},{y+1.95:.12g}'+r'){'+signed(value)+r'};')
                evidence.append({'figure':'primary_means','metric':metric,'event':event,'location':city,'model':model,'delta_pct':value,'label':signed(value)})
        for edge in [11.7,23.4,35.1]:
            lines.append(r'\draw[black!30,line width=.5pt]('+str(start)+','+str(edge)+r')--('+str(start+47)+','+str(edge)+r');')
    lines.append(scale_legend(-4.5));lines.append(r'\end{tikzpicture}')
    return '\n'.join(lines)

def settings(root, revision, evidence):
    data=pd.read_csv(revision/'paired_effects.csv')
    data=data[data.model.eq('manufacturer_map')&data.excluded_initial_hours.eq(0)]
    cases=[('2019_aug','Dallas'),('2019_aug','Houston'),('2022_jul','Dallas'),('2023_sep','Dallas')]
    configs=[('baseline','Baseline'),('fan_lower',r'Fan\\1.8 MW'),('fan_higher',r'Fan\\3.0 MW'),('floor_lower',r'Floor\\25.5$^\circ$C'),('floor_higher',r'Floor\\27$^\circ$C')]
    panels=[('cooling_MWh','(a) Cooling electricity'),('makeup_m3','(b) Makeup withdrawal'),('cooling_energy_cost_usd','(c) Price exposure')]
    lines=[r'\begin{tikzpicture}[x=1mm,y=1mm,font=\fontsize{7.7}{8.7}\selectfont]',r'\path[use as bounding box](-23,-15) rectangle(155,47);']
    for panel,(metric,title) in enumerate(panels):
        start=panel*52
        lines.append(r'\node[font=\fontsize{8.4}{9.4}\selectfont] at('+str(start+23.5)+r',45){'+title+r' (\%)};')
        for col,(_,label) in enumerate(configs):
            lines.append(r'\node[align=center,font=\fontsize{7}{8}\selectfont] at('+f'{start+(col+.5)*9.4:.12g},38.5'+r'){'+label+r'};')
        for index,(event,city) in enumerate(cases):
            y=(3-index)*8
            if panel==0:lines.append(r'\node[anchor=east] at(-1,'+str(y+4)+r'){'+city+' '+event[:4]+r'};')
            for col,(config,_) in enumerate(configs):
                row=data[data.config.eq(config)&data.event.eq(event)&data.location.eq(city)].iloc[0]
                value=float(row[metric+'_difference_pct']) if row.status=='success' else None
                if value is None:fill='black!12';label=r'\emph{n/a}'
                else:
                    assert abs(value)<=COLOR_LIMIT
                    fill=('mapcolor' if value>=0 else 'carnotcolor')+'!'+f'{abs(value)/COLOR_LIMIT*72:.6g}';label=signed(value)
                x=start+col*9.4
                lines.append(r'\filldraw[fill='+fill+r',draw=white,line width=.5pt]('+f'{x:.12g},{y}'+r')rectangle('+f'{x+9.4:.12g},{y+8}'+r');')
                lines.append(r'\node'+('[font=\\bfseries]' if col==0 else '')+' at('+f'{x+4.7:.12g},{y+4}'+r'){'+label+r'};')
                evidence.append({'figure':'sensitivity_settings','metric':metric,'event':event,'location':city,'config':config,'status':row.status,'delta_pct':value,'label':label})
        lines.append(r'\draw[black!45,line width=.5pt]('+str(start)+r',0)rectangle('+str(start+9.4)+r',32);')
    lines.append(r'\node[anchor=north,font=\fontsize{7.3}{8.3}\selectfont] at(66,-2){Dallas 2023: 4/5 settings evaluable; the 2010 reference at the 25.5$^\circ$C floor hits the 25$^\circ$C condenser-inlet limit.};')
    lines.append(scale_legend(-9.5))
    lines.append(r'\end{tikzpicture}')
    return '\n'.join(lines)

def price_waterfall(root, evidence):
    data=pd.read_csv(root/'extensions/rigor_revision_v1/results/cost_decomposition.csv')
    row=data[data.model.eq('table_gross')&data.event.eq('2019_aug')&data.location.eq('Houston')&data.excluded_initial_hours.eq(0)].iloc[0]
    amount=float(row.mean_price_energy_term_usd);timing=float(row.centered_price_timing_term_usd);net=float(row.incremental_cost_usd)
    assert abs(amount+timing-net)<1e-7
    evidence.append({'figure':'price_waterfall','event':'2019_aug','location':'Houston','model':'table_gross','extra_energy_MWh':float(row.incremental_energy_MWh),'mean_price_term_usd':amount,'timing_term_usd':timing,'net_usd':net})
    lines=[r'\begin{tikzpicture}',r'\begin{axis}[width=8.25cm,height=4.65cm,xmin=-.65,xmax=2.65,ymin=-2050,ymax=2700,xtick={0,1,2},xticklabels={{At mean price},{Price timing},{Net difference}},xticklabel style={align=center,font=\fontsize{7.7}{8.7}\selectfont},ytick={-1000,0,1000,2000},ylabel={Difference (USD)},tick label style={font=\fontsize{7.7}{8.7}\selectfont},label style={font=\fontsize{8.3}{9.3}\selectfont},ymajorgrids,grid style={black!10},axis x line*=bottom,axis y line*=left]']
    lines.append(r'\addplot[ink,dashed,no marks] coordinates {(-.6,0)(2.6,0)};')
    for x,start,end,color,label in [(0,0,amount,'mapcolor',f'+{amount:,.2f}'),(1,amount,net,'carnotcolor',f'{timing:,.2f}'),(2,0,net,'ink',f'{net:,.2f}')]:
        lines.append(r'\filldraw[fill='+color+r',draw=none](axis cs:'+f'{x-.28:.12g},{start:.12g}'+r')rectangle(axis cs:'+f'{x+.28:.12g},{end:.12g}'+r');')
        height=max(start,end) if x<2 else min(start,end)
        lines.append(r'\node[anchor='+('south' if x<2 else 'north')+r',font=\fontsize{8}{9}\selectfont,inner sep=2pt] at(axis cs:'+f'{x},{height:.12g}'+r'){'+label+'};')
    lines.append(r'\draw[ink,dotted](axis cs:.28,'+f'{amount:.12g}'+r')--(axis cs:.72,'+f'{amount:.12g}'+r');')
    lines.append(r'\draw[ink,dotted](axis cs:1.28,'+f'{net:.12g}'+r')--(axis cs:1.72,'+f'{net:.12g}'+r');')
    lines.append(r'\end{axis}\node[anchor=south,font=\fontsize{8.3}{9.3}\selectfont] at(current bounding box.north){Houston August 2019: +'+f'{row.incremental_energy_MWh:.2f}'+r' MWh};\end{tikzpicture}')
    return '\n'.join(lines)

def catalog_quantified(root, evidence):
    data=pd.read_csv(root/'data/raw/manufacturer/extended/carrier_30XWP_net_gross_tables.csv')
    data=data[data.unit.eq('30XW-P1012')&data.boundary.eq('gross_excludes_pump_correction')&data.evaporator_leaving_C.eq(18)]
    train=data[data.condenser_entering_C.isin([25,35,45])].sort_values('condenser_entering_C')
    test=data[data.condenser_entering_C.isin([30,40])].sort_values('condenser_entering_C')
    fit=json.loads((root/'extensions/chiller_map_v1/results/common_training_v2_benchmark.json').read_text())
    eta=fit['fits']['gross_excludes_pump_correction']['30XW-P1012']['constant_approach_eta_3point']
    q=np.interp(test.condenser_entering_C,train.condenser_entering_C,train.cooling_capacity_kW)
    p=np.interp(test.condenser_entering_C,train.condenser_entering_C,train.cooling_capacity_kW/train.EER_kW_per_kW)
    predictions={'Table':q/p,'Carnot':eta*289.15/(test.condenser_entering_C-9)}
    errors={k:float(np.mean(np.abs(v/test.EER_kW_per_kW-1))*100) for k,v in predictions.items()}
    annotation=r'\node[anchor=north east,align=right,fill=white,inner sep=2pt,font=\fontsize{7.7}{8.7}\selectfont] at(rel axis cs:.98,.98){Two withheld ratings\\Mean absolute COP error\\Table: '+f'{errors["Table"]:.2f}'+r'\%; Carnot: '+f'{errors["Carnot"]:.2f}'+r'\%};'
    evidence.append({'figure':'catalog_check','withheld_count':len(test),'training_count':len(train),'table_COP_MAPE_pct':errors['Table'],'common_training_Carnot_COP_MAPE_pct':errors['Carnot']})
    return rigor.catalog(root).replace(r'\end{axis}',annotation+r'\end{axis}')

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--data-root',type=Path,default=ROOT);ap.add_argument('--paper-root',type=Path,default=ROOT/'manuscript/visual_revision_v2')
    ap.add_argument('--revision-results',type=Path);ap.add_argument('--tectonic',required=True);ap.add_argument('--cached-only',action='store_true');ap.add_argument('--figures',nargs='+')
    a=ap.parse_args();root=a.data_root.resolve();paper=a.paper_root.resolve();images=paper/'images';images.mkdir(parents=True,exist_ok=True)
    revision=a.revision_results.resolve() if a.revision_results else root/'extensions/rigor_revision_v1/output_grid_repair_v1/results'
    evidence=[]
    concept_spec=importlib.util.spec_from_file_location('concept_v2',ROOT/'analysis/build_concept_figure_v2.py')
    concept=importlib.util.module_from_spec(concept_spec);concept_spec.loader.exec_module(concept)
    sources={'workflow':concept.workflow(),'catalog_check':catalog_quantified(root,evidence),'primary_means':primary_means(root,evidence),'sensitivity_settings':settings(root,revision,evidence),'price_waterfall':price_waterfall(root,evidence)}
    sources['all_sensitivity_settings']=rigor.all_settings(root,revision).replace('(b) Makeup withdrawal','(b) Makeup water').replace('(c) Recorded-price exposure','(c) Price exposure')
    # The full original spread chart is preserved in the notes.
    primary=pd.read_csv(root/'results/strengthened_study_primary.csv')
    sources['historical_year_spread']=base.forest(primary).replace('height=6.8cm','height=6.3cm')
    if a.figures:sources={k:v for k,v in sources.items() if k in a.figures}
    report={'version':'rigor-v1-visual-v2','science_data_changed':False,'font_setup':['T1','mathptmx','amsmath'],'all_labels_LaTeX':True,'matrix_signed_color_scale_percent':[-COLOR_LIMIT,COLOR_LIMIT],'figures':{}}
    for name,body in sources.items():
        tex=images/(name+'.tex');tex.write_text(base.PREAMBLE+body+base.END,encoding='utf-8')
        proc=subprocess.run([a.tectonic]+(['-C'] if a.cached_only else [])+['--keep-logs',tex.name],cwd=images,capture_output=True,text=True,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        (images/(name+'_build.txt')).write_text(proc.stdout+proc.stderr,encoding='utf-8')
        if proc.returncode:raise RuntimeError(name+': '+(proc.stdout+proc.stderr)[-4000:])
        pdf=images/(name+'.pdf');doc=pdfium.PdfDocument(pdf);page=doc[0];bmp=page.render(scale=200/72);im=bmp.to_pil();im.save(images/(name+'.png'));im.close();bmp.close();page.close();doc.close()
        check=base.fonts(pdf);assert check['all_passed'],check
        report['figures'][name]={**check,'source_sha256':base.sha(tex),'pdf_sha256':base.sha(pdf)}
    inputs=[root/'results/strengthened_study_primary.csv',revision/'paired_effects.csv',root/'extensions/rigor_revision_v1/results/cost_decomposition.csv']
    report['data_inputs_sha256']={str(p.relative_to(root)):base.sha(p) for p in inputs}
    report['numeric_labels']=evidence;report['all_passed']=True
    (images/'visual_figure_audit.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'figures':list(sources),'all_fonts_passed':True,'numeric_labels':len(evidence)}))

if __name__=='__main__':main()
