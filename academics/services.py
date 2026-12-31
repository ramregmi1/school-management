from django.db import transaction
from django.db.models.signals import pre_save, post_save
from django.dispatch import receiver
from django.utils import timezone
from channels.layers import get_channel_layer
from asgiref.sync import async_to_sync
from datetime import timedelta
import logging, math, uuid
from .models import (
    Alert,
    Delivery,
    Enrollment,
    Course,
    Session,
    Attendance,
    Work,
    Result,
    Profile,
    Submission,
    Material,
    Duty,
)


def placement(p):
    return (
        Enrollment.objects.select_related("section__program__coordinator__user")
        .filter(student=p, active=True, section__program__campus=p.campus)
        .first()
    )


def courses(p):
    qs = Course.objects.select_related("teacher__user", "section__program").filter(
        active=True, section__program__campus=p.campus, teacher__campus=p.campus
    )
    if p.role == "Student":
        e = placement(p)
        return qs.filter(students=e, section=e.section) if e else qs.none()
    if p.role == "Teacher":
        return qs.filter(teacher=p)
    if p.role == "Coordinator":
        return qs.filter(section__program__coordinator=p)
    return qs.none()


def timetable(p, cs):
    if p.role == "Teacher":
        # Covering a class grants access to the session, not the course roster or marks.
        return Session.objects.filter(
            instructor=p, course__active=True, course__section__program__campus=p.campus
        )
    return Session.objects.filter(course__in=cs)


def wake(pk):
    try:
        async_to_sync(get_channel_layer().group_send)(
            f"person{pk}", {"type": "refresh"}
        )
    except Exception:
        logging.exception("WebSocket refresh failed")


def notify(p, message, key=None, session=None):
    alert, new = Alert.objects.get_or_create(
        owner=p,
        key=f"{p.pk}:{key or uuid.uuid4()}",
        defaults={"message": message, "session": session},
    )
    if not new and alert.obsolete and ":work:" in alert.key:
        alert.obsolete = False
        alert.save()
    if new:
        for channel, on in [
            ("email", p.email_alerts and p.user.email),
            ("push", p.push),
        ]:
            if on:
                Delivery.objects.create(alert=alert, channel=channel)
        transaction.on_commit(lambda: wake(p.pk))
    return alert


def recipients(c):
    if not c.active:
        return []
    return [c.teacher] + [e.student for e in c.roster().select_related("student__user")]


def attendance(p, cs):
    inst = p.campus
    records = list(
        Attendance.objects.filter(
            person=p,
            session__in=timetable(p, cs),
            session__cancelled=False,
            session__start__lte=timezone.now(),
        )
        .select_related("session__course")
        .order_by("-session__start")
    )

    def summary(rows):
        counts = {
            s: sum(x.state == s for x in rows)
            for s in ["Present", "Absent", "Late", "Leave"]
        }
        total = len(rows) - (counts["Leave"] if inst.exclude_leave else 0)
        attended = counts["Present"] + (counts["Late"] if inst.late_counts else 0)
        pct = round(100 * attended / total, 1) if total else None
        target = inst.threshold
        needed = (
            max(0, math.ceil((target * total - 100 * attended) / (100 - target)))
            if target < 100
            else (0 if attended == total else None)
        )
        return dict(counts, total=total, attended=attended, percent=pct, needed=needed)

    return dict(
        overall=summary(records),
        subjects={
            c.pk: summary([x for x in records if x.session.course_id == c.pk])
            for c in cs
        },
        records=[
            dict(
                id=x.pk,
                subject=x.session.course.name,
                start=x.session.start,
                state=x.state,
            )
            for x in records
        ],
    )


@receiver(pre_save, sender=Session)
def revision(sender, instance, **kw):
    if instance.pk:
        old = Session.objects.filter(pk=instance.pk).first()
        if old and any(
            getattr(old, k) != getattr(instance, k)
            for k in (
                "instructor_id",
                "start",
                "end",
                "room",
                "cancelled",
                "kind",
                "url",
                "instructions",
            )
        ):
            instance.revision = old.revision + 1
            instance.changed = True


@receiver(post_save, sender=Session)
def change(sender, instance, created, **kw):
    s = instance
    if not created and not getattr(s, "changed", False):
        return
    s.changed = False
    Alert.objects.filter(session=s).update(obsolete=True)
    if getattr(s, "silent", False) or s.end < timezone.now():
        return
    status = "Cancelled" if s.cancelled else ("Scheduled" if created else "Updated")
    for p in [s.instructor, *recipients(s.course)[1:]]:
        notify(
            p,
            f"{status} · {s.course.name} · {timezone.localtime(s.start):%d %b %H:%M} · {s.room} · {s.instructor}",
            f"change:{s.pk}:{s.revision}",
            s,
        )


@receiver(post_save, sender=Work)
@receiver(post_save, sender=Material)
def assigned(sender, instance, created, **kw):
    if created:
        for p in recipients(instance.course)[1:]:
            notify(p, f"New {sender.__name__.lower()} · {instance.title}")


@receiver(post_save, sender=Result)
def publish(sender, instance, **kw):
    if instance.state == "Published":
        notify(
            instance.enrollment.student,
            "Published result · " + instance.course.name,
            f"result:{instance.pk}",
        )


@receiver(post_save, sender=Submission)
def reviewed(sender, instance, **kw):
    if instance.state in ("Evaluated", "Returned"):
        notify(instance.student, instance.state + " · " + instance.work.title)


@receiver(post_save, sender=Attendance)
def updated(sender, instance, **kw):
    p = instance.person
    transaction.on_commit(lambda: wake(p.pk))
    if p.role == "Student":
        c = instance.session.course
        percent = attendance(p, [c])["overall"]["percent"]
        if percent is not None and percent < p.campus.threshold:
            notify(
                p, f"{c.name} attendance is {percent}%", f"low:{instance.pk}:{percent}"
            )


@receiver(post_save, sender=Duty)
def duty(sender, instance, created, **kw):
    if created:
        notify(instance.owner, "New coordinator task · " + instance.text)


def remind(p, now=None):
    now = now or timezone.now()
    cs = courses(p)
    for s in (
        timetable(p, cs)
        .filter(
            cancelled=False,
            start__gt=now,
            start__lte=now + timedelta(days=7),
        )
        .select_related("course")
    ):
        minutes = (s.start - now).total_seconds() / 60
        due = [
            n
            for n in ([1440, 10080] if s.kind == "Exam" else p.reminders)
            if minutes <= n
        ]
        if due:
            notify(
                p,
                f"{s.course.name} · {s.kind} · {timezone.localtime(s.start):%d %b %H:%M} · {s.room} · {s.instructor}",
                f"due:{s.pk}:{s.revision}:{min(due)}",
                s,
            )
    if p.role == "Student":
        for w in Work.objects.filter(
            course__in=cs, due__gt=now, due__lte=now + timedelta(days=1)
        ):
            if not Submission.objects.filter(
                work=w, student=p, state__in=["Submitted", "Evaluated"]
            ).exists():
                notify(
                    p,
                    f"Assignment due within 24 hours · {w.title}",
                    f"work:{w.pk}:{w.due.timestamp()}",
                )


@receiver(post_save, sender=Work)
def move_deadline(sender, instance, created, **kw):
    if not created:
        Alert.objects.filter(key__contains=f":work:{instance.pk}:").exclude(
            key__endswith=f":{instance.due.timestamp()}"
        ).update(obsolete=True)
