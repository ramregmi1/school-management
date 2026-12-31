"""Private, campus-scoped technical support. Academic requests use Ticket."""

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.shortcuts import get_object_or_404 as find
from django.utils import timezone
from rest_framework.decorators import api_view
from rest_framework.response import Response

from .models import Activity, Institution, Profile, SupportCase
from .office_services import field, positive
from .services import notify
from .views import check

REQUESTERS = ("Student", "Teacher", "Receptionist")


def queue(p):
    cases = SupportCase.objects.filter(
        campus=p.campus, owner__campus=p.campus, owner__role__in=REQUESTERS
    )
    if p.role == "IT":
        return cases
    if p.role in REQUESTERS:
        return cases.filter(owner=p)
    raise PermissionDenied


def conversations(p):
    rows = []
    for case in queue(p).select_related("owner__user", "assigned__user"):
        item = dict(
            id=case.pk, subject=case.subject, category=case.category,
            status=case.status, priority=case.priority, revision=case.revision,
            created=case.created, updated=case.updated, thread=case.thread,
        )
        if p.role == "IT":
            agent = case.assigned
            item.update(
                requester=str(case.owner), number=case.owner.number,
                role=case.owner.role, mine=case.assigned_id == p.pk,
                assigned=str(agent) if agent and agent.role == "IT"
                and agent.campus_id == p.campus_id else None,
            )
        rows.append(item)
    return rows


def message(d, staff=False):
    return dict(
        staff=staff, text=field(d, "message", limit=3000),
        at=timezone.now().isoformat(),
    )


def existing(p, d):
    case = find(queue(p).select_for_update(), pk=positive(d, "id"))
    check(case.revision == positive(d, "revision"),
          "This conversation has changed. Refresh it before replying.")
    return case


def save(case):
    case.updated = timezone.now()
    case.revision += 1
    case.full_clean()
    case.save()


def respond(p, d):
    if p.role != "IT":
        raise PermissionDenied
    case = existing(p, d)
    check(case.status != "Resolved", "This ticket is already resolved.")
    case.assigned = p
    priority = field(d, "priority")
    check(priority in ("Normal", "High", "Urgent"), "Choose a valid priority.")
    case.priority = priority
    action = d["action"]
    if action == "claim":
        case.status = "Working"
        summary = "Assigned"
    elif action in ("reply", "resolve"):
        case.thread.append(message(d, staff=True))
        case.status = "Resolved" if action == "resolve" else "Working"
        summary = "Resolved" if action == "resolve" else "Replied to"
    else:
        raise PermissionDenied
    save(case)
    notify(case.owner, f"IT support #{case.pk} · {case.status} · {case.subject}")
    return f"{summary} support ticket #{case.pk} · {priority} priority"


@api_view(["GET", "POST"])
def support(request):
    p = find(Profile, user=request.user)
    if p.role not in REQUESTERS:
        raise PermissionDenied
    if request.method == "GET":
        return Response({"cases": conversations(p)})
    d = request.data
    try:
        with transaction.atomic():
            Institution.objects.select_for_update().get(pk=p.campus_id)
            check(isinstance(d, dict), "Send one action at a time.")
            action = d.get("action")
            if action == "open":
                case = SupportCase(
                    campus=p.campus, owner=p, subject=field(d, "subject"),
                    category=field(d, "category"), thread=[message(d)],
                )
                case.full_clean()
                case.save()
            elif action in ("follow_up", "reopen"):
                case = existing(p, d)
                check((case.status == "Resolved") == (action == "reopen"),
                      "Check the ticket status before continuing.")
                case.status = "Open"
                case.thread.append(message(d))
                save(case)
            else:
                raise PermissionDenied
            Activity.objects.create(person=p, action=f"Support {action} #{case.pk}")
            return Response({"ok": True, "id": case.pk})
    except ValidationError:
        return Response({"error": "Check the ticket category and description."}, status=400)
    except ValueError as error:
        return Response({"error": str(error)}, status=400)
