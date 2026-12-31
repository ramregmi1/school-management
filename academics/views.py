from django.db import models as m
import os, io, math, json
from pathlib import Path
from urllib.parse import urlsplit
from django.core.cache import cache
from django.core.exceptions import PermissionDenied, ValidationError
from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.contrib.auth.forms import (
    PasswordChangeForm,
    PasswordResetForm,
    SetPasswordForm,
)
from django.contrib.auth.tokens import default_token_generator
from django.views.decorators.csrf import csrf_protect, ensure_csrf_cookie
from django.utils.http import urlsafe_base64_decode

from django.http import FileResponse, Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404 as find
from django.conf import settings
from django.db import transaction, IntegrityError
from django.utils import timezone
from datetime import date, timedelta
from rest_framework.decorators import api_view
from rest_framework.response import Response
from PIL import Image
from .models import (
    User,
    Profile,
    Course,
    Session,
    Attendance,
    Work,
    Submission,
    Material,
    Result,
    Ticket,
    Event,
    Activity,
    Duty,
    Alert,
    Enrollment,
)
from .services import courses, placement, attendance, remind, timetable


def check(ok, msg="Invalid request"):
    if not ok:
        raise ValueError(msg)


@ensure_csrf_cookie
def index(request):
    return FileResponse(
        open(settings.BASE_DIR / "web/dist/index.html", "rb"), content_type="text/html"
    )


@csrf_protect
def auth(request):
    if request.method != "POST":
        return JsonResponse({"signed": request.user.is_authenticated})
    data = request.POST
    action = data.get("action")
    if action == "logout":
        logout(request)
        return JsonResponse({})
    key = "limit:" + str(request.META.get("REMOTE_ADDR"))
    cache.add(key, 0, 300)
    if cache.incr(key) > 30:
        return JsonResponse({"error": "Try again in five minutes"}, status=429)
    if action == "forgot":
        f = PasswordResetForm(data)
        if f.is_valid():
            f.save(
                request=request,
                use_https=request.is_secure(),
                email_template_name="reset.txt",
            )
        return JsonResponse(
            {"message": "If registered, your email will receive a recovery link."}
        )
    if action == "reset":
        try:
            user = User.objects.get(pk=urlsafe_base64_decode(data["uid"]).decode())
        except (User.DoesNotExist, ValueError, KeyError):
            return JsonResponse({"error": "Invalid link"}, status=400)
        if not user.is_active or not default_token_generator.check_token(user, data.get("token")):
            return JsonResponse({"error": "Expired link"}, status=400)
        form = SetPasswordForm(user, data)
        if form.is_valid():
            form.save()
            return JsonResponse({"message": "Password updated. Sign in again."})
        return JsonResponse({"error": form.errors.as_text()}, status=400)
    name = data.get("id", "").strip()
    if "@" in name:
        matches = User.objects.filter(email__iexact=name)
        name = matches.get().username if matches.count() == 1 else ""
    elif not User.objects.filter(username=name).exists():
        profile = Profile.objects.filter(number=name).first()
        if profile:
            name = profile.user.username
    user = authenticate(request, username=name, password=data.get("password", ""))
    if not user or not hasattr(user, "profile"):
        return JsonResponse(
            {"error": "Check your credentials or contact your institution."}, status=403
        )
    login(request, user)
    request.session["account_version"] = user.profile.session_version
    request.session.set_expiry(1209600 if data.get("remember") else 0)
    Activity.objects.create(person=user.profile, action="Sign in")
    return JsonResponse({})


def attachment(file, photo=False):
    if not file:
        return ""
    check(file.size <= 5 * 1024**2, "Maximum file size is 5 MB")
    ext = Path(file.name).suffix.lower()
    if ext in [".jpg", ".jpeg", ".png"]:
        img = Image.open(file)
        check(
            img.format in ["JPEG", "PNG"] and img.width * img.height <= 16000000,
            "Invalid image",
        )
        img.verify()
    elif ext == ".pdf" and not photo:
        check(file.read(5) == b"%PDF-", "Invalid PDF")
    elif ext == ".txt" and not photo:
        file.read().decode()
    else:
        raise ValueError("Upload a JPEG, PNG, PDF or plain text file")
    file.seek(0)
    return file


