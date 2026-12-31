"""Campus registry. Only the signed-in receptionist can enter this workflow."""

from datetime import date
import secrets

from django.contrib.auth.tokens import default_token_generator
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.validators import validate_email
from django.db import IntegrityError, transaction
from django.db.models import Exists, F, OuterRef, Q
from django.shortcuts import get_object_or_404 as find
from django.utils import timezone
from django.utils.http import urlsafe_base64_encode
from rest_framework.response import Response

from .models import (
    Activity, Alert, Course, Enrollment, Institution, Profile, Program,
    Registration, Result, Section, User, Work,
)
from .services import notify
from .views import check


def field(data, name, *, optional=False, limit=150):
    value = data.get(name, "")
    check(isinstance(value, str), "Enter a text value.")
    value = value.strip()
    check(optional or value, f"Enter {name}.")
    check(len(value) <= limit, f"Use at most {limit} characters for {name}.")
    return value


def positive(data, name, maximum=2**63 - 1):
    raw = str(data.get(name, ""))
    check(raw.isdecimal() and len(raw) <= 19 and 0 < int(raw) <= maximum,
          f"Select a valid {name}.")
    return int(raw)


def students(p):
    return Profile.objects.filter(campus=p.campus, role="Student").select_related("user")


def sections(p):
    return Section.objects.filter(program__campus=p.campus).select_related("program")


def offerings(p):
    return Course.objects.filter(
        section__program__campus=p.campus, active=True,
        teacher__campus=p.campus, teacher__role="Teacher",
    )


def publishable(p):
    return Result.objects.filter(
        state="Approved", enrollment__student__campus=p.campus,
        enrollment__student__role="Student",
        course__section__program__campus=p.campus,
        course__section_id=F("enrollment__section_id"),
        course__students=F("enrollment_id"),
    )


def dashboard(p):
    programs = Program.objects.filter(campus=p.campus).order_by("name")
    groups = sections(p).annotate(
        editable=Q(program__active=True)
        & ~Exists(Enrollment.objects.filter(section_id=OuterRef("pk")))
        & ~Exists(Course.objects.filter(section_id=OuterRef("pk")))
    ).order_by("program__name", "level", "batch", "year", "label")
    enrollments = Enrollment.objects.filter(
        student__in=students(p), section__in=groups
    ).order_by("-since", "-pk")
    placements, previous = {}, {}
    for e in enrollments:
        record = dict(id=e.pk, section=e.section_id, roll=e.roll, since=e.since)
        if e.active:
            placements[e.student_id] = record
        else:
            previous.setdefault(e.student_id, []).append(record)
    marks = publishable(p).select_related("enrollment", "course")
    return dict(
        role=p.role, campus=str(p.campus), name=str(p), today=timezone.localdate(),
        programs=list(programs.values(
            "id", "name", "code", "department", "kind", "levels", "active", "archived"
        )),
        sections=list(groups.values("id", "program_id", "batch", "year", "level", "label", "editable")),
        courses=list(offerings(p).order_by("code").values("section_id", "name", "code")),
        students=[
            dict(id=s.pk, name=str(s), username=s.user.username, number=s.number,
                 email=s.user.email, phone=s.phone, address=s.address,
                 emergency=s.emergency, dob=s.dob, enabled=s.user.is_active,
                 placement=placements.get(s.pk), previous=previous.get(s.pk, []))
            for s in students(p).order_by("-pk")
        ],
        results=[
            dict(id=r.pk, student=r.enrollment.student_id, section=r.enrollment.section_id,
                 subject=r.course.name, code=r.course.code, exam=r.exam,
                 total=r.internal + r.external + r.practical)
            for r in marks.order_by("exam", "course__code", "pk")
        ],
        activity=list(Activity.objects.filter(person=p).exclude(action="Sign in")
                      .order_by("-pk").values("id", "action", "created")[:30]),
    )


