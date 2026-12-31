"""Attendance, teaching workload and academic progress for current registrations."""

from collections import defaultdict
from datetime import date
from django.shortcuts import get_object_or_404 as find
from django.utils import timezone
from rest_framework.decorators import api_view
from rest_framework.response import Response
from .models import Profile, Attendance, Session, Result, Submission, Duty, Work
from .coordinator import scope


def summarize(states, inst):
    n = len(states)
    attended = states.count("Present") + inst.late_counts * states.count("Late")
    eligible = n - inst.exclude_leave * states.count("Leave")
    pct = round(100 * attended / eligible, 1) if eligible else None
    return [
        n,
        attended,
        states.count("Absent"),
        states.count("Late"),
        states.count("Leave"),
        pct if pct is not None else "—",
        "Low" if pct is not None and pct < inst.threshold else "",
    ]


@api_view(["GET"])
def report(request):
    p = find(Profile, user=request.user)
    cs = scope(p)
    d = request.query_params
    try:
        if d.get("section"):
            cs = cs.filter(section_id=int(d["section"]))
        if d.get("course"):
            cs = cs.filter(pk=int(d["course"]))
        start = date.fromisoformat(d["start"]) if d.get("start") else None
        end = date.fromisoformat(d["end"]) if d.get("end") else None
        if start and end and end < start:
            raise ValueError
    except ValueError:
        return Response({"error": "Check your report filters."}, status=400)
    lessons = (
        Session.objects.filter(course__in=cs, cancelled=False)
        .exclude(kind="Exam")
        .select_related("instructor__user")
    )
    if start:
        lessons = lessons.filter(start__date__gte=start)
    if end:
        lessons = lessons.filter(start__date__lte=end)
    now = timezone.now()
    taught = defaultdict(int)
    totals = defaultdict(int)
    scheduled = defaultdict(int)
    minutes = defaultdict(float)
    instructors = {}
    for s in lessons:
        key = (s.course_id, s.instructor_id)
        scheduled[key] += 1
        minutes[key] += (s.end - s.start).total_seconds() / 60
        instructors[key] = str(s.instructor)
        if s.start <= now:
            taught[key] += 1
            totals[s.course_id] += 1
    marks = defaultdict(list)
    for cid, uid, state in Attendance.objects.filter(
        session__in=lessons, session__start__lte=now, person__campus=p.campus
    ).values_list("session__course_id", "person_id", "state"):
        marks[cid, uid].append(state)
    grades = defaultdict(list)
    for r in Result.objects.filter(
        course__in=cs, state="Published", enrollment__student__campus=p.campus
    ):
        grades[r.course_id, r.enrollment_id].append(
            r.internal + r.external + r.practical
        )
    submitted = defaultdict(set)
    for cid, student, w in Submission.objects.filter(
        work__course__in=cs, state__in=["Submitted", "Evaluated"]
    ).values_list("work__course_id", "student_id", "work_id"):
        submitted[cid, student].add(w)
    duty = defaultdict(list)
    for t in Duty.objects.filter(author=p, course__in=cs, owner__campus=p.campus):
        duty[t.course_id].append(t)
    fields = ["Recorded", "Attended", "Absent", "Late", "Leave", "Rate %", "Flag"]

    def table(cols):
        return dict(columns=cols, rows=[])

    base = ["Section", "Subject"]
    tables = {
        "Students": table(base + ["Roll", "Student", "Unmarked"] + fields),
        "Teachers": table(base + ["Teacher", "Sessions", "Hours", "Unmarked"] + fields),
        "Performance": table(
            base
            + [
                "Roll",
                "Student",
                "Published exams",
                "Average / 100",
                "Assignments",
                "Submitted",
            ]
        ),
        "Tasks": table(
            base + ["Assigned", "Waiting", "Overdue", "To review", "Completed"]
        ),
    }
    rows = {k: v["rows"] for k, v in tables.items()}
    for c in cs:
        prefix = [str(c.section), c.name]
        count = Work.objects.filter(course=c).count()
        for e in c.roster().select_related("student__user").order_by("roll"):
            person = prefix + [e.roll, str(e.student)]
            states = marks[c.pk, e.student_id]
            rows["Students"].append(
                person + [totals[c.pk] - len(states)] + summarize(states, p.campus)
            )
            scores = grades[c.pk, e.pk]
            rows["Performance"].append(
                person
                + [
                    len(scores),
                    round(sum(scores) / len(scores), 2) if scores else "—",
                    count,
                    len(submitted[c.pk, e.student_id]),
                ]
            )
        instructors.setdefault((c.pk, c.teacher_id), str(c.teacher))
        for k, name in instructors.items():
            if k[0] != c.pk:
                continue
            rows["Teachers"].append(
                prefix
                + [
                    name,
                    scheduled[k],
                    round(minutes[k] / 60, 2),
                    taught[k] - len(marks[k]),
                ]
                + summarize(marks[k], p.campus)
            )
        tasks = duty[c.pk]
        overdue = sum(1 for t in tasks if not t.reply and t.due and t.due < now)
        waiting = sum(not t.reply for t in tasks) - overdue
        done = sum(t.finished for t in tasks)
        rows["Tasks"].append(
            prefix
            + [
                len(tasks),
                waiting,
                overdue,
                len(tasks) - waiting - overdue - done,
                done,
            ]
        )
    return Response({"tables": tables, "threshold": p.campus.threshold})
