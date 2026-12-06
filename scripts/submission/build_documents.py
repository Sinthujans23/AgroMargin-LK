"""Create editable Word/PPTX documents from verified evidence and real figures."""
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'deliverables'
sys.path.insert(0,str(Path(__file__).parent))
from content import TITLE, ABSTRACT, REFERENCES, SLIDES, report_pages


def build_report(audit):
    from docx import Document
    from docx.shared import Inches, Pt, RGBColor
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from PIL import Image
    doc=Document(); sec=doc.sections[0]
    sec.page_width=Inches(8.2677);sec.page_height=Inches(11.6929)
    sec.top_margin=sec.bottom_margin=Inches(.68)
    sec.left_margin=sec.right_margin=Inches(.8)
    sec.header_distance=sec.footer_distance=Inches(.28)
    styles=doc.styles
    for name in ['Normal','Body Text','Caption','Title','Subtitle','Heading 1','Heading 2']:
        styles[name].font.name='Arial'
    normal=styles['Normal'];normal.font.size=Pt(10.5);normal.font.color.rgb=RGBColor.from_string('293340')
    normal.paragraph_format.line_spacing=1.04;normal.paragraph_format.space_after=Pt(5)
    for name,size in [('Heading 1',16),('Heading 2',11.3)]:
        styles[name].font.size=Pt(size);styles[name].font.color.rgb=RGBColor.from_string('172E4D')
        styles[name].paragraph_format.space_before=Pt(6);styles[name].paragraph_format.space_after=Pt(5)
    styles['Caption'].font.size=Pt(8.2);styles['Caption'].font.color.rgb=RGBColor.from_string('64748B')
    header=sec.header.paragraphs[0];header.text='AgroMargin-LK  |  CM3720 individual assignment'
    header.runs[0].font.size=Pt(8);header.runs[0].font.color.rgb=RGBColor.from_string('64748B')
    footer=sec.footer.paragraphs[0];footer.alignment=WD_ALIGN_PARAGRAPH.RIGHT
    footer.add_run('Page ')
    def field(paragraph,instruction):
        run=paragraph.add_run();begin=OxmlElement('w:fldChar');begin.set(qn('w:fldCharType'),'begin')
        code=OxmlElement('w:instrText');code.set(qn('xml:space'),'preserve');code.text=instruction
        end=OxmlElement('w:fldChar');end.set(qn('w:fldCharType'),'end')
        run._r.extend([begin,code,end])
    field(footer,'PAGE');footer.add_run(' of ');field(footer,'NUMPAGES')
    for r in footer.runs:r.font.size=Pt(8)
    doc.core_properties.title=TITLE;doc.core_properties.subject='CM3720 academic technical report'
    doc.core_properties.author='';doc.core_properties.last_modified_by=''

    def p(text,style=None):return doc.add_paragraph(text,style)
    def table(headers,rows):
        t=doc.add_table(rows=1,cols=len(headers));t.style='Table Grid';t.autofit=True
        for i,title in enumerate(headers):
            cell=t.rows[0].cells[i];cell.text=title
            shade=OxmlElement('w:shd');shade.set(qn('w:fill'),'25476D');cell._tc.get_or_add_tcPr().append(shade)
            for run in cell.paragraphs[0].runs:run.font.color.rgb=RGBColor(255,255,255);run.bold=True
        repeat=OxmlElement('w:tblHeader');t.rows[0]._tr.get_or_add_trPr().append(repeat)
        for ri,row in enumerate(rows):
            cells=t.add_row().cells
            for i,value in enumerate(row):
                cells[i].text=str(value)
                if ri%2==0:
                    shade=OxmlElement('w:shd');shade.set(qn('w:fill'),'F3F5F8');cells[i]._tc.get_or_add_tcPr().append(shade)
        for row in t.rows:
            cant=OxmlElement('w:cantSplit');row._tr.get_or_add_trPr().append(cant)
            for cell in row.cells:
                for para in cell.paragraphs:
                    para.paragraph_format.space_after=Pt(3);para.paragraph_format.space_before=Pt(3)
                    para.paragraph_format.line_spacing=1
                    for run in para.runs:run.font.size=Pt(8.5 if len(headers)>4 else 9.1)
        doc.add_paragraph().paragraph_format.space_after=Pt(1)
    def picture(relative,max_height,caption):
        path=(OUT/relative).resolve();w,h=Image.open(path).size
        width=min(6.48,max_height*w/h);height=width*h/w
        para=doc.add_paragraph();para.alignment=WD_ALIGN_PARAGRAPH.CENTER
        para.paragraph_format.space_after=Pt(2)
        para.add_run().add_picture(str(path),width=Inches(width),height=Inches(height))
        if caption:p(caption,'Caption')
    def hyperlink(paragraph,text,url):
        rel=paragraph.part.relate_to(url,'http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink',is_external=True)
        link=OxmlElement('w:hyperlink');link.set(qn('r:id'),rel)
        run=OxmlElement('w:r');props=OxmlElement('w:rPr');color=OxmlElement('w:color');color.set(qn('w:val'),'25476D');props.append(color)
        run.append(props);text_el=OxmlElement('w:t');text_el.text=text;run.append(text_el);link.append(run);paragraph._p.append(link)

    p('UNIVERSITY OF MORATUWA').runs[0].font.size=Pt(12)
    p('Faculty of Information Technology').runs[0].font.size=Pt(11)
    p('\n\n')
    title=p('AgroMargin-LK');title.runs[0].font.size=Pt(30);title.runs[0].font.bold=True;title.runs[0].font.color.rgb=RGBColor.from_string('172E4D')
    subtitle=p('Explainable and Probabilistic Vegetable Retail Price Forecasting for Sri Lanka')
    subtitle.runs[0].font.size=Pt(19);subtitle.runs[0].font.color.rgb=RGBColor.from_string('25476D')
    p('\nCM3720 — Machine Learning\nIndividual assignment | Final technical report')
    p('\nStudent name: ____________________________________\nRegistration number: _______________________________')
    p(f"Prepared: 5 December 2026\nSource release: 1.0.0 | Audited base commit: {audit['source_commit'][:7]}")
    p('\nScope: historical retail snapshot, January 2017–September 2026.\nLive app verified: https://agromargin-lk.streamlit.app/ (5 December 2026). Dataset release link verified; reuse/display permission remains unresolved.')
    p('Identity fields are intentionally blank. Before submission, enter accurate student details and confirm compliance with the guideline that individual work must be your own.','Caption')
    doc.add_page_break()
    doc.add_heading('Abstract',0);p(ABSTRACT)
    contents=p('Contents');contents.runs[0].font.size=Pt(16);contents.runs[0].bold=True;contents.runs[0].font.color.rgb=RGBColor.from_string('172E4D')
    toc=p('');field(toc,'TOC \\o "1-1" \\h \\z \\u')
    for name in ['TOC 1','TOC Heading']:
        try:styles[name].font.name='Arial';styles[name].font.size=Pt(9);styles[name].paragraph_format.space_after=Pt(0)
        except KeyError:pass
    p('Evidence note: numeric claims are cross-checked against frozen artifacts; Assessment_Guidelines.pdf was reviewed, but no separate points rubric or page limit was supplied. Appendix images include actual local and live application captures.','Caption')
    for heading,blocks in report_pages(audit):
        doc.add_page_break();doc.add_heading(heading,1)
        for block in blocks:
            if block[0]=='p':p(block[1])
            elif block[0]=='h2':doc.add_heading(block[1],2)
            elif block[0]=='table':table(block[1],block[2])
            elif block[0]=='img':picture(block[1],block[2],block[3])
    doc.add_page_break();doc.add_heading('14  References and submission links',1)
    for index,(label,url) in enumerate(REFERENCES,1):
        para=p(f'[{index}] {label} ');hyperlink(para,'Source',url)
    doc.add_heading('Repository and release evidence',2)
    for label,url in [('Repository','https://github.com/Sinthujans23/AgroMargin-LK'),
                      ('Live application','https://agromargin-lk.streamlit.app/'),
                      ('Public processed CSV','https://github.com/Sinthujans23/AgroMargin-LK/releases/download/v1.0.0/vegetable_retail_prices_2017_2026.csv'),
                      ('Audited base commit','https://github.com/Sinthujans23/AgroMargin-LK/commit/'+audit['source_commit']),
                      ('Recorded hosted CI','https://github.com/Sinthujans23/AgroMargin-LK/actions/runs/'+str(audit['ci_evidence']['url'].rsplit('/',1)[-1]))]:
        para=p(label+': ');hyperlink(para,url,url)
    table(['Requested link','Actual status'],[['Official data source','DCS dashboard [1]'],['Public processed dataset URL','v1.0.0 release CSV (public download verified; reuse permission unverified)'],['Public deployment URL','https://agromargin-lk.streamlit.app/ ? HTTP 200; all eight pages verified 5 Dec 2026'],['Local app / MLflow','http://localhost:8501 / http://127.0.0.1:5000 (local services)']])
    p('Key evidence paths: results/final_evaluation/; results/models/*config.json; artifacts/model_manifest.json; artifacts/experiment_summary.json; results/monitoring/; deliverables/evidence/. The source ZIP omits private model/data inputs; obtain authorized artifacts separately for full integration reproduction.','Caption')
    appendices=[('A  Application evidence: overview and forecasting',[('overview_detail.png','Actual Overview page; DCS historical snapshot and primary test MAE.'),('price_forecasting_detail.png','Actual Price Forecasting page; 2026-10-W1 follows the dataset ending 2026-09-W4.')]),
                ('B  Application evidence: risk and explainability',[('price_risk_analysis_detail.png','Actual Price Risk Analysis page; heuristic width category and separate probabilities.'),('explainable_ai_detail.png','Actual Explainable AI page; native EBM price contribution evidence.')]),
                ('C  Application evidence: comparison and performance',[('vegetable_comparison_detail.png','Actual Vegetable Comparison page with historical source prices.'),('model_performance_detail.png','Actual Model Performance page with the frozen eight-model evaluation.')]),
                ('D  Application evidence: lifecycle and tracking',[('data_mlops_detail.png','Actual Data & MLOps page; provenance and local integrity evidence.'),('data_drift_monitoring.png','Actual offline feature drift section; training-through-2024 versus held-out-2026 comparison.'),('mlflow_experiments.png','Actual MLflow model-training view; nine retrospective evaluations and three separate packaging runs.'),('about_detail.png','Actual About page from the same local application session.')]),
                ('E  Live application evidence',[('deployed_price_forecasting.png','Actual public Streamlit forecast page captured in a fresh browser session; snapshot 2026-09-W4 predicts 2026-10-W1.')]),
                ('F  Hosted CI evidence',[('github_actions.png','Actual public GitHub Actions run captured in a fresh browser context. Two jobs passed; trusted-artifact integration was skipped.')])]
    for title,shots in appendices:
        doc.add_page_break();doc.add_heading('Appendix '+title,1)
        for filename,caption in shots:picture('screenshots/'+filename,4.45,caption+' Captured 5 December 2026; full-resolution files accompany this report.')
    update=OxmlElement('w:updateFields');update.set(qn('w:val'),'true');doc.settings.element.append(update)
    path=OUT/'AgroMargin-LK_Report.docx';doc.save(path)
    return path


