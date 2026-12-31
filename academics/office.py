"""Retain the pilot's office handoffs while the two academic modules share one database."""

from django.shortcuts import get_object_or_404 as find
from django.db import transaction, IntegrityError
from django.core.exceptions import PermissionDenied, ValidationError
from rest_framework.decorators import api_view
from rest_framework.response import Response
from .models import (
    Profile,
    Program,
    Result,
    Activity,
    Institution,
    Ticket,
)
from .services import courses, notify
from .views import required, check


@api_view(["GET", "POST"])
def office(request):
    p = find(Profile, user=request.user)
    r = p.role
    if r in ["Student", "Teacher"]:
        raise PermissionDenied
    if r == "Coordinator" and (
        request.method != "POST" or request.data.get("action") != "advance"
    ):
        raise PermissionDenied
    cs = courses(p).filter(section__program__active=True)
    campus = p.campus
    people = Profile.objects.filter(role__in=["Teacher", "Student"], campus=campus)
    if r == "University":
        people = Profile.objects.filter(
            campus__university=campus.name, role__in=["Teacher", "Student"]
        )
    flow = {
        "Coordinator": ("Submitted", "Verified"),
        "Chief": ("Verified", "Approved"),
        "Receptionist": ("Approved", "Published"),
        "IT": ("Approved", "Published"),
    }
    old, new = flow.get(r, ("", ""))
    marks = Result.objects.filter(
        state=old,
        course__section__program__campus=campus,
        enrollment__student__campus=campus,
    )
    if r == "Coordinator":
        marks = marks.filter(course__in=cs)

    programs = Program.objects.filter(campus=campus)
    d = request.data
    tickets = (
        Ticket.objects.filter(owner__campus=campus)
        if r == "Chief"
        else Ticket.objects.none()
    )
    if request.method == "POST":
        try:
            with transaction.atomic():
                action = d["action"]
                if action == "advance" and r in flow:
                    x = find(marks.select_for_update(), pk=d["id"])
                    x.state = new
                    x.save()
                    action = new + " result #" + str(x.pk)
                elif action == "notice" and r != "Administrator":
                    for u in people.filter(
                        role__in=[d["to"]]
                        if d["to"] != "All"
                        else ["Student", "Teacher"]
                    ):
                        notify(u, required(d, "message"))
                    action = "Notice · " + d["message"]
                elif action == "respond" and r == "Chief":
                    t = find(tickets, pk=d["id"])
                    t.response = required(d, "response")
                    t.status = d["status"]
                    t.full_clean()
                    t.save()
                    notify(t.owner, "Your request was reviewed.")
                elif action == "program" and r == "Receptionist":
                    check(1 <= int(d["levels"]) <= 30)
                    programs.create(
                        campus=campus,
                        department=required(d, "department"),
                        name=required(d, "name"),
                        levels=d["levels"],
                        kind=d["kind"],
                    )
                elif action == "archive" and r == "Receptionist":
                    x = find(programs, pk=d["id"])
                    x.active = not x.active
                    x.save()
                elif action == "register" and r == "Administrator":
                    Institution.objects.create(
                        name=required(d, "name"), university=d.get("university", "")
                    )
                else:
                    raise PermissionDenied
                Activity.objects.create(person=p, action=action)
                return Response({"ok": True})
        except (
            TypeError,
            ValueError,
            ValidationError,
            KeyError,
            IntegrityError,
            AttributeError,
        ):
            return Response(
                {"error": "Check dates, schedule conflicts and required fields."},
                status=400,
            )
    data = dict(
        role=r,
        campus=str(campus),
        step=new,
        results=[
            dict(
                id=x.pk,
                label=f"{x.enrollment.student} · {x.course.name} · {x.exam} · {x.internal + x.external + x.practical}/100",
            )
            for x in marks
        ],
    )
    if r == "Receptionist":
        data["programs"] = [(x.pk, x.name, x.active) for x in programs]
    if r == "Chief":
        data["coordinators"] = [
            str(x) for x in Profile.objects.filter(role="Coordinator", campus=campus)
        ]
        data["tickets"] = list(
            tickets.filter(status="Pending").values(
                "id", "kind", "message", "start", "end"
            )
        )
        data["activity"] = list(
            Activity.objects.filter(
                person__campus=campus, person__role="Coordinator"
            ).values("created", "action")
        )
    if r == "University":
        data["activity"] = list(
            Activity.objects.filter(
                person__campus__university=campus.name, person__role="Chief"
            ).values("person__campus__name", "created", "action")
        )
    if r == "Administrator":
        data["institutions"] = list(Institution.objects.values_list("name", flat=True))
    return Response(data)
