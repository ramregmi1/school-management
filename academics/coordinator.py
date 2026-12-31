"""Operations restricted to active programs supervised by this coordinator."""

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction, IntegrityError
from django.db.models import Q, F
from django.shortcuts import get_object_or_404 as find
from django.utils import timezone
from rest_framework.decorators import api_view
from rest_framework.response import Response
from .models import (
    Activity,
    Alert,
    Attendance,
    Course,
    Duty,
    Institution,
    Profile,
    Registration,
    Result,
    Section,
    Session,
)
from .services import courses, notify, recipients
from .views import required, attachment
from .planner import available, local, plan, PlanningError, require


def scope(p):
    if p.role != "Coordinator":
        raise PermissionDenied
    return (
        courses(p)
        .filter(section__program__active=True)
        .order_by("section__program__name", "section__level", "section__label", "name")
    )


def teachers(p):
    return Profile.objects.filter(
        campus=p.campus, role="Teacher", user__is_active=True
    ).select_related("user")


def sections(p):
    return (
        Section.objects.filter(
            program__campus=p.campus, program__active=True, program__coordinator=p
        )
        .select_related("program")
        .order_by("program__name", "level", "label")
    )


def duty_row(t):
    return dict(
        id=t.pk,
        course=t.course_id,
        text=t.text,
        reply=t.reply,
        feedback=t.feedback,
        due=t.due,
        priority=t.priority,
        finished=t.finished,
        owner=str(t.owner),
        role=t.owner.role,
        file=f"/api/files/duty/{t.pk}/" if t.file else "",
    )


def assigned_work(p, cs):
    # Legacy duties have no course. Only retain people still supervised by p.
    active_ids = {person.pk for c in cs for person in recipients(c)}
    return Duty.objects.filter(author=p, owner__campus=p.campus).filter(
        Q(course__in=cs) | Q(course=None, owner_id__in=active_ids)
    )


def dashboard(p):
    cs = scope(p)
    session_qs = (
        Session.objects.filter(course__in=cs)
        .select_related("course", "instructor__user")
        .order_by("start")
    )
    records = {}
    for sid, person, state in Attendance.objects.filter(
        session__course__in=cs, person__campus=p.campus
    ).values_list("session_id", "person_id", "state"):
        records.setdefault(sid, {})[person] = state
    sessions = [
        dict(
            id=s.pk,
            course=s.course_id,
            teacher=s.instructor_id,
            teacherName=str(s.instructor),
            start=s.start,
            end=s.end,
            room=s.room,
            kind=s.kind,
            link=s.url,
            instructions=s.instructions,
            cancelled=s.cancelled,
            revision=s.revision,
            marks=records.get(s.pk, {}),
        )
        for s in session_qs
    ]
    subjects = []
    for c in cs:
        students = [
            dict(id=e.student_id, name=str(e.student), roll=e.roll)
            for e in c.roster().select_related("student__user").order_by("roll")
        ]
        subjects.append(
            dict(
                id=c.pk,
                title=c.name,
                code=c.code,
                group=str(c.section),
                section=c.section_id,
                teacher=c.teacher_id,
                teacherName=str(c.teacher),
                students=students,
            )
        )
    tasks = assigned_work(p, cs).select_related("owner__user").order_by("-pk")
    results = [
        dict(
            id=r.pk,
            course=r.course_id,
            student=str(r.enrollment.student),
            exam=r.exam,
            internal=r.internal,
            external=r.external,
            practical=r.practical,
            state=r.state,
        )
        for r in Result.objects.filter(
            course__in=cs, enrollment__student__campus=p.campus
        )
        .select_related("enrollment__student__user")
        .order_by("-pk")
    ]
    return dict(
        name=str(p),
        campus=str(p.campus),
        sections=[dict(id=x.pk, title=str(x)) for x in sections(p)],
        teachers=[dict(id=x.pk, name=str(x), number=x.number) for x in teachers(p)],
        courses=subjects,
        sessions=sessions,
        tasks=[duty_row(x) for x in tasks],
        results=results,
        activity=list(p.activity_set.order_by("-pk").values("created", "action")[:30]),
    )