def build_presentation(audit):
    from pptx import Presentation
    from pptx.util import Inches, Pt
    from pptx.dml.color import RGBColor
    from pptx.enum.shapes import MSO_SHAPE
    from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
    from pptx.chart.data import CategoryChartData
    from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION
    from PIL import Image
    prs=Presentation();prs.slide_width=Inches(13.333);prs.slide_height=Inches(7.5)
    prs.core_properties.title=TITLE;prs.core_properties.author='';prs.core_properties.last_modified_by=''
    navy='172E4D';blue='25476D';slate='64748B';charcoal='293340';light='E2E8F0'
    def text(slide,x,y,w,h,value,size=22,bold=False,color=charcoal):
        shape=slide.shapes.add_textbox(Inches(x),Inches(y),Inches(w),Inches(h))
        frame=shape.text_frame;frame.word_wrap=True;frame.margin_left=frame.margin_right=0
        frame.margin_top=frame.margin_bottom=0
        for i,line in enumerate(value.split('\n')):
            p=frame.paragraphs[0] if i==0 else frame.add_paragraph();p.text=line
            p.font.name='Arial';p.font.size=Pt(size);p.font.bold=bold;p.font.color.rgb=RGBColor.from_string(color)
            p.space_after=Pt(10)
        return shape
    def rect(slide,x,y,w,h,color='F3F5F8',line=light):
        s=slide.shapes.add_shape(MSO_SHAPE.RECTANGLE,Inches(x),Inches(y),Inches(w),Inches(h))
        s.fill.solid();s.fill.fore_color.rgb=RGBColor.from_string(color);s.line.color.rgb=RGBColor.from_string(line)
        return s
    def bullets(slide,lines,x=.65,y=1.65,w=12.0,size=24,gap=1.0):
        for i,line in enumerate(lines):
            rect(slide,x,y+i*gap+.16,.07,.07,blue,blue);text(slide,x+.25,y+i*gap,w-.3,.85,line,size)
    def image_fit(slide,path,x,y,w,h):
        iw,ih=Image.open(path).size;scale=min(w/iw,h/ih);ww,hh=iw*scale,ih*scale
        slide.shapes.add_picture(str(path),Inches(x+(w-ww)/2),Inches(y+(h-hh)/2),width=Inches(ww),height=Inches(hh))
    def bar(slide,names,values,x,y,w,h,colors,max_scale,fmt='0.00'):
        data=CategoryChartData();data.categories=names;data.add_series('Actual saved result',values)
        chart=slide.shapes.add_chart(XL_CHART_TYPE.BAR_CLUSTERED,Inches(x),Inches(y),Inches(w),Inches(h),data).chart
        chart.has_legend=False;chart.chart_style=10
        chart.has_title=False
        chart.category_axis.tick_labels.font.name='Arial';chart.category_axis.tick_labels.font.size=Pt(15)
        chart.value_axis.tick_labels.font.name='Arial';chart.value_axis.tick_labels.font.size=Pt(13)
        chart.value_axis.minimum_scale=0;chart.value_axis.maximum_scale=max_scale
        chart.value_axis.has_major_gridlines=True;chart.value_axis.major_gridlines.format.line.color.rgb=RGBColor.from_string(light)
        plot=chart.plots[0];plot.gap_width=45;plot.has_data_labels=True
        plot.data_labels.font.name='Arial';plot.data_labels.font.size=Pt(14);plot.data_labels.number_format=fmt
        plot.data_labels.position=XL_LABEL_POSITION.OUTSIDE_END
        for point,color in zip(chart.series[0].points,colors):point.format.fill.solid();point.format.fill.fore_color.rgb=RGBColor.from_string(color)
        return chart
    for index,s in enumerate(SLIDES):
        slide=prs.slides.add_slide(prs.slide_layouts[6]);slide.background.fill.solid();slide.background.fill.fore_color.rgb=RGBColor(255,255,255)
        rect(slide,.55,7.02,12.23,.012,light,light)
        text(slide,.6,7.13,11,.22,'CM3720  |  AgroMargin-LK  |  Live app and release dataset link verified; rights unresolved',10,color=slate)
        text(slide,12.2,7.1,.55,.25,f'{index+1}/9',11,color=slate)
        if index>0:
            text(slide,.6,.4,12.1,.85,s['title'],30,True,navy)
            rect(slide,.6,1.3,12.1,.018,light,light)
        if index==0:
            text(slide,.8,1.0,11.8,.8,'AgroMargin-LK',44,True,navy)
            text(slide,.8,2.05,11.5,1.75,s['subtitle'],30,color=blue)
            rect(slide,.8,4.1,10.9,.025,light,light)
            text(slide,.8,4.55,11.5,1.2,'University of Moratuwa | Faculty of Information Technology\nCM3720 — Machine Learning | Individual assignment',21)
            text(slide,.8,6.0,11.5,.55,'Student name / registration: ____________________    |    5 December 2026',16,color=slate)
        elif index==1:bullets(slide,s['bullets'],y=1.75,size=25,gap=1.08)
        elif index==2:
            for x,number,label in [(.7,'11,232','historical records'),(4.95,'24','vegetable varieties'),(9.15,'249','missing prices (2.22%)')]:
                text(slide,x,1.9,3.6,.8,number,40,True,blue);text(slide,x,2.85,3.65,.7,label,21)
            rect(slide,.7,3.85,11.9,.025,light,light)
            bullets(slide,['January 2017–September 2026; 10,983 available prices.','Official DCS retail data, LKR/kg; four reporting slots per month.','Missing reasons retained; reuse permission not verified.'],x=.7,y=4.2,w=11.9,size=23,gap=.72)
        elif index==3:
            text(slide,.7,1.65,11.9,.9,'24 inputs: product context + calendar + lags + shifted rolling history',23)
            lengths=[6.5,2.25,2.65];xs=[.7,7.2,9.45]
            for x,w,title,count in zip(xs,lengths,['TRAIN ≤2024','VAL 2025','TEST 2026'],['8,393 rows','1,130 rows','850 rows']):
                rect(slide,x,3.0,w,1.45,'F3F5F8',blue);text(slide,x+.17,3.2,w-.3,.45,title,21,True,navy);text(slide,x+.17,3.85,w-.3,.45,count,22)
            text(slide,.7,5.05,11.8,1.35,'Reindex before shifting; never impute targets.\nFit preprocessing on training only; retain the chronological information set.',23)
            text(slide,.7,6.45,11.9,.35,'Rolling one-step test: observed earlier test prices may supply later lag features.',16,color=slate)
        elif index==4:
            text(slide,.7,1.6,11.9,.6,'All three frozen bundles use the same prior-only feature information.',23)
            for x,title,body in [(.7,'Optimized EBM','Log-return target\nAlpha = 0.50\nNative explanations'),(4.9,'Point NGBoost','Residual target\nAlpha = 0.75\nPrimary point price'),(9.1,'Probabilistic NGBoost','Normal log return\nSelected by NLL\nSeparate intervals')]:
                rect(slide,x,2.5,3.55,2.65,'F3F5F8',light);text(slide,x+.16,2.7,3.22,.8,title,23,True,blue);text(slide,x+.16,3.65,3.2,1.5,body,22)
            text(slide,.7,5.8,11.8,.95,'Validation MAE selects point models; likelihood selects uncertainty.\nDirect, residual and log-return targets were compared.',22)
        elif index==5:
            rows=list(reversed(audit['model_comparison']))
            names=[r['Model'].replace('_',' ') for r in rows];values=[r['MAE'] for r in rows]
            colors=[blue if r['Model']=='Optimized_NGBoost' else '527DA5' if r['Model']=='Optimized_EBM' else '94A3B8' for r in rows]
            bar(slide,names,values,.55,1.7,8.0,4.95,colors,155)
            text(slide,8.85,1.9,3.75,.5,'PRIMARY TEST MAE',17,True,slate)
            text(slide,8.85,2.55,3.8,.8,'29.6130',38,True,navy)
            text(slide,8.85,3.35,3.8,1.2,'LKR/kg\n7.30% below Naive',23,color=blue)
            text(slide,8.85,4.9,3.8,1.35,'Original NGBoost leads RMSE and R².\nNo all-metric dominance.',19)
            text(slide,.7,6.65,11.5,.25,'Source: frozen final_model_comparison.csv. Bars show MAE (LKR/kg), lower is better.',12,color=slate)
        elif index==6:
            import pandas as pd
            imp=pd.read_csv(ROOT/'results/explainability/ebm_global_importance.csv').head(6).iloc[::-1]
            text(slide,.7,1.65,6.2,.5,'EBM global term importance (%)',22,True,blue)
            bar(slide,imp.Feature.tolist(),imp.Importance_pct.tolist(),.55,2.4,6.7,3.4,[blue]*6,23,fmt='0.0')
            text(slide,7.8,1.7,4.7,.6,'90% nominal interval',24,True,navy)
            text(slide,7.8,2.5,4.7,.8,'94.47%',38,True,blue)
            text(slide,7.8,3.4,4.7,.6,'calibrated test coverage',21)
            text(slide,7.8,4.15,4.75,1.6,'Uncalibrated: 94.24%\nWidth: 157.61 → 167.20 LKR\nCalibration reused selection data.',20)
            text(slide,.7,6.35,11.9,.55,'Added: on-demand NGBoost SHAP. Explanations describe model output, not causes.',18,color=slate)
        elif index==7:
            image_fit(slide,OUT/'screenshots/deployed_price_forecasting.png',.6,1.52,7.4,5.2)
            text(slide,8.3,1.7,4.3,.6,'SHAP source pushed',23,True,blue)
            bullets(slide,['CI tests and Linux smoke passed','On-demand NGBoost SHAP added','9 retrospective runs','8 app pages verified before update','Live SHAP rollout not yet confirmed'],x=8.25,y=2.6,w=4.2,size=18,gap=.73)
            text(slide,.65,6.65,7.5,.25,'Live: agromargin-lk.streamlit.app | snapshot 2026-09-W4 → forecast 2026-10-W1.',12,color=slate)
        elif index==8:bullets(slide,s['bullets'],y=1.75,size=25,gap=1.08)
        notes=slide.notes_slide.notes_text_frame
        notes.text=s['script']+f"\n\nTiming budget: {s['seconds']} seconds.\nEvidence: frozen repository artifacts and submission audit.\nDo not read this evidence note aloud."
    path=OUT/'AgroMargin-LK_Presentation.pptx';prs.save(path)
    timing=dict(slides=len(SLIDES),budget_seconds=sum(s['seconds'] for s in SLIDES),
                spoken_words=sum(len(s['script'].split()) for s in SLIDES),assumed_words_per_minute=120,pause_allowance_seconds=20)
    timing['estimated_seconds']=timing['spoken_words']/2+20
    assert timing['budget_seconds']<=300 and timing['estimated_seconds']<=300
    (OUT/'evidence/presentation_timing.json').write_text(json.dumps(timing,indent=2),encoding='utf-8')
    return path


if __name__=='__main__':
    audit=json.loads((ROOT/'reports/submission_audit.json').read_text())
    print(build_report(audit));print(build_presentation(audit))
