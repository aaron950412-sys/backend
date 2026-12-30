"""用 ReportLab 產生 PDF 報告。"""
from datetime import date
from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

from calories import macro_targets
from reportlab.graphics.charts.barcharts import VerticalBarChart
from reportlab.graphics.charts.lineplots import LinePlot
from reportlab.graphics.shapes import Drawing
from reportlab.graphics.widgets.markers import makeMarker
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

# 把中文字型包進 PDF，任何電腦打開都看得到中文 (授權見 fonts/OFL.txt)
FONT = "NotoSansTC"
pdfmetrics.registerFont(TTFont(FONT, Path(__file__).parent / "fonts" / "NotoSansTC-Regular.ttf"))

BLUE = colors.HexColor("#257de0")
TITLE = ParagraphStyle("title", fontName=FONT, fontSize=18, leading=24)
HEADING = ParagraphStyle("heading", fontName=FONT, fontSize=13, leading=18, spaceBefore=14, spaceAfter=6)
TEXT = ParagraphStyle("text", fontName=FONT, fontSize=10, leading=15)
GOALS = {"lose": "減脂", "maintain": "維持", "gain": "增肌"}


def table(rows):
    t = Table(rows, repeatRows=1, hAlign="LEFT")
    t.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (-1, -1), FONT),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cccccc")),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eeeeee")),
        ("ALIGN", (1, 1), (-1, -1), "RIGHT"),
    ]))
    return t


def kcal_chart(days):
    drawing = Drawing(480, 160)
    chart = VerticalBarChart()
    chart.x, chart.y, chart.width, chart.height = 40, 25, 430, 125
    chart.data = [[d["kcal"] for d in days]]
    step = max(1, len(days) // 8)  # 日期太多時只標一部分
    chart.categoryAxis.categoryNames = [d["date"].strftime("%m/%d") if i % step == 0 else "" for i, d in enumerate(days)]
    chart.categoryAxis.labels.fontSize = 8
    chart.valueAxis.valueMin = 0
    chart.valueAxis.valueMax = max(max(d["kcal"] for d in days), 100) * 1.1
    chart.valueAxis.labels.fontSize = 8
    chart.bars[0].fillColor = BLUE
    chart.bars[0].strokeColor = None
    drawing.add(chart)
    return drawing


def weight_chart(logs):
    drawing = Drawing(480, 160)
    plot = LinePlot()
    plot.x, plot.y, plot.width, plot.height = 40, 25, 430, 125
    points = [(log["date"].toordinal(), log["weight"]) for log in logs]
    plot.data = [points]
    plot.lines[0].strokeColor = BLUE
    plot.lines[0].strokeWidth = 2
    plot.lines[0].symbol = makeMarker("FilledCircle", size=5, fillColor=BLUE)
    plot.xValueAxis.valueMin = points[0][0]
    plot.xValueAxis.valueMax = points[-1][0]
    plot.xValueAxis.valueSteps = sorted({points[0][0], points[-1][0]})
    plot.xValueAxis.labelTextFormat = lambda n: date.fromordinal(int(n)).strftime("%m/%d")
    plot.xValueAxis.labels.fontSize = 8
    plot.yValueAxis.valueMin = min(p[1] for p in points) - 1
    plot.yValueAxis.valueMax = max(p[1] for p in points) + 1
    plot.yValueAxis.labels.fontSize = 8
    drawing.add(plot)
    return drawing


def show(value, unit=""):
    return "—" if value is None else f"{value}{unit}"


def build_pdf(email: str, goal, data: dict) -> bytes:
    story = [
        Paragraph("飲食熱量分析報告", TITLE),
        Paragraph(f"帳號：{escape(email)}　期間：{data['start']} 至 {data['end']}", TEXT),
    ]
    if goal:
        story.append(Paragraph(f"目前目標：{GOALS[goal.goal_type]}　每日建議熱量：{goal.suggested_kcal} 大卡", TEXT))
        m = macro_targets(goal.suggested_kcal)
        story.append(Paragraph(f"營養素目標：蛋白質 {m['protein']} g　脂肪 {m['fat']} g　碳水 {m['carbs']} g", TEXT))

    story += [
        Paragraph("摘要", HEADING),
        table([
            ["項目", "本期", "前一期"],
            *[[label, show(data[key], unit), show(data["previous"][key], unit)] for label, key, unit in [
                ("記錄天數", "days_recorded", " 天"),
                ("平均每日熱量", "avg_kcal", " 大卡"),
                ("平均蛋白質", "avg_protein", " g"),
                ("平均脂肪", "avg_fat", " g"),
                ("平均碳水", "avg_carbs", " g"),
                ("達標天數", "days_on_target", " 天"),
            ]],
        ]),
        Paragraph("平均只計算有紀錄的日子。達標：攝取量在建議熱量 ±10% 以內。", TEXT),
    ]

    recorded = [d for d in data["days"] if d["recorded"]]
    if recorded:
        story += [Paragraph("每日熱量（大卡）", HEADING), kcal_chart(data["days"])]
    if data["weights"]:
        story += [Paragraph("體重變化（公斤）", HEADING)]
        if len(data["weights"]) > 1:
            story.append(weight_chart(data["weights"]))
        story.append(table([["日期", "體重 (kg)"], *[[str(w["date"]), w["weight"]] for w in data["weights"]]]))

    story.append(Paragraph("每日明細", HEADING))
    if recorded:
        story.append(table([
            ["日期", "熱量", "建議", "蛋白質 g", "脂肪 g", "碳水 g"],
            *[[str(d["date"]), d["kcal"], show(d["target"]), d["protein"], d["fat"], d["carbs"]] for d in recorded],
        ]))
    else:
        story.append(Paragraph("這段期間沒有飲食紀錄。", TEXT))
    story += [Spacer(1, 12), Paragraph("熱量與營養素為估算值，僅供參考，不能取代醫師或營養師的建議。", TEXT)]

    buffer = BytesIO()
    SimpleDocTemplate(buffer, pagesize=A4, title="飲食熱量分析報告").build(story)
    return buffer.getvalue()
