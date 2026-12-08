# -*- coding: utf-8 -*-
"""一次性迁移：PySide6 -> PyQt6（含枚举短名展开）。只处理 src/ 与 测试脚本/。"""
import re, pathlib

ROOT = pathlib.Path(__file__).parent.parent
FILES = [p for p in list((ROOT / 'src').rglob('*.py')) + list((ROOT / '测试脚本').rglob('*.py'))
         if p.name != 'migrate_to_pyqt6.py']

ENUM_MAP = [
    ('Qt.FramelessWindowHint', 'Qt.WindowType.FramelessWindowHint'),
    ('Qt.WindowStaysOnTopHint', 'Qt.WindowType.WindowStaysOnTopHint'),
    ('Qt.Tool', 'Qt.WindowType.Tool'),
    ('Qt.WA_TranslucentBackground', 'Qt.WidgetAttribute.WA_TranslucentBackground'),
    ('Qt.LeftButton', 'Qt.MouseButton.LeftButton'),
    ('Qt.NoPen', 'Qt.PenStyle.NoPen'),
    ('Qt.NoBrush', 'Qt.BrushStyle.NoBrush'),
    ('Qt.DashLine', 'Qt.PenStyle.DashLine'),
    ('Qt.AlignVCenter', 'Qt.AlignmentFlag.AlignVCenter'),
    ('Qt.AlignHCenter', 'Qt.AlignmentFlag.AlignHCenter'),
    ('Qt.AlignCenter', 'Qt.AlignmentFlag.AlignCenter'),
    ('Qt.AlignRight', 'Qt.AlignmentFlag.AlignRight'),
    ('Qt.AlignLeft', 'Qt.AlignmentFlag.AlignLeft'),
    ('Qt.AlignTop', 'Qt.AlignmentFlag.AlignTop'),
    ('Qt.transparent', 'Qt.GlobalColor.transparent'),
]

for path in FILES:
    src = path.read_text(encoding='utf-8')
    orig = src
    src = src.replace('PySide6', 'PyQt6')
    src = re.sub(r'\bSignal\b', 'pyqtSignal', src)
    for old, new in ENUM_MAP:
        # 避免把已展开的 Qt.WindowType.Tool 再误伤（old 带前缀点，安全）
        src = re.sub(re.escape(old) + r'(?![A-Za-z])', new, src)
    if src != orig:
        path.write_text(src, encoding='utf-8', newline='\n')
        print('migrated:', path.relative_to(ROOT))
print('done')
