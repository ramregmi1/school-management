"""Back up only the technical conversations the current campus may manage."""

from uuid import uuid4

from django.core import signing
from django.core.files.base import ContentFile
from django.shortcuts import get_object_or_404 as find
from django.utils.dateparse import parse_datetime

from .models import Profile, SupportBackup, SupportCase
from .office_services import positive
from .support import REQUESTERS, queue
from .views import check

SALT = "ucms.support.v1"


def create_backup(p):
    rows = list(queue(p).values(
        "id", "owner_id", "assigned_id", "subject", "category", "priority",
        "status", "thread", "created", "updated", "revision"
    ))
    check(rows, "There are no support tickets to back up.")
    for row in rows:
        for key in ("created", "updated"):
            row[key] = row[key].isoformat()
    data = signing.dumps({"campus": p.campus_id, "cases": rows}, salt=SALT, compress=True)
    backup = SupportBackup(campus=p.campus, count=len(rows))
    backup.file.save(f"{uuid4().hex}.ucms", ContentFile(data.encode()))
    return f"Created support backup #{backup.pk} · {backup.count} tickets"


def recover(p, d):
    backup = find(SupportBackup, campus=p.campus, pk=positive(d, "id"))
    try:
        with backup.file.open("rb") as stream:
            data = signing.loads(stream.read().decode(), salt=SALT)
    except (signing.BadSignature, OSError, UnicodeError):
        raise ValueError("The backup is unavailable or failed validation.") from None
    check(data["campus"] == p.campus_id, "This backup belongs to a different campus.")
    allowed = Profile.objects.filter(campus=p.campus, role__in=REQUESTERS)
    owners = set(allowed.values_list("pk", flat=True))
    agents = set(Profile.objects.filter(
        campus=p.campus, role="IT", user__is_active=True
    ).values_list("pk", flat=True))
    count = 0
    for row in data["cases"]:
        # Never replace a live conversation or reassign a former user's records.
        if row["owner_id"] not in owners or SupportCase.objects.filter(pk=row["id"]).exists():
            continue
        if row["assigned_id"] not in agents:
            row["assigned_id"] = None
        for key in ("created", "updated"):
            row[key] = parse_datetime(row[key])
        case = SupportCase(campus=p.campus, **row)
        case.full_clean()
        case.save(force_insert=True)
        count += 1
    return f"Restored {count} missing tickets from backup #{backup.pk}"