def allocate(p, cs, d):
    teacher = find(teachers(p), pk=d["teacher"])
    if d["action"] == "create":
        group = find(sections(p), pk=d["section"])
        c = Course(
            section=group,
            teacher=teacher,
            name=required(d, "title"),
            code=required(d, "code"),
        )
        c.full_clean()
        c.save()
        for e in group.enrollment_set.filter(
            active=True, student__campus=p.campus, student__role="Student"
        ):
            Registration.objects.create(enrollment=e, course=c)
    else:
        c = find(cs, pk=d["course"])
        require(teacher != c.teacher, "This teacher is already allocated.")
        now = timezone.now()
        pending = c.session_set.filter(
            end__gt=now, cancelled=False, instructor=c.teacher
        )
        require(
            not pending.filter(start__lte=now).exists(),
            "Wait for the current session to end.",
        )
        for s in pending:
            available(c, s.start, s.end, teacher)
            require(
                not Session.objects.filter(
                    instructor=teacher,
                    cancelled=False,
                    start__lt=s.end,
                    end__gt=s.start,
                ).exists(),
                "This teacher has an overlapping class. Change the routine first.",
            )
        old = c.teacher
        c.teacher = teacher
        c.full_clean()
        c.save()
        Alert.objects.filter(session__in=pending).update(obsolete=True)
        pending.update(instructor=teacher, revision=F("revision") + 1)
        notify(old, f"Teaching assignment ended · {c.name} · {c.section}")
    for u in recipients(c):
        notify(u, f"Teaching assignment · {c.name} · {teacher} · {c.section}")
    return f"Allocated {teacher} to {c.name} · {c.section}"


def schedule(p, cs, d):
    if d["action"] == "single":
        s = Session(course=find(cs, pk=d["course"]))
    else:
        s = find(
            Session.objects.select_related("course__teacher"),
            pk=d["id"],
            course__in=cs,
            cancelled=False,
            start__gt=timezone.now(),
        )
        require(s.revision == int(d["revision"]), "This class changed. Refresh first.")
    if d["action"] == "cancel":
        s.cancelled = True
    else:
        s.start = local(d["start"])
        s.end = local(d["end"])
        former = s.instructor
        if d.get("instructor"):
            s.instructor = find(teachers(p), pk=d["instructor"])
        elif not former:
            s.instructor = s.course.teacher
        available(s.course, s.start, s.end, s.instructor)
        if former and former != s.instructor:
            notify(former, f"Session reassigned · {s.course.name} · {s.room}")
        s.kind = d["kind"]
        s.room = required(d, "room")
        s.instructions = d.get("instructions", "")
        s.url = d.get("link", "").strip()
        require(not s.url or s.url.startswith("https://"), "Use an HTTPS meeting link.")
        s.full_clean()
    s.save()
    return f"{d['action'].title()} · {s}"


def roll(p, cs, d):
    s = find(
        Session, course__in=cs, pk=d["id"], cancelled=False, start__lte=timezone.now()
    )
    people = {
        e.student_id: e.student for e in s.course.roster().select_related("student")
    }
    if s.instructor and s.instructor.campus_id == p.campus_id:
        people[s.instructor_id] = s.instructor
    changes = []
    existing = dict(s.attendance_set.values_list("person_id", "state"))
    for k in d:
        if not k.startswith("mark_"):
            continue
        pk = int(k[5:])
        if pk not in people:
            raise PermissionDenied
        state = d[k]
        if not state:
            continue
        require(
            state in ["Present", "Absent", "Late", "Leave"],
            "Invalid attendance status.",
        )
        previous = existing.get(pk, "")
        require(
            d.get("was_" + str(pk), "") == previous,
            "The register changed. Refresh and try again.",
        )
        if previous != state:
            changes.append((people[pk], previous, state))
    require(changes, "No changes to save.")
    for u, old, new in changes:
        Attendance.objects.update_or_create(
            session=s, person=u, defaults={"state": new}
        )
        Activity.objects.create(
            person=p, action=f"Attendance · {s} · {u} · {old or 'Unmarked'} → {new}"
        )
    return f"Saved {len(changes)} attendance records"


