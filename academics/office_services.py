"""Shared input checks and handoffs for reception and campus IT."""

import secrets
from django.core.validators import validate_email
from django.db.models import F, Q
from django.shortcuts import get_object_or_404 as find

from .models import Profile, Result, User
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


def publishable(p):
    return Result.objects.filter(
        state="Approved", enrollment__student__campus=p.campus,
        enrollment__student__role="Student",
        course__section__program__campus=p.campus,
        course__section_id=F("enrollment__section_id"),
        course__students=F("enrollment_id"),
    )


def new_login(d):
    username = User.normalize_username(field(d, "username"))
    number = field(d, "number")
    email = field(d, "email", limit=254).lower()
    validate_email(email)
    check("@" not in username + number, "Use a username and account ID without @.")
    # Login accepts a username, student ID or email. Never shadow another login.
    conflict = User.objects.filter(
        Q(username__iexact=username) | Q(username__iexact=number)
        | Q(profile__number__iexact=number) | Q(profile__number__iexact=username)
        | Q(email__iexact=email)
    )
    check(not conflict.exists(), "Choose a different username, account ID or email.")
    user = User(username=username, email=email)
    user.set_password(secrets.token_urlsafe(32))
    return user, number


def publish(p, d):
    check(set(d) <= {"action", "id"}, "Publication cannot change marks.")
    result = find(publishable(p).select_for_update(), pk=positive(d, "id"))
    result.state = "Published"
    result.save(update_fields=["state"])
    summary = (f"Published result #{result.pk} · {result.enrollment.student} · "
               f"{result.course.name} · {result.exam}")
    return summary


def announce(p, d):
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
    return summary, count