def program(p, d, action):
    available = Program.objects.filter(campus=p.campus)
    obj = (find(available, pk=positive(d, "id"))
           if action != "program" else Program(campus=p.campus))
    if action in ("archive", "status"):
        state = d.get("state")
        if action == "archive":
            state = "Active" if obj.archived else "Archived"
        check(state in ("Active", "Inactive", "Archived"), "Choose a program status.")
        obj.active = state == "Active"
        obj.archived = state == "Archived"
        obj.save(update_fields=["active", "archived"])
        return f"{obj.name} · {state}"
    check(not obj.archived, "Restore the program before editing it.")
    levels = positive(d, "levels", 30)
    kind = field(d, "kind")
    check(kind in ("Semester", "Year", "Grade"), "Choose semester, year or grade.")
    if obj.pk:
        check(not obj.section_set.filter(level__gt=levels).exists(),
              "Existing sections use a higher level.")
        check(kind == obj.kind or not obj.section_set.exists(),
              "The level type is fixed once sections exist.")
    obj.name = field(d, "name")
    obj.code = field(d, "code", optional=True, limit=32).upper() or None
    obj.department = field(d, "department")
    obj.kind, obj.levels = kind, levels
    conflict = Q(name__iexact=obj.name)
    if obj.code:
        conflict |= Q(code__iexact=obj.code)
    check(not available.exclude(pk=obj.pk).filter(conflict).exists(),
          "The program name or code is already in use.")
    obj.full_clean()
    obj.save()
    return ("Created " if action == "program" else "Updated ") + obj.name


def section(p, d):
    pr = find(Program, pk=positive(d, "program"), campus=p.campus, active=True)
    group = Section(program=pr)
    if d.get("id"):
        group = find(Section, program=pr, pk=positive(d, "id"))
        check(not group.enrollment_set.exists() and not group.course_set.exists(),
              "This section already has records. Create a new section instead.")
    group.level = positive(d, "level", pr.levels)
    group.batch = field(d, "batch")
    group.year = field(d, "year")
    group.label = field(d, "label")
    check(not pr.section_set.exclude(pk=group.pk).filter(
        level=group.level, batch__iexact=group.batch, year__iexact=group.year,
        label__iexact=group.label,
    ).exists(), "This section already exists.")
    group.full_clean()
    group.save()
    return f"Saved section · {group} · {group.year}"


def contact(s, d):
    name = field(d, "name")
    if s.user.get_full_name() != name:
        s.user.first_name = name
        s.user.last_name = ""
    for key in ("phone", "address", "emergency"):
        if key in d:
            setattr(s, key, field(d, key, optional=True))
    if "dob" in d:
        raw = field(d, "dob", optional=True, limit=10)
        s.dob = date.fromisoformat(raw) if raw else None
        check(not s.dob or s.dob <= timezone.localdate(), "Birth date cannot be in the future.")
    user = s.user
    user.full_clean()
    if user.pk:
        user.save(update_fields=["first_name", "last_name"])
    else:
        user.save()
        s.user = user
    s.full_clean()
    if s.pk:
        s.save(update_fields=["phone", "address", "emergency", "dob"])
    else:
        s.save()


def admit(p, d):
    username = User.normalize_username(field(d, "username"))
    number = field(d, "number")
    email = field(d, "email", limit=254).lower()
    validate_email(email)
    check("@" not in username + number, "Use a username and student ID without @.")
    # Login accepts a username, student ID or email. Never shadow another login.
    conflict = User.objects.filter(
        Q(username__iexact=username) | Q(username__iexact=number)
        | Q(profile__number__iexact=number) | Q(profile__number__iexact=username)
        | Q(email__iexact=email)
    )
    check(not conflict.exists(), "Choose a different username, student ID or email.")
    user = User(username=username, email=email)
    user.set_password(secrets.token_urlsafe(32))
    s = Profile(user=user, campus=p.campus, role="Student", number=number)
    contact(s, d)
    uid = urlsafe_base64_encode(str(user.pk).encode())
    token = default_token_generator.make_token(user)
    return s, f"/?uid={uid}&token={token}"


