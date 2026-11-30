"""Validate + normalize a chart spec the model produces via the make_chart tool.

The model never runs code — it only describes a chart from data it already has
(usually from run_sql). We validate the shape here and hand a clean spec to the
web, which renders it with Chart.js. No execution, no security surface.
"""

_TYPES = {"bar", "line", "pie", "doughnut"}
_MAX_LABELS = 60
_MAX_SERIES = 8


def build_chart(args: dict) -> tuple[dict | None, str | None]:
    """Return (spec, None) if valid, else (None, error_message)."""
    if not isinstance(args, dict):
        return None, "tham số biểu đồ không hợp lệ"

    t = args.get("type")
    if t not in _TYPES:
        return None, f"'type' phải thuộc {sorted(_TYPES)}"

    labels = args.get("labels")
    if not isinstance(labels, list) or not labels:
        return None, "'labels' phải là mảng không rỗng"
    if len(labels) > _MAX_LABELS:
        return None, f"quá nhiều nhãn (tối đa {_MAX_LABELS})"
    labels = [str(x) for x in labels]

    series = args.get("series")
    if not isinstance(series, list) or not series:
        return None, "'series' phải là mảng không rỗng"
    if len(series) > _MAX_SERIES:
        return None, f"quá nhiều series (tối đa {_MAX_SERIES})"

    clean: list[dict] = []
    for s in series:
        if not isinstance(s, dict) or not isinstance(s.get("data"), list):
            return None, "mỗi series cần trường 'data' là mảng số"
        nums: list[float | None] = []
        for v in s["data"]:
            try:
                nums.append(None if v is None else float(v))
            except (TypeError, ValueError):
                nums.append(None)
        clean.append({"name": str(s.get("name", "")), "data": nums})

    return {
        "type": t,
        "title": str(args.get("title", "")),
        "labels": labels,
        "series": clean,
    }, None
