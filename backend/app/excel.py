# Excel 报表导出（openpyxl）—— 参照 原始数据/ 目录下输出总表模板格式
import io
from datetime import date

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from .models import DEPARTMENTS, OT_TYPE_WEEKDAY

HEADER = ["部门", "位置", "设备", "姓名", "班次", "工作内容", "合同号", "本次\n加班小时", "累计加班小时\n8月上（1-15）", "累计加班小时\n8月下（16-31）"]

HEADER_MID_SHIFT = ["部门", "位置", "设备", "姓名", "班次", "工作内容", "备注", "本次\n加班小时", "累计加班小时\n8月上（1-15）", "累计加班小时\n8月下（16-31）"]

COL_WIDTHS = {"A": 9.6, "B": 13.1, "C": 18.4, "D": 11.2, "E": 10.2, "F": 26.5, "G": 13.1, "H": 13.9, "I": 20.6, "J": 20.6}


def _style_sheet(ws, title: str, header: list, widths: dict = None):
    """统一模板样式：标题行合并、表头、列宽、边框、合计样式"""
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=len(header))
    title_cell = ws.cell(row=1, column=1, value=title)
    title_cell.font = Font(size=14, bold=True)
    title_cell.alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[1].height = 30

    thin = Side(style="thin", color="999999")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)
    header_fill = PatternFill("solid", fgColor="DDEBF7")

    for col, name in enumerate(header, start=1):
        cell = ws.cell(row=2, column=col, value=name)
        cell.font = Font(bold=True, size=10)
        cell.fill = header_fill
        cell.border = border
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws.row_dimensions[2].height = 30

    if widths:
        for col_letter, w in widths.items():
            ws.column_dimensions[col_letter].width = w


def _apply_row_border(ws, row, ncols):
    thin = Side(style="thin", color="999999")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)
    for col in range(1, ncols + 1):
        ws.cell(row=row, column=col).border = border


def _add_total_row(ws, row, total_count: int, ncols: int):
    # 先写值，再合并（合并后单元格只读）
    ws.cell(row=row, column=1, value="合计：")
    ws.cell(row=row, column=4, value=f"{total_count}人")
    ws.cell(row=row, column=4).alignment = Alignment(horizontal="center")
    ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=3)
    # 合并合计行边框
    thin = Side(style="thin", color="999999")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)
    for col in range(1, ncols + 1):
        ws.cell(row=row, column=col).border = border
    ws.cell(row=row, column=1).font = Font(bold=True)


def build_overtime_excel(rows, title: str, ot_type: str = OT_TYPE_WEEKDAY, date_scope: str = "当日") -> bytes:
    """生成加班清单 Excel。rows 为 OvertimeRecord 对象列表。

    title 形如：'生产部延时加班表(8月6日)' 或 '生产车间周末加班表(8月08日)'
    """
    wb = Workbook()
    ws = wb.active
    ws.title = title[:31]
    header = HEADER
    _style_sheet(ws, title, header, COL_WIDTHS)

    # 按部门排序（模板顺序：机加工、组装、质量、库房……按 DEPARTMENTS）
    order = {d: i for i, d in enumerate(DEPARTMENTS)}
    rows_sorted = sorted(rows, key=lambda r: order.get(r.department_name, 99))

    r = 3
    for rec in rows_sorted:
        vals = [
            rec.department_name,
            rec.location or "",
            rec.workstation or "",
            rec.employee_name,
            rec.shift or "",
            rec.work_content or "",
            rec.contract_no or "",
            rec.hours if rec.hours else "",
            "",
            "",
        ]
        for col, v in enumerate(vals, start=1):
            ws.cell(row=r, column=col, value=v)
        _apply_row_border(ws, r, len(vals))
        r += 1

    _add_total_row(ws, r, len(rows_sorted), len(header))

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def build_shift_excel(rows, title: str, date_scope: str = "当日") -> bytes:
    """生成中班排班清单 Excel。rows 为 ShiftRecord 对象列表。"""
    wb = Workbook()
    ws = wb.active
    ws.title = title[:31]
    header = HEADER_MID_SHIFT
    _style_sheet(ws, title, header, COL_WIDTHS)

    order = {d: i for i, d in enumerate(DEPARTMENTS)}
    rows_sorted = sorted(rows, key=lambda r: order.get(r.department_name, 99))

    r = 3
    for rec in rows_sorted:
        vals = [
            rec.department_name,
            rec.location or "",
            rec.workstation or "",
            rec.employee_name,
            rec.shift or "",
            rec.work_content or "",
            rec.remark or "",
            rec.overtime_hours if rec.overtime_hours else "",
            "",
            "",
        ]
        for col, v in enumerate(vals, start=1):
            ws.cell(row=r, column=col, value=v)
        _apply_row_border(ws, r, len(vals))
        r += 1

    _add_total_row(ws, r, len(rows_sorted), len(header))

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def build_monthly_summary_excel(summary_rows, year: int, month: int) -> bytes:
    """月度汇总表（按部门）：上半月/下半月/月累计/延时/节假日/记录数"""
    wb = Workbook()
    ws = wb.active
    ws.title = f"{year}-{month:02d}汇总"
    header = ["部门", "上半月累计", "下半月累计", "月累计", "延时加班", "节假日加班", "记录数"]
    _style_sheet(ws, f"生产部{year}年{month}月加班汇总表", header)
    r = 3
    for row in summary_rows:
        vals = [row.department_name, row.half1_total, row.half2_total, row.month_total,
                row.weekday_hours, row.weekend_hours, row.record_count]
        for col, v in enumerate(vals, start=1):
            ws.cell(row=r, column=col, value=v)
        _apply_row_border(ws, r, len(vals))
        r += 1
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
