from io import BytesIO
from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer
from reportlab.lib.styles import getSampleStyleSheet
from xml.sax.saxutils import escape

def pdf(run,profiles):
    b=BytesIO(); styles=getSampleStyleSheet(); story=[Paragraph('DataPattern | DataSentinel',styles['Title']),Paragraph('Data Quality Report',styles['Heading1'])]
    for k,v in run.items(): story.append(Paragraph(escape(f'{k}: {v}'),styles['Normal']))
    story.append(Spacer(1,12)); story.append(Paragraph('Column profiles',styles['Heading2']))
    for p in profiles: story.append(Paragraph(escape(f"{p['column_name']} — {p['data_type']}; nulls: {p['null_count']}; approximate distinct: {p['distinct_count']}"),styles['Normal']))
    SimpleDocTemplate(b).build(story); return b.getvalue()
