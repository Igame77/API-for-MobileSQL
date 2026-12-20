"""Bounded table rendering without pyplot's global, non-thread-safe state."""
from io import BytesIO
from threading import Lock
from fastapi import HTTPException, Response
from starlette.concurrency import run_in_threadpool
from matplotlib.figure import Figure
from matplotlib.backends.backend_agg import FigureCanvasAgg

_RENDER_LOCK = Lock()


def _png(rows, headers):
    with _RENDER_LOCK:
        figure = Figure(figsize=(min(20, max(6, len(headers) * 2)), max(2, (len(rows) + 2) * .35)))
        FigureCanvasAgg(figure)
        axes = figure.subplots()
        axes.axis('off')
        display = [[str(value)[:80] if value is not None else '' for value in row] for row in rows]
        table = axes.table(cellText=display or [[''] * len(headers)], colLabels=headers, loc='center')
        table.auto_set_font_size(False)
        table.set_fontsize(8)
        buffer = BytesIO()
        figure.savefig(buffer, format='png', dpi=100, bbox_inches='tight')
        figure.clear()
        return buffer.getvalue()


async def table_result(rows, headers, image):
    if not image:
        return [list(row) for row in rows]
    if len(rows) > 100:
        raise HTTPException(422, 'Image export supports at most 100 rows; use limit <= 100')
    return Response(await run_in_threadpool(_png, rows, headers), media_type='image/png',
                    headers={'Content-Disposition': 'attachment; filename="table.png"'})
