import io,re,os
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from urllib.parse import urlsplit
import fitz
ROOT=Path(__file__).resolve().parent
SITE=ROOT/'public'
PDF=SITE/'assets'/'Mohsen-Necoo-Lebenslauf.pdf'
def dated_pdf(today=None):
    stamp=(today or datetime.now(ZoneInfo('Europe/Berlin')).date()).strftime('%d.%m.%Y')
    doc=fitz.open(PDF)
    replacements=[]
    for i,page in enumerate(doc):
        found=[]
        for block in page.get_text('dict')['blocks']:
            for line in block.get('lines',[]):
                for span in line['spans']:
                    if re.fullmatch(r'Burg,\s*\d{2}\.\d{2}\.\d{4}',span['text'].strip()):
                        found.append(span)
        for span in found:
            page.add_redact_annot(fitz.Rect(span['bbox']),fill=(1,1,1))
        if found:
            page.apply_redactions(images=0,graphics=0)
        for span in found:
            page.insert_text(span['origin'],'Burg, '+stamp,fontname='helv',fontsize=span['size'],color=(0,0,0))
            replacements.append(i)
    if len(replacements)!=1:raise RuntimeError('Expected exactly one CV date')
    doc.set_metadata({**doc.metadata,'modDate':datetime.now(ZoneInfo('Europe/Berlin')).strftime('D:%Y%m%d%H%M%S')})
    result=doc.tobytes(garbage=4,deflate=True)
    doc.close()
    return result,stamp
class Handler(SimpleHTTPRequestHandler):
    def __init__(self,*args,**kwargs):super().__init__(*args,directory=str(SITE),**kwargs)
    def do_GET(self):
        path=urlsplit(self.path).path
        if path in ['/download.pdf','/assets/Mohsen-Necoo-Lebenslauf.pdf']:
            try:data,stamp=dated_pdf()
            except Exception:
                self.send_error(500,'PDF generation failed');return
            self.send_response(200)
            self.send_header('Content-Type','application/pdf')
            self.send_header('Content-Disposition',f'attachment; filename="Mohsen-Necoo-Lebenslauf-{stamp}.pdf"')
            self.send_header('Cache-Control','no-store, no-cache, must-revalidate, max-age=0')
            self.send_header('Pragma','no-cache')
            self.send_header('Content-Length',str(len(data)))
            self.end_headers();self.wfile.write(data);return
        if path=='/health':
            self.send_response(200);self.send_header('Content-Type','text/plain');self.end_headers();self.wfile.write(b'ok');return
        super().do_GET()
    def end_headers(self):
        self.send_header('X-Content-Type-Options','nosniff')
        if self.path.endswith(('.html','.js','.css')) or self.path=='/':self.send_header('Cache-Control','no-cache')
        super().end_headers()
if __name__=='__main__':ThreadingHTTPServer(('0.0.0.0',int(os.getenv('PORT','7860'))),Handler).serve_forever()
