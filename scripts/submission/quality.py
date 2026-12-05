"""Verify openable document packages, PDF rendering, evidence and protected bytes."""
import hashlib
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET
import zipfile

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'deliverables'


def main():
    import pypdfium2 as pdfium
    from PIL import Image, ImageDraw
    from docx import Document
    from pptx import Presentation
    audit=json.loads((ROOT/'reports/submission_audit.json').read_text())
    assert all(hashlib.sha256((ROOT/p).read_bytes()).hexdigest()==v for p,v in audit['protected_checksums'].items())
    Document(OUT/'AgroMargin-LK_Report.docx')
    prs=Presentation(OUT/'AgroMargin-LK_Presentation.pptx');assert len(prs.slides)==9
    assert all(slide.notes_slide.notes_text_frame.text.strip() for slide in prs.slides)
    tests=ET.parse(OUT/'evidence/pytest.xml').getroot()
    counts={k:sum(int(s.get(k,0)) for s in tests.iter('testsuite')) for k in ['tests','failures','errors','skipped']}
    assert counts==dict(tests=98,failures=0,errors=0,skipped=0)
    report={};renderdir=OUT/'evidence/pdf_renders';renderdir.mkdir(parents=True,exist_ok=True)
    for stem in ['AgroMargin-LK_Report','AgroMargin-LK_Presentation']:
        pdf=pdfium.PdfDocument(str(OUT/(stem+'.pdf')))
        texts=[];thumbs=[]
        for i in range(len(pdf)):
            page=pdf[i];text=page.get_textpage().get_text_range();texts.append(text)
            img=page.render(scale=1.15).to_pil().convert('RGB');img.save(renderdir/f'{stem}_{i+1:02}.png')
            thumb=img.copy();thumb.thumbnail((370,510));thumbs.append(thumb)
        cols=4 if stem.endswith('Report') else 3;rows=(len(thumbs)+cols-1)//cols
        cellw,cellh=(395,550) if cols==4 else (560,345)
        sheet=Image.new('RGB',(cols*cellw,rows*cellh),'#E2E8F0');draw=ImageDraw.Draw(sheet)
        for i,thumb in enumerate(thumbs):
            if cols==3:
                thumb=Image.open(renderdir/f'{stem}_{i+1:02}.png');thumb.thumbnail((540,310))
            x=(i%cols)*cellw+(cellw-thumb.width)//2;y=(i//cols)*cellh+24
            sheet.paste(thumb,(x,y));draw.text((x,y-18),f'{i+1}',fill='#172E4D')
        sheet.save(OUT/'evidence'/('report_contact_sheet.png' if cols==4 else 'presentation_contact_sheet.png'))
        report[stem]=dict(pages=len(pdf),pdf_rendered_pages=len(thumbs),page_words=[len(t.split()) for t in texts])
        joined='\n'.join(texts)
        if stem.endswith('Report'):
            for phrase in ['29.6130','30.0255','11,232','10,373','249','98','94.47']:
                assert phrase in joined,phrase
            for stale in ['63 tests','public launch pending','no verified public instance']:
                assert stale not in joined,stale
            for phrase in ['FIXME','TODO','Lorem ipsum','INSERT TITLE']:
                assert phrase not in joined,phrase
        else:assert len(pdf)==9
    # Every editable Office package and ZIP must have valid CRCs and XML.
    for filename in ['AgroMargin-LK_Report.docx','AgroMargin-LK_Presentation.pptx','AgroMargin-LK_Source.zip']:
        with zipfile.ZipFile(OUT/filename) as z:
            assert z.testzip() is None
            for n in z.namelist():
                if n.endswith('.xml'):
                    ET.fromstring(z.read(n))
    timing=json.loads((OUT/'evidence/presentation_timing.json').read_text())
    assert timing['budget_seconds']<=300 and timing['estimated_seconds']<=300
    required=['overview.png','price_forecasting.png','price_risk_analysis.png','explainable_ai.png','vegetable_comparison.png','model_performance.png','data_mlops.png','about.png','mlflow_experiments.png','data_drift_monitoring.png','github_actions.png','deployed_initial.png','deployed_overview.png','deployed_price_forecasting.png','deployed_price_risk_analysis.png','deployed_explainable_ai.png','deployed_vegetable_comparison.png','deployed_model_performance.png','deployed_data_mlops.png','deployed_about.png']
    for name in required:
        im=Image.open(OUT/'screenshots'/name);im.verify()
    links=json.loads((OUT/'evidence/link_checks.json').read_text())
    assert len(links)==14 and all(r['verified'] for r in links)
    live=json.loads((OUT/'evidence/live_deployment_verification.json').read_text(encoding='utf-8'))
    assert live['status']=='verified_all_eight_pages' and live['http_status']==200
    report.update(tests=counts,protected_models_and_results_unchanged=True,screenshot_count=len(required),
                  presentation_timing=timing,verified_public_reference_links=len(links),source_zip_bytes=(OUT/'AgroMargin-LK_Source.zip').stat().st_size,
                  office_native_open=json.loads((OUT/'evidence/office_export.json').read_text()),
                  live_deployment=dict(url=live['url'],http_status=live['http_status'],status=live['status'],pages=len(live['pages'])),
                  publication='Public app and v1.0.0 processed CSV release asset verified; reuse/display permission remains unverified',
                  pending=['Student identity','Human timed rehearsal','DCS reuse/display permission for public CSV/app/model assets','Moodle submission status after 4 December 2026','Student review of individual-work/citation requirements'])
    (OUT/'evidence/quality_summary.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    checks=['# Final submission checklist','',
        'This checklist is cross-checked against the supplied Assessment_Guidelines.pdf. It distinguishes completed technical evidence from dataset publication and student actions.','',
        '## Completed local deliverables','',
        '- [x] Editable Word report and native-export PDF created; opened in Microsoft Word.',
        '- [x] Nine-slide editable PowerPoint with speaker notes and native-export PDF; opened in Microsoft PowerPoint.',
        '- [x] All PDF pages/slides rendered for inspection; package XML/CRC checks passed.',
        '- [x] Seven accurate architecture diagrams and real evidence plots prepared.',
        '- [x] All eight local and all eight public dashboard pages captured; actual MLflow, feature-drift and GitHub Actions evidence screenshots saved.',
        '- [x] Viva preparation contains 69 implementation-specific questions and answers.',
        '- [x] Dataset card finalized with schema, counts, reproduction, attribution and unverified rights status.',
        '- [ ] The recorded 98-test run predates SHAP integration; validate the updated source on CI before claiming current test coverage.',
        '- [x] Public app https://agromargin-lk.streamlit.app/ returned HTTP 200 and all eight page headings loaded in a fresh browser on 5 December 2026.',
        '- [x] Earlier clean Linux evidence confirms 24 forecasts and all eight pages; hosted CI evidence distinguishes two successful jobs and skipped artifact integration.',
        '- [x] Source ZIP excludes data, model binaries, virtual environments, caches, secrets, databases and per-record predictions; CRC and member hashes verified.',
        '- [x] References and official/repository links recorded; public CSV release URL included and technically verified.',
        '- [x] Submission artifacts remain local and are ignored by Git; no data-containing reports/screenshots were published.','',
        '## Student actions and unresolved assignment/publication requirements','',
        '- [ ] Enter real student name and registration number on the report/deck; identity fields are intentionally blank.',
        '- [x] Assessment_Guidelines.pdf reviewed; it specifies no separate points rubric or report page limit.',
        '- [ ] Ensure your submission complies with the guideline that individual work must be your own and that libraries, documentation and online sources are cited.',
        '- [ ] Rehearse aloud within five minutes. The planned budget is 270 seconds; a word-count estimate is not a measured human delivery.',
        '- [x] Public v1.0.0 CSV release link added to README/report and technically verified.',
        '- [ ] Resolve applicable DCS reuse/public-display permission for the already-public data/app/model assets; record the applicable terms.',
        '- [ ] Recheck the live app at marking time; today’s fresh-browser check does not guarantee future uptime.',
        '- [ ] The guideline deadline was 4 December 2026; if not already submitted, confirm Moodle status and expect possible late marks.','',
        '## Verified counts','',
        f"- Report: {report['AgroMargin-LK_Report']['pages']} pages. Presentation: 9 slides and 9 PDF pages.",
        f"- Source ZIP: {report['source_zip_bytes']:,} bytes.",
        f"- Speaking plan: {timing['budget_seconds']} seconds; {timing['spoken_words']} spoken-script words; approximately {timing['estimated_seconds']:.1f} seconds at 120 words/minute plus 20 seconds pauses.",
        '- Historical snapshot: 2017-01-W1 to 2026-09-W4; next-snapshot forecast 2026-10-W1, not live December 2026.',
        '- Frozen model results: optimized NGBoost MAE 29.6130 LKR/kg; optimized EBM MAE 30.0255; observed MAE improvement 7.30%.','']
    (OUT/'SUBMISSION_CHECKLIST.md').write_text('\n'.join(checks),encoding='utf-8')
    print(json.dumps(report,indent=2))


if __name__=='__main__':main()
