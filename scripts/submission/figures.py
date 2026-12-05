"""Publication graphics from actual artifacts and code-derived architecture."""
from pathlib import Path
import textwrap

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, FancyArrowPatch
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT/'deliverables/figures'
NAVY, BLUE, SLATE = '#172E4D', '#25476D', '#64748B'


def save(fig, name):
    fig.savefig(OUT/f'{name}.png',dpi=220,bbox_inches='tight',facecolor='white')
    fig.savefig(OUT/f'{name}.svg',bbox_inches='tight',facecolor='white')
    plt.close(fig)


def flow(name, labels):
    fig, ax = plt.subplots(figsize=(6.7,2.35))
    ax.set(xlim=(0,6.7),ylim=(0,2.35)); ax.axis('off')
    points=[(.12,1.4),(2.4,1.4),(4.68,1.4),(4.68,.28),(2.4,.28),(.12,.28)]
    for i,(label,(x,y)) in enumerate(zip(labels,points)):
        ax.add_patch(Rectangle((x,y),1.9,.68,facecolor='#F5F7FA',edgecolor=BLUE,linewidth=1))
        ax.text(x+.95,y+.34,f'{i+1}. '+label,ha='center',va='center',fontsize=9.3,color=NAVY,linespacing=1.25)
    for i in range(len(labels)-1):
        x,y=points[i]; xx,yy=points[i+1]
        start,end=((x+1.9,y+.34),(xx,yy+.34)) if i<2 else (((x+.95,y),(xx+.95,yy+.68)) if i==2 else ((x,y+.34),(xx+1.9,yy+.34)))
        ax.add_patch(FancyArrowPatch(start,end,arrowstyle='-|>',mutation_scale=11,color=SLATE,linewidth=1))
    save(fig,name)