def distribute(p, cs, d):
    c = find(cs, pk=d["course"])
    group = d["audience"]
    targets = {str(u.pk): u for u in recipients(c)}
    if group == "SectionTeachers":
        group_courses = cs.filter(section=c.section, teacher__user__is_active=True)
        per_teacher = {x.teacher_id: x for x in group_courses}
        people = [x.teacher for x in per_teacher.values()]
    elif group in ("All", "Students", "Teachers"):
        people = [
            u for u in targets.values() if group == "All" or u.role + "s" == group
        ]
    elif group in targets:
        people = [targets[group]]
    else:
        raise PermissionDenied
    require(people, "No recipients registered.")
    message = required(d, "message")
    if d["action"] == "notice":
        for u in people:
            notify(
                u, f"{c.section if group == 'SectionTeachers' else c.name} · {message}"
            )
        return f"Notice · {c} · {len(people)} recipients"
    due = local(d["due"])
    require(due > timezone.now(), "Choose a future deadline.")
    priority = d["priority"]
    require(priority in ["Normal", "High", "Urgent"], "Invalid priority.")
    file = attachment(d.get("file"))
    for u in people:
        t = Duty.objects.create(
            author=p,
            owner=u,
            course=per_teacher[u.pk] if group == "SectionTeachers" else c,
            text=message,
            priority=priority,
            due=due,
            file=file,
        )
        file = t.file.name
    return f"Assigned work · {c} · {len(people)} recipients"


def action(p, d):
    # Serialize timetable checks and writes across all programs of this campus.
    Institution.objects.select_for_update().get(pk=p.campus_id)
    cs = scope(p)
    op = d["action"]
    if op in ("preview", "publish"):
        return plan(p, cs, d)
    if op in ("allocate", "create"):
        return allocate(p, cs, d)
    if op in ("single", "edit", "cancel"):
        return schedule(p, cs, d)
    if op == "roll":
        return roll(p, cs, d)
    if op in ("assign", "notice"):
        return distribute(p, cs, d)
    if op == "review":
        t = find(assigned_work(p, cs).select_for_update(), pk=d["id"], finished=False)
        require(
            t.reply and d["decision"] in ["Complete", "Return"],
            "A response is required first.",
        )
        t.feedback = required(d, "feedback")
        t.finished = d["decision"] == "Complete"
        if not t.finished:
            t.reply = ""
        t.save()
        notify(t.owner, f"Task {'completed' if t.finished else 'returned'} · {t.text}")
        return f"{d['decision']} task #{t.pk}"
    if op == "verify":
        r = find(
            Result.objects.select_for_update(),
            course__in=cs,
            state="Submitted",
            enrollment__student__campus=p.campus,
            pk=d["id"],
        )
        r.state = "Verified"
        r.save()
        return f"Verified result #{r.pk}"
    raise PermissionDenied


@api_view(["GET", "POST"])
def coordinator(request):
    p = find(Profile, user=request.user)
    if p.role != "Coordinator":
        raise PermissionDenied
    if request.method == "GET":
        return Response(dashboard(p))
    try:
        with transaction.atomic():
            result = action(p, request.data)
            if isinstance(result, dict):
                return Response(result)
            Activity.objects.create(person=p, action=result)
            return Response({"message": result})
    except PlanningError as ex:
        return Response({"error": str(ex)}, status=400)
    except ValidationError as ex:
        return Response({"error": " ".join(ex.messages)}, status=400)
    except (
        ValueError,
        KeyError,
        TypeError,
        IntegrityError,
        OverflowError,
        AttributeError,
        OSError,
    ):
        return Response(
            {"error": "Check input, dates, file type and required fields."}, status=400
        )