def card(p):
    return dict(
        id=p.pk,
        name=str(p),
        email=p.user.email,
        office=p.office,
        title=p.designation,
        avatar=f"/api/files/photo/{p.pk}/" if p.avatar else None,
    )


def personal(p):
    return dict(
        **card(p),
        role=p.role,
        account=p.user.username,
        number=p.number,
        phone=p.phone,
        address=p.address,
        emergency=p.emergency,
        dob=p.dob,
        gender=p.gender,
        campus=p.campus.name,
        university=p.campus.university,
        threshold=p.campus.threshold,
        reminders=p.reminders,
        emails=p.email_alerts,
        push=bool(p.push),
        vapid=os.getenv("VAPID_PUBLIC", ""),
        logins=list(
            p.activity_set.filter(action="Sign in")
            .order_by("-pk")
            .values_list("created", flat=True)[:6]
        ),
    )


def results(p):
    items = []
    for r in (
        Result.objects.filter(enrollment__student=p, state="Published")
        .select_related("course", "enrollment__section__program")
        .order_by("-enrollment__since", "-id")
    ):
        total = r.internal + r.external + r.practical
        _, grade, gp = next(
            x for x in sorted(p.campus.grades, reverse=True) if total >= x[0]
        )
        items.append(
            dict(
                id=r.pk,
                subject=r.course.name,
                code=r.course.code,
                credits=r.course.credits,
                term=str(r.enrollment.section),
                exam=r.exam,
                internal=r.internal,
                external=r.external,
                practical=r.practical,
                total=total,
                grade=grade,
                gp=gp,
            )
        )
    return items


def session(s):
    return dict(
        id=s.pk,
        course=s.course_id,
        subject=s.course.name,
        teacher=str(s.instructor or s.course.teacher),
        group=str(s.course.section),
        room=s.room,
        start=s.start,
        end=s.end,
        kind=s.kind,
        link=s.url,
        instructions=s.instructions,
        cancelled=s.cancelled,
        updated=s.revision > 0,
    )


def submission(x):
    return dict(
        id=x.pk,
        state=x.state,
        answer=x.answer,
        score=x.score,
        feedback=x.feedback,
        created=x.created,
        file=f"/api/files/submission/{x.pk}/" if x.file else "",
    )


def work(w, p):
    return dict(
        id=w.pk,
        title=w.title,
        subject=w.course.name,
        course=w.course_id,
        teacher=str(w.course.teacher),
        body=w.body,
        marks=w.marks,
        due=w.due,
        file=f"/api/files/work/{w.pk}/" if w.file else "",
        history=[submission(x) for x in w.submission_set.filter(student=p)],
    )


def alerts(p):
    return list(
        p.alert_set.filter(
            m.Q(session__isnull=True) | m.Q(session__in=timetable(p, courses(p))),
            obsolete=False,
        ).values("id", "message", "read", "created")
    )