def branching(name, labels):
    fig,ax=plt.subplots(figsize=(6.7,2.7));ax.set(xlim=(0,6.7),ylim=(0,2.7));ax.axis('off')
    def box(x,y,w,h,label):
        ax.add_patch(Rectangle((x,y),w,h,facecolor='#F5F7FA',edgecolor=BLUE,linewidth=1))
        ax.text(x+w/2,y+h/2,label,ha='center',va='center',fontsize=9.3,color=NAVY)
    def arrow(a,b): ax.add_patch(FancyArrowPatch(a,b,arrowstyle='-|>',mutation_scale=10,color=SLATE,linewidth=1))
    box(1.6,2.05,3.5,.5,labels[0])
    for x,label in zip([.1,2.4,4.7],labels[1:4]):
        box(x,1.02,1.9,.65,label);arrow((3.35,2.05),(x+.95,1.67));arrow((x+.95,1.02),(3.35,.65))
    box(.8,.1,5.1,.55,labels[4]);save(fig,name)


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    plt.rcParams.update({'font.family':'Arial','font.size':10,'axes.spines.top':False,'axes.spines.right':False,
                         'axes.labelcolor':NAVY,'text.color':NAVY,'axes.titleweight':'bold','grid.color':'#E2E8F0'})
    data=pd.read_csv(ROOT/'data/processed/vegetables_2017_2026.csv')
    selected=[('Brinjal_LCVEG_1kg','Brinjal',BLUE),('Carrot_UPCVEG_1kg','Carrot','#527DA5'),('Green_Chillies_LCVEG_1kg','Green chillies',SLATE)]
    fig,ax=plt.subplots(figsize=(6.5,2.7))
    for code,label,color in selected:
        part=data[data.product_code==code].sort_values('period_index')
        assert not part.empty
        x=part.year+(part.month-1)/12+(part.week_of_month-1)/48
        ax.plot(x,part.retail_price_lkr,label=label,color=color,linewidth=.85)
    ax.set(xlabel='Reporting year',ylabel='Retail price (LKR/kg)',xticks=[2017,2019,2021,2023,2025])
    ax.legend(fontsize=8.7,loc='upper left',ncol=3);ax.grid(alpha=.35);fig.tight_layout();save(fig,'eda_history')
    fig,ax=plt.subplots(figsize=(6.5,2.7))
    for code,label,color in selected:
        part=data[data.product_code==code].groupby('month').retail_price_lkr.median()
        ax.plot(part.index,part.values,'o-',label=label,color=color,linewidth=1.1,markersize=3)
    ax.set(xlabel='Month',ylabel='Pooled median price (LKR/kg)',xticks=range(1,13))
    ax.legend(fontsize=8.7,loc='upper left',ncol=3);ax.grid(alpha=.35);fig.tight_layout();save(fig,'eda_monthly')
    flow('ingestion_pipeline',['Official DCS\nPrices_Data.php','Download payload\nPrices_Data.js','Quote-aware array\nextraction (JSON5)','prices / pip / uvbl\nCSV outputs','Validated product /\nperiod joins','Provenance retained\nfor preprocessing'])
    flow('preprocessing_features',['Melt tables;\nvalidate joins','Normalize periods;\nclean positive prices','Vegetable panel\n24 varieties','Reindex time; shift\nlags before rolling','Season / trend /\nchange features','Filter missing target /\nrequired history'])
    flow('training_pipeline',['Train through 2024\n8,393 records','Fit baselines +\nEBM / NGBoost grids','Validate in 2025\nMAE / NLL + blends','Freeze selections;\ncalibrate on same 2025','Held-out 2026\n850 one-step records','Saved evaluation,\nmodels and configs'])
    branching('forecast_uncertainty',['History -> future_features: 24 prior-only inputs',
        'EBM log return\nblend alpha = 0.50','NGBoost residual\nblend alpha = 0.75',
        'NGBoost Normal\nlog-return distribution','Point prices + separate calibrated intervals / probabilities'])
    branching('xai_workflow',['Frozen models + valid feature row / historical reference data',
        'EBM native terms\nlocal scores + shapes','Price transformation\nand blending checks',
        'NGBoost permutation\nand model-agnostic SHAP','Explainable UI: distinct model attributions, not causes'])
    flow('mlops_lifecycle',['Frozen metrics\nand configurations','Retrospective MLflow\n9 current-import runs','Release manifest\n13 verified artifacts','Offline PSI / KS\nand missingness','98 tests; hosted CI\n2 jobs passed','CSV release public;\nreuse rights unverified'])
    flow('streamlit_architecture',['app.py\neight dashboard pages','File / checksum /\nversion validation','cache_resource\nForecastService','Prior-only features;\nthree trusted bundles','cache_data forecasts\nand report resources','Plotly views, XAI,\nJSON tracking summary'])
    comparison=pd.read_csv(ROOT/'results/final_evaluation/final_model_comparison.csv').sort_values('MAE')
    fig,ax=plt.subplots(figsize=(6.5,3.25))
    names=comparison.Model.str.replace('_',' ')
    colors=[BLUE if x=='Optimized_NGBoost' else '#527DA5' if x=='Optimized_EBM' else '#94A3B8' for x in comparison.Model]
    ax.barh(names,comparison.MAE,color=colors,height=.65);ax.invert_yaxis();ax.set_xlabel('Test MAE (LKR/kg; lower is better)')
    ax.set_xlim(0,160);ax.grid(axis='x',alpha=.5);ax.set_axisbelow(True)
    for i,v in enumerate(comparison.MAE):ax.text(v+1.3,i,f'{v:.2f}',va='center',fontsize=9)
    fig.tight_layout();save(fig,'test_mae')
    intervals=pd.read_csv(ROOT/'results/final_evaluation/probabilistic_evaluation.csv')
    fig,axes=plt.subplots(1,2,figsize=(6.5,2.65))
    for method,color in [('Uncalibrated',SLATE),('Calibrated',BLUE)]:
        part=intervals[intervals.Method==method]
        axes[0].plot(part.Confidence,part.Coverage,'o-',color=color,label=method)
        axes[1].plot(part.Confidence,part.Mean_Width,'o-',color=color,label=method)
    axes[0].plot([80,95],[80,95],'--',color='#B45353',label='Nominal')
    axes[0].set(xlabel='Nominal coverage (%)',ylabel='Observed test coverage (%)',xticks=[80,90,95])
    axes[1].set(xlabel='Nominal coverage (%)',ylabel='Mean width (LKR/kg)',xticks=[80,90,95])
    axes[0].legend(fontsize=7.5,loc='lower right');axes[1].legend(fontsize=7.5)
    for a in axes:a.grid(alpha=.4)
    fig.tight_layout();save(fig,'calibration_tradeoff')
    importance=pd.read_csv(ROOT/'results/explainability/ebm_global_importance.csv').head(8).iloc[::-1]
    fig,ax=plt.subplots(figsize=(6.5,2.55));ax.barh(importance.Feature,importance.Importance_pct,color=BLUE)
    ax.set_xlabel('EBM global term importance (%)');fig.tight_layout();save(fig,'ebm_importance')
    drift=pd.read_csv(ROOT/'results/monitoring/data_drift_report.csv').sort_values('psi',ascending=False).head(8).iloc[::-1]
    fig,ax=plt.subplots(figsize=(6.5,2.6));ax.barh(drift.feature,drift.psi,color=BLUE)
    ax.axvline(.25,color='#B45353',linestyle='--',label='Significant heuristic: 0.25')
    ax.set_xlabel('PSI: training through 2024 versus held-out 2026');ax.legend(fontsize=8);fig.tight_layout();save(fig,'drift_top')
    print('Generated seven code-derived architecture diagrams and four evidence plots.')


if __name__=='__main__': main()
