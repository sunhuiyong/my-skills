import json
from copy import copy
from pathlib import Path
from openpyxl import load_workbook
from openpyxl.cell.cell import MergedCell

base_dir = Path(__file__).resolve().parent
report_path = base_dir / "report_records.json"
template_path = base_dir / "告警.xlsx"
output_path = base_dir / "研发中心-平台服务组监控值班周报（YYYY年MM月DD日-YYYY年MM月DD日）.xlsx"

payload = json.loads(report_path.read_text(encoding="utf-8"))
column_names = payload["column_names"]

rows = []
for batch in payload.get("batches", []):
    for item in batch:
        rows.append(item.get("fields", {}))

wb = load_workbook(template_path)
ws = wb.active

template_max_row = ws.max_row
template_block_start = 20
template_block_size = 6

template_row_styles = {}
for r in range(template_block_start, template_block_start + template_block_size):
    template_row_styles[r] = {
        "height": ws.row_dimensions[r].height,
        "cells": {
            c: ws.cell(row=r, column=c) for c in range(1, len(column_names) + 1)
        },
    }

template_merges = []
for merged_range in ws.merged_cells.ranges:
    if template_block_start <= merged_range.min_row <= template_block_start + template_block_size - 1:
        template_merges.append(merged_range)

merged_top_left: dict[tuple[int, int], tuple[int, int]] = {}
for merged_range in ws.merged_cells.ranges:
    min_row, min_col = merged_range.min_row, merged_range.min_col
    max_row, max_col = merged_range.max_row, merged_range.max_col
    top_left = (min_row, min_col)
    for r in range(min_row, max_row + 1):
        for c in range(min_col, max_col + 1):
            merged_top_left[(r, c)] = top_left

for r_idx, fields in enumerate(rows, start=1):
    # start writing from the first alarm block row to preserve header and core service section
    target_row = template_block_start + (r_idx - 1)

    if target_row > template_max_row:
        block_offset = (target_row - template_block_start) % template_block_size
        style_row = template_block_start + block_offset
        style_info = template_row_styles.get(style_row)
        if style_info:
            ws.row_dimensions[target_row].height = style_info["height"]
            for c_idx, template_cell in style_info["cells"].items():
                target_cell = ws.cell(row=target_row, column=c_idx)
                if template_cell.has_style:
                    target_cell._style = copy(template_cell._style)
                target_cell.number_format = template_cell.number_format

            for merged_range in template_merges:
                if merged_range.min_row == style_row:
                    row_shift = target_row - style_row
                    ws.merge_cells(
                        start_row=merged_range.min_row + row_shift,
                        start_column=merged_range.min_col,
                        end_row=merged_range.max_row + row_shift,
                        end_column=merged_range.max_col,
                    )

    for c_idx, col_name in enumerate(column_names, start=1):
        cell = ws.cell(row=target_row, column=c_idx)
        if isinstance(cell, MergedCell):
            continue
        coord = (target_row, c_idx)
        if coord in merged_top_left and merged_top_left[coord] != coord:
            continue
        cell.value = fields.get(col_name, "")

wb.save(output_path)
print(f"Saved: {output_path}")
print(f"Rows: {len(rows)}, Cols: {len(column_names)}")