def dashboard(p):
    cs = courses(p)
    remind(p)
    e = placement(p)
    group = e.section if e else None
    coord = group.program.coordinator if group else None
    subjects = [
        dict(
            id=c.pk,
            title=c.name,
            code=c.code,
            group=str(c.section),
            teacher=card(c.teacher),
            credits=c.credits,
            theory=c.theory,
            lab=c.lab,
            syllabus=c.syllabus,
        )
        for c in cs
    ]
    sessions = [
        session(s)
        for s in timetable(p, cs)
        .select_related(
            "course__section__program", "course__teacher__user", "instructor__user"
        )
        .order_by("start")
    ]
    data = dict(
        profile=personal(p),
        subjects=subjects,
        teachers=list({x["teacher"]["id"]: x["teacher"] for x in subjects}.values()),
        coordinator=card(coord) if coord and coord.campus_id == p.campus_id else None,
        enrollment=dict(
            label=str(group),
            department=group.program.department,
            roll=e.roll,
            since=e.since,
            year=group.year,
        )
        if group
        else None,
        history=[
            dict(
                term=str(x.section),
                since=x.since,
                active=x.active,
                attendance=list(
                    Attendance.objects.filter(
                        person=p,
                        session__course__section=x.section,
                        session__cancelled=False,
                    ).values("state", "session__start", "session__course__name")
                ),
            )
            for x in p.enrollment_set.all()
        ],
        routine=[s for s in sessions if s["kind"] != "Exam"],
        examinations=[s for s in sessions if s["kind"] == "Exam"],
        attendance=attendance(p, cs),
        assignments=[
            work(w, p)
            for w in Work.objects.filter(course__in=cs)
            .select_related("course__teacher__user")
            .order_by("due")
        ],
        materials=[
            dict(
                id=m.pk,
                title=m.title,
                course=m.course_id,
                subject=m.course.name,
                url=m.url,
                file=f"/api/files/material/{m.pk}/" if m.file else "",
            )
            for m in Material.objects.filter(course__in=cs).select_related("course")
        ],
        notifications=alerts(p),
        results=results(p),
        events=list(Event.objects.filter(campus=p.campus).values("day", "title")),
        requests=list(
            p.ticket_set.order_by("-pk").values(
                "id", "kind", "message", "status", "response", "start", "end"
            )
        ),
        duties=[
            dict(
                id=t.pk,
                text=t.text,
                reply=t.reply,
                priority=t.priority,
                due=t.due,
                feedback=t.feedback,
                finished=t.finished,
                subject=t.course.name if t.course else "",
                file=f"/api/files/duty/{t.pk}/" if t.file else "",
            )
            for t in p.duty_set.select_related("course").order_by("-pk")
        ],
    )
    if p.role == "Teacher":
        from .teacher import extras

        data.update(extras(p, cs))
    return data


def required(d, key):
    t = d.get(key, "").strip()
    check(t and len(t) <= 5000, "Please complete the required fields")
    return t


