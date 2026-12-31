"""Subject-scoped staff operations. Resolve every target through the teaching assignment."""

from django.core.exceptions import PermissionDenied
from django.core.validators import URLValidator
from django.shortcuts import get_object_or_404 as find
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from .models import Attendance, Work, Material, Result, Submission, Session
from .views import attachment, submission, required, check
from .services import wake
from django.db import transaction


def extras(p, cs):
    groups = []
    for c in cs:
        roster = []
        for e in c.roster().select_related("student__user"):
            marks = list(
                Result.objects.filter(enrollment=e, course=c).values(
                    "exam", "internal", "external", "practical", "state"
                )
            )
            history = list(
                Attendance.objects.filter(
                    session__course=c, person=e.student, session__cancelled=False
                ).values("session_id", "state")
            )
            roster.append(
                dict(
                    id=e.pk,
                    name=str(e.student),
                    roll=e.roll,
                    marks=marks,
                    history=history,
                )
            )
        groups.append(
            dict(id=c.pk, title=c.name + " · " + str(c.section), students=roster)
        )
    reviews = [
        dict(
            **submission(x),
            student=str(x.student),
            work=x.work.title,
            marks=x.work.marks,
            course=x.work.course_id,
        )
        for x in Submission.objects.filter(work__course__in=cs)
        .exclude(state="Draft")
        .select_related("student__user", "work")
    ]
    return dict(groups=groups, reviews=reviews)


def act(p, path, d, cs, file):
    if path == "review":
        x = find(
            Submission.objects.select_for_update(),
            work__course__in=cs,
            pk=d["id"],
            state="Submitted",
        )
        check(x.work.course.roster().filter(student=x.student).exists())
        x.feedback = required(d, "feedback")
        if d.get("return"):
            x.state = "Returned"
            check(x.work.due > timezone.now(), "Extend the deadline first")
        else:
            x.score = int(d["score"])
            check(0 <= x.score <= x.work.marks, "Invalid score")
            x.state = "Evaluated"
        x.save()
        return
    c = find(cs, pk=d["course"])
    roster = c.roster()
    if path == "record":
        s = find(
            Session,
            pk=d["session"],
            course=c,
            instructor=p,
            cancelled=False,
            start__lte=timezone.now(),
        )
        e = find(roster, pk=d["student"])
        check(d["state"] in ["Present", "Absent", "Late", "Leave"])
        Attendance.objects.update_or_create(
            person=e.student, session=s, defaults={"state": d["state"]}
        )
    elif path == "marks":
        e = find(roster, pk=d["student"])
        parts = {k: int(d[k]) for k in ("internal", "external", "practical")}
        check(
            min(parts.values()) >= 0 and sum(parts.values()) <= 100,
            "Total must be between 0 and 100",
        )
        result = Result(enrollment=e, course=c, exam=required(d, "exam"), **parts)
        result.full_clean()
        result.save()
    elif path in ["assign", "extend"]:
        dt = parse_datetime(d["due"])
        check(dt and timezone.is_naive(dt), "Use local campus time")
        due = timezone.make_aware(dt)
        check(due > timezone.now(), "Select a future deadline")
        if path == "extend":
            w = find(Work, course=c, pk=d["id"])
            check(due > w.due, "Select a later deadline")
            w.due = due
            w.save()
            from .services import notify

            for e in roster:
                notify(e.student, "Deadline extended · " + w.title)
        else:
            total = int(d["marks"])
            check(0 < total <= 1000)
            w = Work(
                course=c,
                title=required(d, "title"),
                body=required(d, "body"),
                due=due,
                marks=total,
                file=attachment(file),
            )
            w.full_clean()
            w.save()
    elif path == "resource":
        link = d.get("url", "")
        if link:
            URLValidator(schemes=["https"])(link)
        check(link or file, "Choose a file or add an HTTPS link")
        item = Material(
            course=c, title=required(d, "title"), url=link, file=attachment(file)
        )
        item.full_clean()
        item.save()
    else:
        raise PermissionDenied
