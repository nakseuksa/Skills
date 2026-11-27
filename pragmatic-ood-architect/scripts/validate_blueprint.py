#!/usr/bin/env python3
"""校验 OOD 设计蓝图（schema: 2）的状态头枚举、D/A/Q 单调编号、必填列及第 0 节汇总计数。"""
from pathlib import Path
import re
import sys

SKILLS = {'pragmatic-ood-architect', 'pragmatic-ood-architect-v2'}
LANGUAGES = {'null', 'java17', 'java21', 'ts-server'}
ENTRIES = {'null', 'greenfield', 'refactor'}
TIERS = {'null', 'light', 'standard', 'strict'}
ACTIVITIES = {'T', 'R0', 'A0', 'A1', 'A2', 'A3', 'A4', 'A5', 'done', 'A1+A2', 'A2+A3', 'A3+A4'}
RETURN_RE = re.compile(r'^\{activity:\s*(R0|A[0-5]),\s*component:\s*([^,{}]+?)\s*\}$')
DATE_RE = re.compile(r'^\d{4}-\d{2}-\d{2}$')
SUMMARY_RE = re.compile(
    r'有效决策[：:]\s*(\d+)\s*[；;]\s*待验证假设[：:]\s*(\d+)\s*[；;]\s*'
    r'未决问题[：:]\s*(\d+)\s*[；;]\s*已推翻决策[：:]\s*(\d+)'
)


def strip_comments(text: str) -> str:
    return re.sub(r'<!--[\s\S]*?-->', '', text)


def parse_frontmatter(text: str):
    lines = text.splitlines()
    if not lines or lines[0].strip() != '---':
        return None, text
    for idx in range(1, len(lines)):
        if lines[idx].strip() == '---':
            meta = {}
            for raw in lines[1:idx]:
                if ':' in raw:
                    k, v = raw.split(':', 1)
                    meta[k.strip()] = v.strip()
            return meta, '\n'.join(lines[idx + 1:])
    return None, text


def split_sections(body: str):
    sections = {}
    order = []
    current = None
    buf = []
    for line in body.splitlines():
        m = re.match(r'^## (\d+)\.\s+', line)
        if m:
            if current is not None:
                sections[current] = '\n'.join(buf)
            current = int(m.group(1))
            order.append(current)
            buf = [line]
        elif current is not None:
            buf.append(line)
    if current is not None:
        sections[current] = '\n'.join(buf)
    return order, sections


def parse_table_rows(section_text: str):
    rows = []
    in_table = False
    for raw in section_text.splitlines():
        line = raw.strip()
        if not line.startswith('|') or not line.endswith('|'):
            continue
        cells = [c.strip() for c in line.strip('|').split('|')]
        if not in_table:
            in_table = True  # 表头
            continue
        if all(re.fullmatch(r':?-{2,}:?', c) for c in cells):
            continue  # 分隔行
        rows.append(cells)
    return rows


def check_log_table(rows, prefix: str, expected_cols: int, allowed_statuses, errors):
    counts = {s: 0 for s in allowed_statuses}
    for idx, cells in enumerate(rows, start=1):
        if len(cells) != expected_cols:
            errors.append(f'{prefix} 表第 {idx} 行列数为 {len(cells)}，应为 {expected_cols}')
            continue
        row_id = cells[0]
        expected_id = f'{prefix}-{idx:03d}'
        if row_id != expected_id:
            errors.append(f'{prefix} 表第 {idx} 行编号为 {row_id!r}，应连续不删行记为 {expected_id!r}')
        status_col = cells[5] if prefix == 'D' else cells[4]
        matched = next((s for s in allowed_statuses if status_col.startswith(s)), None)
        if not matched:
            errors.append(f'{row_id}: 非法状态 {status_col!r}，允许前缀：{", ".join(allowed_statuses)}')
            continue
        counts[matched] += 1
        if prefix == 'D' and matched == '已推翻':
            if not cells[6] or cells[6] in {'-', '—', '无', 'null'}:
                errors.append(f'{row_id}: 状态为已推翻时，末列必须写明推翻原因、触发活动与后继')
        elif prefix in {'A', 'Q'} and matched in {'已确认', '已证伪', '已关闭'}:
            detail = status_col[len(matched):].strip(' ：:()（）-')
            if not detail:
                errors.append(f'{row_id}: 状态为 {matched} 时需附带结论或关联编号（如“{matched}：...” ）')
    return counts