def change(request, p, path):
    d = request.data
    cs = courses(p)
    file = request.FILES.get("file")
    if path == "profile":
        for name in ["phone", "address", "emergency"]:
            if name in d:
                setattr(p, name, d[name][:150])
        if file:
            p.avatar = attachment(file, True)
        p.save(update_fields=["phone", "address", "emergency", "avatar"])
    elif path == "password":
        f = PasswordChangeForm(p.user, d)
        check(f.is_valid(), f.errors.as_text())
        f.save()
        update_session_auth_hash(request, p.user)
    elif path == "preferences":
        nums = (
            [int(n) for n in d.getlist("minutes")]
            if hasattr(d, "getlist")
            else d.get("minutes", [])
        )
        check(isinstance(nums, list) and set(nums) <= {5, 15, 30})
        p.reminders = nums
        p.email_alerts = bool(d.get("email"))
        p.save(update_fields=["reminders", "email_alerts"])
    elif path == "push":
        sub = json.loads(d["subscription"])
        if sub:
            url = urlsplit(sub["endpoint"])
            check(
                url.scheme == "https"
                and url.hostname
                in (
                    "fcm.googleapis.com",
                    "updates.push.services.mozilla.com",
                    "web.push.apple.com",
                )
                and not url.username
                and not url.port
            )
        p.push = sub
        p.save(update_fields=["push"])
    elif path == "notifications/read-all":
        p.alert_set.update(read=True)
    elif path.startswith("notifications/") and path.endswith("/read"):
        a = find(p.alert_set, pk=int(path.split("/")[1]))
        a.read = True
        a.save()
    elif path == "duty":
        task = find(
            p.duty_set.select_for_update(), pk=d["id"], reply="", finished=False
        )
        task.reply = required(d, "reply")
        task.save()
        from .services import notify

        notify(task.author, f"Task reply from {p} · {task.text}")
    elif path in [
        "leave",
        "complaints",
        "attendance/corrections",
        "results/corrections",
        "reschedule",
    ]:
        kind = {
            "leave": "Leave",
            "complaints": "Complaint",
            "attendance/corrections": "Attendance",
            "results/corrections": "Result",
            "reschedule": "Reschedule",
        }[path]
        msg = required(d, "message")
        if kind == "Attendance":
            find(Attendance, person=p, pk=d["id"])
        if kind == "Result":
            find(Result, enrollment__student=p, state="Published", pk=d["id"])
        if kind == "Reschedule":
            check(p.role == "Teacher")
            find(Session, course__in=cs, pk=d["id"])
        if kind in ["Attendance", "Result", "Reschedule"]:
            msg = "#" + str(d["id"]) + " · " + msg
        start = end = None
        if path == "leave":
            start = date.fromisoformat(d["start"])
            end = date.fromisoformat(d["end"])
            check(end >= start, "Invalid dates")
        Ticket.objects.create(
            owner=p, kind=kind, message=msg, start=start, end=end, file=attachment(file)
        )
    elif (
        path.startswith("assignments/")
        and path.endswith("/submit")
        and p.role == "Student"
    ):
        w = find(
            Work.objects.select_for_update(), pk=int(path.split("/")[1]), course__in=cs
        )
        last = Submission.objects.filter(student=p, work=w).first()
        check(w.due >= timezone.now(), "The deadline has passed")
        check(not last or last.state in ["Returned", "Draft"], "Already submitted")
        answer = d.get("answer", "").strip()
        upload = attachment(file) or (last.file if last else "")
        check(answer or upload, "Add an answer or file")
        Submission.objects.create(
            student=p,
            work=w,
            answer=answer,
            file=upload,
            state="Draft" if d.get("draft") else "Submitted",
        )
    elif p.role == "Teacher":
        from .teacher import act

        act(p, path, d, cs, file)
    else:
        raise PermissionDenied
    Activity.objects.create(person=p, action=path)


@api_view(["GET", "PATCH", "POST"])
def api(request, role, path="dashboard"):
    p = find(Profile, user=request.user)
    if role != p.role.lower() or role not in ("student", "teacher"):
        raise PermissionDenied
    path = path.strip("/")
    try:
        if request.method != "GET":
            with transaction.atomic():
                change(request, p, path)
            return Response({"ok": True})
        if path == "notifications":
            remind(p)
            return Response(alerts(p))
        data = dashboard(p)
        if path == "dashboard":
            return Response(data)
        if path.startswith("assignments/"):
            return Response(
                work(find(Work, course__in=courses(p), pk=int(path.split("/")[1])), p)
            )
        if path == "attendance/summary":
            return Response(data["attendance"]["overall"])
        if path in ["routine/today", "routine/weekly", "classes/upcoming"]:
            days = {"routine/today": 1, "routine/weekly": 7, "classes/upcoming": 365}[
                path
            ]
            today = timezone.localdate()
            return Response(
                [
                    s
                    for s in data["routine"]
                    if today
                    <= timezone.localdate(s["start"])
                    < today + timedelta(days=days)
                    and (
                        path != "classes/upcoming"
                        or not s["cancelled"]
                        and s["start"] > timezone.now()
                    )
                ]
            )
        if path == "academic-history":
            path = "history"
        if path not in data:
            raise Http404
        return Response(data[path])
    except (
        ValueError,
        KeyError,
        IndexError,
        ValidationError,
        IntegrityError,
        OSError,
        TypeError,
        OverflowError,
        Image.DecompressionBombError,
    ) as ex:
        return Response(
            {
                "error": str(ex)
                if type(ex) == ValueError and len(str(ex)) < 90
                else "Invalid or duplicate entry"
            },
            status=400,
        )


