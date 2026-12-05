"""Use installed Microsoft Office to open, paginate and export the editable files."""
import json
from pathlib import Path
import time

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'deliverables'


def main():
    import pythoncom
    import win32com.client
    pythoncom.CoInitialize()
    evidence={}
    word=None;presentation=None;powerpoint=None;document=None
    try:
        word=win32com.client.DispatchEx('Word.Application')
        word.Visible=False;word.DisplayAlerts=0
        document=word.Documents.Open(str(OUT/'AgroMargin-LK_Report.docx'),ReadOnly=False,AddToRecentFiles=False)
        document.Fields.Update()
        for toc in document.TablesOfContents:toc.Update()
        document.Repaginate();document.Save()
        evidence['report_pages']=document.ComputeStatistics(2)
        document.ExportAsFixedFormat(str(OUT/'AgroMargin-LK_Report.pdf'),17,OpenAfterExport=False,CreateBookmarks=1)
        document.Close(False);document=None
        word.Quit();word=None
        powerpoint=win32com.client.DispatchEx('PowerPoint.Application')
        presentation=powerpoint.Presentations.Open(str(OUT/'AgroMargin-LK_Presentation.pptx'),ReadOnly=True,Untitled=False,WithWindow=False)
        evidence['slides']=presentation.Slides.Count
        # SaveAs PDF avoids a pywin32 optional PrintRange COM conversion issue.
        presentation.SaveAs(str(OUT/'AgroMargin-LK_Presentation.pdf'),32)
        render=OUT/'evidence/slide_renders';render.mkdir(parents=True,exist_ok=True)
        for i in range(1,presentation.Slides.Count+1):
            presentation.Slides(i).Export(str(render/f'slide_{i:02}.png'),'PNG',1600,900)
        presentation.Close();presentation=None
        powerpoint.Quit();powerpoint=None
        evidence.update(word_open_verified=True,powerpoint_open_verified=True,pdf_export_engine='Installed Microsoft Office native export')
        (OUT/'evidence/office_export.json').write_text(json.dumps(evidence,indent=2),encoding='utf-8')
        print(json.dumps(evidence,indent=2))
    finally:
        if document is not None:document.Close(False)
        if presentation is not None:presentation.Close()
        if word is not None:word.Quit()
        if powerpoint is not None:powerpoint.Quit()
        pythoncom.CoUninitialize()


if __name__=='__main__':main()