def validate_blueprint(path: Path):
    errors = []
    if not path.is_file():
        return [f'{path}: 文件不存在']
    raw = path.read_text(encoding='utf-8')
    meta, body = parse_frontmatter(raw)
    if meta is None:
        return [f'{path}: 缺少有效的 YAML 状态头（--- ... ---）']

    if meta.get('skill') not in SKILLS:
        errors.append(f"skill 字段无效: {meta.get('skill')!r}")
    if meta.get('schema') != '2':
        errors.append(f"schema 字段无效: {meta.get('schema')!r}，应为 2")
    if meta.get('language') not in LANGUAGES:
        errors.append(f"language 字段无效: {meta.get('language')!r}")
    if meta.get('entry') not in ENTRIES:
        errors.append(f"entry 字段无效: {meta.get('entry')!r}")
    if meta.get('tier') not in TIERS:
        errors.append(f"tier 字段无效: {meta.get('tier')!r}")
    if meta.get('current_activity') not in ACTIVITIES:
        errors.append(f"current_activity 字段无效: {meta.get('current_activity')!r}")
    ret = meta.get('return_to', '')
    if ret != 'null' and not RETURN_RE.match(ret):
        errors.append(f"return_to 格式无效: {ret!r}，应为 null 或 {{activity: A4, component: xxx}}")

    clean_body = strip_comments(body)
    order, sections = split_sections(clean_body)
    expected_order = list(range(16))
    if order != expected_order:
        errors.append(f'蓝图章节顺序或数量异常：实际 {order}，应为 0..15 依次各一节')
        return errors

    d_rows = parse_table_rows(sections[11])
    a_rows = parse_table_rows(sections[12])
    q_rows = parse_table_rows(sections[13])

    d_counts = check_log_table(d_rows, 'D', 7, ('有效', '已推翻'), errors)
    a_counts = check_log_table(a_rows, 'A', 5, ('待验证', '已确认', '已证伪'), errors)
    q_counts = check_log_table(q_rows, 'Q', 5, ('待确认', '已关闭'), errors)

    updated = meta.get('updated', '')
    has_records = bool(d_rows or a_rows or q_rows)
    if updated == 'null':
        if has_records:
            errors.append('蓝图已包含日志记录，updated 不可仍为 null，应填 YYYY-MM-DD')
    elif not DATE_RE.match(updated):
        errors.append(f'updated 日期格式无效: {updated!r}，应为 YYYY-MM-DD 或空模板 null')

    m = SUMMARY_RE.search(sections[0])
    if not m:
        errors.append('第 0 节缺少标准统计行：“有效决策：X；待验证假设：Y；未决问题：Z；已推翻决策：W。”')
    else:
        actual = tuple(int(x) for x in m.groups())
        expected = (d_counts['有效'], a_counts['待验证'], q_counts['待确认'], d_counts['已推翻'])
        if actual != expected:
            errors.append(
                f'第 0 节统计与第 11–13 节不一致：摘要写 {actual}，日志推导应为 '
                f'(有效D={expected[0]}, 待验证A={expected[1]}, 未决Q={expected[2]}, 已推翻D={expected[3]})'
            )
    return errors


if __name__ == '__main__':
    if len(sys.argv) != 2:
        print('用法: python3 scripts/validate_blueprint.py <blueprint.md>', file=sys.stderr)
        sys.exit(2)
    target = Path(sys.argv[1])
    issues = validate_blueprint(target)
    if issues:
        for item in issues:
            print(item, file=sys.stderr)
        sys.exit(1)
    print(f'OK: {target} 状态头、编号连续性与第 0 节统计校验通过。')