@api_view(["GET"])
def download(request, kind, pk):
    p = find(Profile, user=request.user)
    cs = courses(p)
    if kind == "photo":
        people = {
            p.pk,
            *cs.values_list("teacher_id", flat=True),
            *cs.values_list("section__program__coordinator_id", flat=True),
        }
        if pk not in people:
            raise Http404
        f = find(Profile, pk=pk, campus=p.campus).avatar
    elif kind == "duty":
        from .models import Duty

        t = find(Duty, pk=pk, owner__campus=p.campus)
        if t.owner != p:
            from .coordinator import assigned_work, scope

            if (
                p.role != "Coordinator"
                or not assigned_work(p, scope(p)).filter(pk=t.pk).exists()
            ):
                raise Http404
        f = t.file
    elif kind == "submission":
        x = find(Submission, pk=pk)
        if x.student != p and not (
            p.role == "Teacher"
            and x.state != "Draft"
            and cs.filter(pk=x.work.course_id).exists()
        ):
            raise Http404
        f = x.file
    elif kind in ["material", "work"]:
        f = find(Material if kind == "material" else Work, course__in=cs, pk=pk).file
    else:
        raise Http404
    if not f:
        raise Http404
    return FileResponse(
        f.open(), as_attachment=kind != "photo", filename=Path(f.name).name
    )


@api_view(["GET"])
def export(request, name):
    p = find(Profile, user=request.user)
    data = dashboard(p)
    if name == "routine.ics":
        lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//UCMS//Routine//EN"]
        for s in data["routine"]:
            if s["cancelled"]:
                continue
            fmt = "%Y%m%dT%H%M%SZ"
            lines += [
                "BEGIN:VEVENT",
                f"UID:{s['id']}@ucms",
                "DTSTAMP:" + timezone.now().strftime(fmt),
                "DTSTART:" + s["start"].strftime(fmt),
                "DTEND:" + s["end"].strftime(fmt),
                "SUMMARY:" + s["subject"].replace(chr(10), " "),
                "LOCATION:" + s["room"].replace(chr(10), " "),
                "END:VEVENT",
            ]
        return HttpResponse(
            "\r\n".join(lines + ["END:VCALENDAR", ""]),
            content_type="text/calendar",
            headers={"Content-Disposition": "attachment; filename=routine.ics"},
        )
    from reportlab.pdfgen.canvas import Canvas

    rows = {
        "routine.pdf": [
            f"{timezone.localtime(s['start']):%Y-%m-%d %H:%M} - {timezone.localtime(s['end']):%H:%M}  {s['subject']}  {s['room']}  {'Cancelled' if s['cancelled'] else ''}"
            for s in data["routine"]
        ],
        "attendance.pdf": [
            f"{timezone.localtime(s['start']):%Y-%m-%d}  {s['subject']}  {s['state']}"
            for s in data["attendance"]["records"]
        ],
        "results.pdf": [
            f"{s['term']}  {s['subject']}  {s['total']}/100  {s['grade']}"
            for s in data["results"]
        ],
    }
    if name not in rows:
        raise Http404
    buf = io.BytesIO()
    pdf = Canvas(buf)
    for i, line in enumerate(
        [f"{p.campus}   /   {p}   /   {name[:-4].title()}", *rows[name]]
    ):
        if i and i % 36 == 0:
            pdf.showPage()
        pdf.drawString(30, 790 - i % 36 * 20, line[:95])
    pdf.save()
    buf.seek(0)
    return FileResponse(buf, as_attachment=True, filename=name)


@api_view(["GET"])
def me(request):
    return Response({"role": find(Profile, user=request.user).role.lower()})
