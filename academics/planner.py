"""Generate a preview without storing it. Rebuild it under a campus lock at publication."""

from collections import defaultdict, deque
from datetime import datetime, date, time, timedelta
from django.core import signing
from django.utils import timezone
from .models import Event, Session, Ticket


class PlanningError(ValueError):
    pass


def require(value, message):
    if not value:
        raise PlanningError(message)


def local(value):
    dt = datetime.fromisoformat(value)
    require(timezone.is_naive(dt), "Enter local Nepal time.")
    return timezone.make_aware(dt)


def available(c, start, end, teacher=None):
    require(
        start > timezone.now()
        and end > start
        and timezone.localdate(start) == timezone.localdate(end),
        "Choose a future start and a later end on the same day.",
    )
    day = timezone.localdate(start)
    require(
        not Event.objects.filter(
            campus=c.section.program.campus, day=day, closed=True
        ).exists(),
        "Campus is closed on this date.",
    )
    require(
        not Ticket.objects.filter(
            kind="Leave",
            owner=teacher or c.teacher,
            status="Approved",
            start__lte=day,
            end__gte=day,
        ).exists(),
        "Teacher is on approved leave.",
    )


def match(demand, options):
    """Integral flow: course quota → course/day (cap 1) → free section period."""
    edges = defaultdict(dict)

    def link(a, b, capacity=1):
        edges[a][b] = capacity
        edges[b][a] = 0

    for cid, count in demand.items():
        link("start", cid, count)
        for slot in options[cid]:
            cd = (cid, slot.date())
            link(cid, cd)
            link(cd, slot)
            link(slot, "end")
    for _ in range(sum(demand.values())):
        prev = {"start": None}
        queue = deque(["start"])
        while queue and "end" not in prev:
            a = queue.popleft()
            for b, n in edges[a].items():
                if n and b not in prev:
                    prev[b] = a
                    queue.append(b)
        if "end" not in prev:
            return None
        b = "end"
        while b != "start":
            a = prev[b]
            edges[a][b] -= 1
            edges[b][a] += 1
            b = a
    return sorted(
        (slot, cid, room)
        for cid in demand
        for slot, room in options[cid].items()
        if edges[slot][(cid, slot.date())]
    )


def generate(p, cs, d):
    section = int(d["section"])
    selected = {c.pk: c for c in cs.filter(section_id=section).order_by("id")}
    demand = {cid: int(d.get("count_" + str(cid), 0)) for cid in selected}
    require(
        all(0 <= n <= 7 for n in demand.values()), "Use 0 to 7 classes per subject."
    )
    demand = {k: v for k, v in demand.items() if v}
    require(demand, "Choose at least one subject in this section.")
    start = date.fromisoformat(d["start"])
    weeks = int(d["weeks"])
    duration = int(d["duration"])
    gap = int(d["gap"])
    periods = int(d["periods"])
    begin = time.fromisoformat(d["begin"])
    days = set(map(int, d["days"].split(",")))
    rooms = list(dict.fromkeys(r.strip() for r in d["rooms"].split(",") if r.strip()))
    require(
        start >= timezone.localdate()
        and 1 <= weeks <= 16
        and 1 <= periods <= 12
        and 15 <= duration <= 240
        and 0 <= gap <= 120
        and days <= set(range(7))
        and begin.tzinfo is None,
        "Check the starting date, duration, periods, weekdays and week count.",
    )
    require(
        1 <= len(rooms) <= 20 and all(len(x) <= 100 for x in rooms),
        "Enter between one and twenty rooms.",
    )
    require(weeks * sum(demand.values()) <= 240, "Publish up to 240 sessions at once.")
    require(
        begin.hour * 60 + begin.minute + periods * duration + (periods - 1) * gap
        < 1440,
        "The last class must end before midnight.",
    )
    end = start + timedelta(weeks=weeks)
    excluded = {
        date.fromisoformat(x.strip())
        for x in d.get("exclude", "").split(",")
        if x.strip()
    }
    excluded.update(
        Event.objects.filter(
            campus=p.campus, closed=True, day__gte=start, day__lt=end
        ).values_list("day", flat=True)
    )
    leaves = list(
        Ticket.objects.filter(
            kind="Leave",
            owner__campus=p.campus,
            status="Approved",
            start__lt=end,
            end__gte=start,
        ).values_list("owner_id", "start", "end")
    )
    busy = list(
        Session.objects.filter(
            course__section__program__campus=p.campus,
            cancelled=False,
            start__date__lt=end,
            end__date__gte=start,
        ).select_related("course")
    )
    now = timezone.now()
    rows = []
    for week in range(weeks):
        options = defaultdict(dict)
        for period in range(periods):
            for index in range(7):
                day = start + timedelta(days=week * 7 + index)
                if day.weekday() not in days or day in excluded:
                    continue
                t = timezone.make_aware(datetime.combine(day, begin)) + timedelta(
                    minutes=(duration + gap) * period
                )
                finish = t + timedelta(minutes=duration)
                if t <= now:
                    continue
                conflicts = [x for x in busy if x.start < finish and x.end > t]
                if any(x.course.section_id == section for x in conflicts):
                    continue
                occupied = {x.room.strip().casefold() for x in conflicts}
                room = next((r for r in rooms if r.casefold() not in occupied), None)
                if not room:
                    continue
                unavailable = {x.instructor_id for x in conflicts} | {
                    pk for pk, a, b in leaves if a <= day <= b
                }
                for cid in demand:
                    c = selected[cid]
                    if c.teacher.user.is_active and c.teacher_id not in unavailable:
                        options[cid][t] = room
        schedule = match(demand, options)
        require(
            schedule,
            f"No complete routine fits week {week + 1}. Add days, periods or rooms, or reduce weekly counts.",
        )
        for t, cid, room in schedule:
            kind = d.get("kind_" + str(cid), "Theory")
            require(kind in ["Theory", "Lab"], "Choose theory or lab.")
            c = selected[cid]
            rows.append(
                dict(
                    course=cid,
                    teacher=c.teacher_id,
                    teacherName=str(c.teacher),
                    subject=c.name,
                    room=room,
                    kind=kind,
                    start=t.isoformat(),
                    end=(t + timedelta(minutes=duration)).isoformat(),
                )
            )
    return rows


def plan(p, cs, d):
    rows = generate(p, cs, d)
    if d["action"] == "preview":
        return dict(
            rows=rows, token=signing.dumps([p.pk, rows], salt="routine", compress=True)
        )
    try:
        preview = signing.loads(d["token"], salt="routine", max_age=900)
    except signing.BadSignature:
        raise PlanningError("Preview expired or changed. Generate a fresh preview.")
    require(
        preview == [p.pk, rows],
        "The available schedule changed. Preview it again before publishing.",
    )
    for row in rows:
        Session.objects.create(
            course_id=row["course"],
            instructor_id=row["teacher"],
            start=datetime.fromisoformat(row["start"]),
            end=datetime.fromisoformat(row["end"]),
            room=row["room"],
            kind=row["kind"],
        )
    return f"Published {len(rows)} sessions for section #{d['section']}"
