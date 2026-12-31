"""IT operations are limited to technical identities and approved handoffs."""

from smtplib import SMTPException

from django.conf import settings
from django.contrib.auth.tokens import default_token_generator
from django.core.cache import cache
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.mail import send_mail
from django.core.validators import validate_email
from django.db import IntegrityError, transaction
from django.db.models import F, Q
from django.shortcuts import get_object_or_404 as find
from django.utils import timezone
from django.utils.http import urlsafe_base64_encode
from rest_framework.response import Response

from .models import Activity, Institution, Profile, SupportBackup, User
from .office_services import announce, field, new_login, positive, publish, publishable
from .support import conversations, respond
from .support_backups import create_backup, recover
from .views import check

MANAGED = ("Student", "Teacher")


def accounts(p):
    return Profile.objects.filter(
        campus=p.campus, role__in=MANAGED, user__is_staff=False, user__is_superuser=False,
    ).select_related("user")


def dashboard(p):
    results = publishable(p).select_related("enrollment__student__user", "course")
    return dict(
        role="IT", name=str(p), campus=str(p.campus), checked=timezone.now(),
        local_mail=settings.EMAIL_BACKEND.endswith("filebased.EmailBackend"),
        accounts=[
            dict(id=a.pk, name=str(a), role=a.role, number=a.number,
                 username=a.user.username, email=a.user.email, active=a.user.is_active,
                 login=a.user.last_login, version=a.session_version)
            for a in accounts(p).order_by("-pk")
        ],
        cases=conversations(p),
        results=[
            dict(id=r.pk, student=str(r.enrollment.student),
                 number=r.enrollment.student.number, exam=r.exam,
                 subject=r.course.name, code=r.course.code)
            for r in results.order_by("exam", "course__code", "pk")
        ],
        activity=list(Activity.objects.filter(person=p).exclude(action="Sign in")
                      .order_by("-pk").values("id", "action", "created")[:50]),
        backups=list(SupportBackup.objects.filter(campus=p.campus).order_by("-pk")
                     .values("id", "created", "count")),
    )


def send_access(request, user, setup=False):
    check(user.is_active and user.email, "An active account with an email is required.")
    validate_email(user.email)
    check(User.objects.filter(email__iexact=user.email).count() == 1,
          "The registered email is shared. Ask the administrator to verify it.")
    uid = urlsafe_base64_encode(str(user.pk).encode())
    token = default_token_generator.make_token(user)
    link = request.build_absolute_uri(f"/?uid={uid}&token={token}")
    title = "Set your UCMS password" if setup else "UCMS password reset"
    body = (f"Username: {user.username}\n{title} within 30 minutes. "
            "Keep this link private. If you did not request access, contact your campus.\n"
            f"{link}")
    # Send only to the stored recovery address. Neither response nor audit contains a token.
    try:
        sent = send_mail(title, body, None, [user.email])
    except (OSError, SMTPException):
        sent = 0
    check(sent == 1, "Email could not be sent. Check mail service settings and retry.")


def create_account(request, p, d):
    check(set(d) <= {"action", "name", "username", "role", "email", "number"},
          "Only login details may be provided.")
    if d.get("role") not in MANAGED:
        raise PermissionDenied
    user, number = new_login(d)
    user.first_name = field(d, "name")
    user.full_clean()
    user.save()
    account = Profile(user=user, campus=p.campus, number=number, role=d["role"])
    account.full_clean()
    account.save()
    send_access(request, user, setup=True)
    return f"Created {account.role.lower()} login · {account.number}"


def manage(request, p, d):
    action = d["action"]
    allowed = {"action", "id", "version"}
    if action == "rename":
        allowed.add("username")
    check(set(d) <= allowed, "This operation cannot change other account fields.")
    account = find(accounts(p).select_for_update(), pk=positive(d, "id"))
    user = account.user
    check(str(d.get("version")) == str(account.session_version),
          "This account has changed. Refresh the directory.")
    if action == "reset":
        check(user.is_active, "Activate this account before requesting a reset.")
        key = f"it-reset:{user.pk}"
        check(cache.add(key, True, 60), "Wait a minute before resending a password reset.")
        try:
            send_access(request, user)
        except (ValidationError, ValueError):
            cache.delete(key)
            raise
        return f"Sent password reset · {account.number}"
    if action == "rename":
        username = User.normalize_username(field(d, "username"))
        check("@" not in username and username != user.username,
              "Choose a different username without @.")
        conflict = User.objects.exclude(pk=user.pk).filter(
            Q(username__iexact=username) | Q(profile__number__iexact=username)
        )
        check(not conflict.exists(), "Choose another username.")
        user.username = username
        user.full_clean()
        user.save(update_fields=["username"])
        label = "Changed username"
    elif action in ("activate", "deactivate"):
        active = action == "activate"
        check(user.is_active != active, "This account already has the requested status.")
        user.is_active = active
        user.save(update_fields=["is_active"])
        label = "Activated account" if active else "Deactivated account"
    elif action == "revoke":
        check(user.is_active, "This account is already disabled.")
        label = "Ended sessions"
    else:
        raise PermissionDenied
    Profile.objects.filter(pk=account.pk).update(session_version=F("session_version") + 1)
    return f"{label} · {account.number}"


def execute(request, p, d):
    Institution.objects.select_for_update().get(pk=p.campus_id)
    action = d["action"]
    if action == "create_account":
        summary = create_account(request, p, d)
    elif action in ("rename", "activate", "deactivate", "revoke", "reset"):
        summary = manage(request, p, d)
    elif action in ("claim", "reply", "resolve"):
        summary = respond(p, d)
    elif action == "notice":
        summary, count = announce(p, d)
        Activity.objects.create(person=p, action=summary)
        return f"Notice sent to {count} recipients."
    elif action == "advance":
        summary = publish(p, d)
    elif action == "backup":
        summary = create_backup(p)
    elif action == "restore":
        summary = recover(p, d)
    else:
        raise PermissionDenied
    Activity.objects.create(person=p, action=summary)
    return summary


def it_office(request, p):
    if p.role != "IT":
        raise PermissionDenied
    if request.method == "GET":
        return Response(dashboard(p))
    try:
        with transaction.atomic():
            check(isinstance(request.data, dict), "Send one action at a time.")
            summary = execute(request, p, request.data)
            return Response({"ok": True, "message": summary})
    except ValidationError as error:
        return Response({"error": " ".join(error.messages)}, status=400)
    except ValueError as error:
        return Response({"error": str(error)}, status=400)
    except (IntegrityError, KeyError, TypeError):
        return Response({"error": "Check for missing or duplicate values."}, status=400)
    except OSError:
        return Response({"error": "Storage unavailable. Check the private files directory."},
                        status=503)
