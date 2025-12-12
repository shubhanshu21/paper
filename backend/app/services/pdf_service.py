from io import BytesIO
from datetime import datetime
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_RIGHT
from reportlab.lib.units import cm, inch
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, KeepInFrame, Image
from reportlab.platypus.doctemplate import PageTemplate, BaseDocTemplate
from reportlab.graphics.shapes import Drawing
from reportlab.graphics.charts.lineplots import LinePlot
from reportlab.graphics.charts.piecharts import Pie
from reportlab.graphics.charts.legends import Legend
from reportlab.graphics.charts.axes import XCategoryAxis, YValueAxis

def format_currency(value):
    return f"₹{0:,.2f}" if value is None else f"₹{value:,.2f}"

def format_percent(value):
    return f"{value:.1f}%" if value is not None else "0.0%"

def generate_portfolio_pdf(report_data):
    """
    Generate PDF report from portfolio data.
    """
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=2*cm,
        leftMargin=2*cm,
        topMargin=2*cm,
        bottomMargin=2*cm
    )
    
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        'Title',
        parent=styles['Title'],
        fontSize=20,
        spaceAfter=30,
        alignment=TA_CENTER
    )
    heading_style = ParagraphStyle(
        'Heading2',
        parent=styles['Heading2'],
        spaceAfter=12
    )
    
    story = []
    
    # Title
    generated_date = report_data.get('generated_date', datetime.utcnow().isoformat())
    title_text = f"<b>Portfolio Report</b><br/><font size=12>Generated on {generated_date[:10]}</font>"
    story.append(Paragraph(title_text, title_style))
    story.append(Spacer(1, 20))
    
    # Portfolio Summary
    story.append(Paragraph("Portfolio Summary", heading_style))
    summary = report_data.get('summary', {})
    summary_data = [
        ['Metric', 'Value'],
        ['Cash Balance', format_currency(summary.get('cash_balance'))],
        ['Total Invested', format_currency(summary.get('total_invested'))],
        ['Total Value', format_currency(summary.get('total_value'))],
        ['Total P&L', format_currency(summary.get('total_pnl'))],
        ['Today P&L', format_currency(summary.get('today_pnl'))],
    ]
    summary_table = Table(summary_data, colWidths=[4*cm, 6*cm])
    summary_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (0, 0), 'Helvetica-Bold'),
        ('FONTSIZE', 0, 0, 14),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
        ('BACKGROUND', (0, 1), (-1, -1), colors.lightgrey),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.black),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
    ]))
    story.append(summary_table)
    story.append(Spacer(1, 20))
    
    # Holdings Table
    holdings = report_data.get('holdings', [])
    story.append(Paragraph("Holdings", heading_style))
    if holdings:
        holdings_data = [['Symbol', 'Company', 'Qty', 'Avg Buy', 'Curr Price', 'Value', 'P&L', 'P&L %']] + \
                        [[h['symbol'], h['company_name'] or '', 
                          f"{h['quantity']:.2f}", format_currency(h['avg_buy_price']),
                          format_currency(h['current_price']), format_currency(h['current_value']),
                          format_currency(h['pnl']), format_percent(h['pnl_percent'])] 
                         for h in holdings]
        holdings_table = Table(holdings_data, colWidths=[1.2*cm, 3*cm, 1*cm, 1.5*cm, 1.5*cm, 1.5*cm, 1.2*cm, 1.2*cm])
        holdings_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.darkblue),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('FONTNAME', (0, 0), (0, 0), 'Helvetica-Bold'),
            ('FONTSIZE', 0, 0, 12),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
            ('BACKGROUND', (0, 1), (-1, -1), colors.lightblue),
            ('GRID', (0, 0), (-1, -1), 1, colors.black),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.lightgrey]),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ]))
        story.append(holdings_table)
    else:
        story.append(Paragraph("No holdings found.", styles['Normal']))
    story.append(Spacer(1, 20))
    
    # Transaction History
    transactions = report_data.get('transactions', [])
    story.append(Paragraph("Transaction History", heading_style))
    if transactions:
        trans_data = [['Date', 'Type', 'Symbol', 'Qty', 'Price', 'Total', 'Comm', 'P&L']] + \
                     [[t['date'][:10], t['type'], t['symbol'],
                       f"{t['quantity']:.2f}", format_currency(t['price']),
                       format_currency(t['total_value']), format_currency(t['commission']),
                       format_currency(t['realized_pnl'])] for t in transactions[:20]]  # limit 20
        trans_table = Table(trans_data, colWidths=[1.5*cm, 1*cm, 1.2*cm, 1*cm, 1.2*cm, 1.5*cm, 1*cm, 1.2*cm])
        trans_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.darkgreen),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('FONTNAME', (0, 0), (0, 0), 'Helvetica-Bold'),
            ('FONTSIZE', 0, 0, 10),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.black),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.lightgrey]),
        ]))
        story.append(trans_table)
    else:
        story.append(Paragraph("No transactions found.", styles['Normal']))
    story.append(Spacer(1, 20))
    
    # Performance Chart
    perf_data = report_data.get('performance_data', [])
    story.append(Paragraph("Performance Over Time", heading_style))
    if len(perf_data) > 1:
        drawing = Drawing(500, 200)
        lp = LinePlot()
        lp.x = 50
        lp.y = 50
        lp.height = 140
        lp.width = 400
        dates = [p['date'] for p in perf_data]
        values = [p['value'] for p in perf_data]
        lp.data = [range(len(values)), values]
        lp.lines[0].strokeColor = colors.blue
        lp.lines[0].symbol = None
        lp.strokeColor = colors.lightblue
        lp.fillColor = colors.lightblue
        lp.lineLabels.fontSize = 8
        lp.lineLabels.boxAnchor = 's'
        
        # Axes
        lp.joinAxis = False
        lp.xValueAxis = XCategoryAxis()
        lp.xValueAxis.categoryNames = dates
        lp.xValueAxis.labels.boxAnchor = 'w'
        lp.yValueAxis = YValueAxis()
        lp.yValueAxis.labelTextFormat = '%0.0f'
        
        drawing.add(lp)
        story.append(KeepInFrame(500, 200, drawing))
    else:
        story.append(Paragraph("Insufficient data for performance chart.", styles['Normal']))
    story.append(Spacer(1, 20))
    
    # Sector Allocation Pie Chart
    sector_alloc = report_data.get('sector_allocation', [])
    story.append(Paragraph("Sector Allocation", heading_style))
    if sector_alloc:
        drawing_pie = Drawing(400, 300)
        pc = Pie()
        pc.x = 180
        pc.y = 125
        pc.width = 100
        pc.height = 100
        pc.data = [(s.get('sector', 'Unknown'), s.get('percentage', 0)) for s in sector_alloc[:6]]
        pc.labels.showValues = 1
        pc.labels.fontSize = 8
        drawing_pie.add(pc)
        
        # Legend
        legend = Legend()
        legend.leaderLineLength = 0
        legend.dx = 10
        legend.dy = -5
        legend.x = 50
        legend.y = 200
        legend.columnMaximum = 3
        legend.deltax = 75
        legend.boxAnchor = 'w'
        legend.values = [(s.get('sector', 'Unknown'), [colors.hsv(i/len(sector_alloc), 0.7, 1)]) for i, s in enumerate(sector_alloc[:6])]
        drawing_pie.add(legend)
        
        story.append(KeepInFrame(400, 300, drawing_pie))
    else:
        story.append(Paragraph("No sector allocation data.", styles['Normal']))
    story.append(Spacer(1, 20))
    
    # Risk Metrics
    risk = report_data.get('risk_metrics', {})
    story.append(Paragraph("Risk Metrics", heading_style))
    risk_data = [
        ['Metric', 'Value'],
        ['Volatility', f"{risk.get('volatility', 0):.1f}%"],
        ['Beta', f"{risk.get('beta', 0):.2f}"],
        ['Sharpe Ratio', f"{risk.get('sharpe_ratio', 0):.2f}"],
        ['Max Drawdown', f"{risk.get('max_drawdown', 0):.1f}%"],
    ]
    risk_table = Table(risk_data, colWidths=[4*cm, 6*cm])
    risk_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.darkred),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (0, 0), 'Helvetica-Bold'),
        ('FONTSIZE', 0, 0, 12),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.black),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.lightcoral]),
    ]))
    story.append(risk_table)
    story.append(Spacer(1, 20))
    
    # Top Gainers and Losers
    gainers = report_data.get('top_gainers', [])
    losers = report_data.get('top_losers', [])
    
    if gainers or losers:
        story.append(Paragraph("Top Performers", heading_style))
        
        # Gainers
        gainers_data = [['Symbol', 'P&L', 'P&L %']] + \
                       [[g['symbol'], format_currency(g['pnl']), format_percent(g['pnl_percent'])] for g in gainers]
        gainers_table = Table(gainers_data, colWidths=[3*cm, 2.5*cm, 2.5*cm])
        gainers_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.green),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('FONTNAME', (0, 0), (0, 0), 'Helvetica-Bold'),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.black),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.lightgreen, colors.white]),
        ]))
        story.append(gainers_table)
        
        story.append(Spacer(1, 12))
        
        # Losers
        losers_data = [['Symbol', 'P&L', 'P&L %']] + \
                      [[l['symbol'], format_currency(l['pnl']), format_percent(l['pnl_percent'])] for l in losers]
        losers_table = Table(losers_data, colWidths=[3*cm, 2.5*cm, 2.5*cm])
        losers_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.red),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('FONTNAME', (0, 0), (0, 0), 'Helvetica-Bold'),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.black),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.pink, colors.white]),
        ]))
        story.append(losers_table)
    
    story.append(Spacer(1, 40))
    
    # Footer paragraph
    footer = Paragraph(
        "<i>This report is generated based on the latest available data. Values are approximate.</i>",
        styles['Italic']
    )
    story.append(footer)
    
    # Build PDF
    doc.build(story)
    
    buffer.seek(0)
    return buffer