def enroll(p, s, d, action):
    check(s.user.is_active, "This account is disabled.")
    current = s.enrollment_set.select_for_update().filter(active=True).first()
    if action in ("enroll", "admit"):
        check(not current, "This student already has an active enrollment.")
    else:
        check(current and current.pk == positive(d, "current"),
              "The enrollment changed. Refresh before continuing.")
        check(current.section.program.campus_id == p.campus_id, "Invalid enrollment.")
    target = find(sections(p), pk=positive(d, "section"), program__active=True)
    check(1 <= target.level <= target.program.levels, "Invalid level.")
    roll = field(d, "roll")
    occupied = target.enrollment_set.filter(active=True, roll__iexact=roll)
    check(not occupied.exclude(student=s).exists(), "That roll is in use in this section.")
    if action == "roll":
        check(current.section_id == target.pk, "Choose the current section.")
        current.roll = roll
        current.save(update_fields=["roll"])
        notify(s, f"Your roll number is now {roll}.")
        return f"Updated roll · {s} · {target}"
    if current:
        source = current.section
        check(source.pk != target.pk, "Select a different section.")
        if action == "promote":
            check(source.program_id == target.program_id and
                  source.batch == target.batch and target.level == source.level + 1,
                  "Choose the next level of the same program and batch.")
        elif action == "transfer":
            check(source.program_id != target.program_id or source.level == target.level,
                  "Use promotion to advance in the same program.")
        else:
            raise PermissionDenied
        current.active = False
        current.save(update_fields=["active"])
        # Suppress outstanding assignment reminders from the former subjects.
        old_work = Work.objects.filter(course__students=current, due__gt=timezone.now())
        for pk in old_work.values_list("pk", flat=True):
            Alert.objects.filter(owner=s, key__startswith=f"{s.pk}:work:{pk}:").update(
                obsolete=True
            )
    fresh = Enrollment(student=s, section=target, roll=roll)
    fresh.full_clean()
    fresh.save()
    Registration.objects.bulk_create([
        Registration(enrollment=fresh, course=c)
        for c in offerings(p).filter(section=target)
    ])
    verb = {"transfer": "Transferred", "promote": "Promoted"}.get(action, "Enrolled")
    notify(s, f"{verb} · {target} · {target.year} · Roll {roll}")
    return f"{verb} · {s} · {target} · {target.year}"


def execute(p, d):
    # Coordinator allocations lock the same row before registering the roster.
    Institution.objects.select_for_update().get(pk=p.campus_id)
    action = d["action"]
    extra = {}
    if action in ("program", "edit_program", "status", "archive"):
        summary = program(p, d, action)
    elif action == "section":
        summary = section(p, d)
    elif action == "admit":
        student, link = admit(p, d)
        extra = dict(student=student.pk, setup=link)
        summary = f"Admitted · {student} · {student.number}"
        if d.get("section"):
            summary += " · " + enroll(p, student, d, action)
        else:
            check(not d.get("roll"), "Select a section for this roll number.")
    elif action in ("edit_student", "enroll", "promote", "transfer", "roll"):
        student = find(students(p).select_for_update(), pk=positive(d, "student"))
        if action == "edit_student":
            contact(student, d)
            summary = f"Updated admission · {student} · {student.number}"
        else:
            summary = enroll(p, student, d, action)
    elif action == "advance":
        check(set(d) <= {"action", "id"}, "Publication cannot change marks.")
        result = find(publishable(p).select_for_update(), pk=positive(d, "id"))
        result.state = "Published"
        result.save(update_fields=["state"])
        summary = (f"Published result #{result.pk} · {result.enrollment.student} · "
                   f"{result.course.name} · {result.exam}")
    elif action == "notice":
        target = d.get("to")
        check(target in ("All", "Student", "Teacher"), "Select a valid audience.")
        audience = Profile.objects.filter(
            campus=p.campus, role__in=["Student", "Teacher"], user__is_active=True
        ).select_related("user")
        if target != "All":
            audience = audience.filter(role=target)
        message = field(d, "message", limit=2000)
        count = 0
        for person in audience:
            notify(person, message)
            count += 1
        check(count, "No active recipients.")
        summary = f"Notice · {target} · {count} recipients · {message}"
        extra["count"] = count
    else:
        raise PermissionDenied
    Activity.objects.create(person=p, action=summary)
    return dict(ok=True, **extra)


def reception(request, p):
    if p.role != "Receptionist":
        raise PermissionDenied
    if request.method == "GET":
        return Response(dashboard(p))
    if not isinstance(request.data, dict):
        return Response({"error": "Send one action at a time."}, status=400)
    try:
        with transaction.atomic():
            return Response(execute(p, request.data))
    except ValidationError as error:
        return Response({"error": " ".join(error.messages)}, status=400)
    except ValueError as error:
        return Response({"error": str(error)}, status=400)
    except (IntegrityError, KeyError, TypeError):
        return Response({"error": "Check for missing or duplicate values."}, status=400)
