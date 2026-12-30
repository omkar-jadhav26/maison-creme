from datetime import date
from decimal import Decimal
from django.http import HttpResponse


def workbook(data,start,end,grain):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.chart import BarChart, Reference
    from openpyxl.utils import get_column_letter
    from textwrap import wrap
    def number(v):
        return Decimal(str(v).replace(',','')) if v!='N/A' else v
    summary=[(n,number(v)) for n,v,_ in data['cards']]
    margin=data['cards'][-1][-1].split()[-1]
    summary.extend([('Tax',number(data['tax'])),('Total incl. tax',summary[0][1]+number(data['tax'])),
                    ('Gross margin',Decimal(margin[:-1])/100 if margin.endswith('%') else 'N/A')])
    trend=[(date.fromisoformat(d),number(v)) for d,v,h in data['points']]
    details=[(name,label,number(v) if unit.startswith('INR') else v,unit)
             for name,unit,items in data['groups'] for label,v in items]
    product_rows = [(r['id'],r['name'],r['units'],r['net'],
                     r['cost'] if r['cost'] is not None else 'N/A',
                     r['profit'] if r['profit'] is not None else 'N/A',
                     r['margin']/100 if r['margin'] is not None else 'N/A',r['basis'])
                    for r in data['products']]
    details += [('Review order',str(key),'Check net sales','Order ID') for key in data['issues']]
    book=Workbook()
    book.remove(book.active)
    for name,headers,widths,rows in [
        ('Overview',['Metric','Value'],[42,32],summary),
        ('Sales',['Period start','Net sales (INR)'],[32,40],trend),
        ('Breakdown',['Section','Item','Value','Unit'],[30,46,31,24],details),
        ('Profitability',['ID','Product','Units','Net sales','Cost','Est. profit','Margin','Cost source'],
         [10,35,12,18,18,18,16,35],product_rows)]:
        sh=book.create_sheet(name)
        sh.freeze_panes='A5'
        sh.sheet_view.showGridLines=False
        for col,w in enumerate(widths,1):
            sh.column_dimensions[get_column_letter(col)].width=w
        for i,title in enumerate([f'Maison Crème    /    {name}',f'DEMO    {start} to {end}    /    INR    /    IST    /    By {grain}'],1):
            sh.merge_cells(start_row=i,end_row=i,start_column=1,end_column=len(widths))
            cell=sh.cell(i,1,title)
            cell.font=Font(name='Georgia',size=16 if i==1 else 10,color='FFF4DB')
            cell.fill=PatternFill('solid',fgColor='35251F')
            cell.alignment=Alignment(vertical='center',indent=1)
            sh.row_dimensions[i].height=32
        for r,row in enumerate([headers]+rows,4):
            height=26
            for j,v in enumerate(row,1):
                cell=sh.cell(r,j,v)
                if isinstance(v,str):
                    cell.data_type='s'
                    height=max(height,18*len(wrap(v,widths[j-1]-5))+8)
                elif isinstance(v,date):
                    cell.number_format='dd mmm yyyy'
                elif isinstance(v,Decimal):
                    cell.number_format='0.00%' if name=='Profitability' and j==7 else '0.0%' if row[0]=='Gross margin' else '0' if row[0]=='Paid orders' else '#,##0.00'
                cell.font=Font(name='Calibri',size=11,bold=r==4,color='FFFFFF' if r==4 else '30251F')
                cell.fill=PatternFill('solid',fgColor='215445' if r==4 else 'F6F1E8' if r%2 else 'FFFEFA')
                cell.alignment=Alignment(vertical='center',wrap_text=True,indent=1,horizontal='left' if isinstance(v,str) else 'right')
            sh.row_dimensions[r].height=height
        if name!='Overview':
            sh.auto_filter.ref=f'A4:{get_column_letter(len(widths))}{len(rows)+4}'
    chart=BarChart()
    chart.type,chart.title,chart.legend='col',f'Net sales per {grain} (INR)',None
    chart.add_data(Reference(book['Sales'],min_col=2,min_row=5,max_row=len(trend)+4))
    chart.set_categories(Reference(book['Sales'],min_col=1,min_row=5,max_row=len(trend)+4))
    chart.series[0].graphicalProperties.solidFill='276957'
    chart.width,chart.height=13,7
    book['Overview'].add_chart(chart,'A16')
    for i,line in enumerate(['Net sales exclude tax and use paid orders by order date.',
                             'Gross profit uses checkout costs or legacy catalogue estimates before expenses.',
                             'Stock and recipe allowances are current.'],12):
        book['Overview'].merge_cells(f'A{i}:B{i}')
        book['Overview'].cell(i,1,line)
    response=HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    response['Content-Disposition']=f'attachment; filename="Maison-{start}-{end}-{grain}.xlsx"'
    book.save(response)
    return response


def financial_chart(pdf,data,grain):
    from reportlab.lib.colors import HexColor
    for i,(name,value,_) in enumerate(data['cards']):
        x=30+i*135
        pdf.setFillColor(HexColor('#205747' if not i else '#F6F1E7'))
        pdf.roundRect(x,662,130,68,5,fill=1,stroke=0)
        pdf.setFillColor(HexColor('#FFFFFF' if not i else '#35251F'))
        pdf.setFont('Helvetica',9)
        pdf.drawString(x+7,708,name.upper())
        pdf.setFont('Times-Bold',min(17,114/pdf.stringWidth(str(value),'Times-Bold',1)))
        pdf.drawString(x+7,680,str(value))
    pdf.setFont('Times-Roman',17)
    pdf.drawString(30,631,f'Net sales by {grain}')
    points=data['points']
    pdf.setFont('Helvetica',9)
    step=535/len(points)
    for i,(d,v,h) in enumerate(points):
        x=30+step*(i+.5)
        w=min(70,step*.75)
        pdf.setFillColor(HexColor('#205747'))
        pdf.rect(x-w/2,503,w,h,fill=1,stroke=0)
        if len(points)<=7:
            pdf.drawCentredString(x,510+h,v)
            pdf.drawCentredString(x,487,d)
    if len(points)>7:
        pdf.drawString(30,487,points[0][0])
        pdf.drawRightString(565,487,points[-1][0])
    pdf.setStrokeColor(HexColor('#BFA582'))
    pdf.line(30,503,565,503)
    pdf.setFillColor(HexColor('#35251F'))
