import os, json, logging
from django.db import transaction
from django.core.mail import send_mail
from django.utils import timezone
from celery import shared_task
from .models import Profile, Delivery
from .services import remind, courses, timetable


@shared_task
def tick():
    for p in Profile.objects.filter(
        role__in=["Student", "Teacher"], user__is_active=True
    ).iterator():
        remind(p)
    for pk in Delivery.objects.filter(
        sent=False, attempts__lt=3, alert__obsolete=False
    ).values_list("pk", flat=True)[:100]:
        with transaction.atomic():
            d = Delivery.objects.select_for_update().get(pk=pk)
            a = d.alert
            p = a.owner
            if d.sent or a.obsolete or not p.user.is_active:
                continue
            if a.session and (
                a.key.split(":")[1] == "due"
                and a.session.start <= timezone.now()
                or not timetable(p, courses(p)).filter(pk=a.session_id).exists()
            ):
                d.attempts = 3
                d.save()
                continue
            d.attempts += 1
            try:
                msg = "You have an update in your UCMS inbox."
                if d.channel == "email" and p.email_alerts:
                    send_mail("Campus update", msg, None, [p.user.email])
                elif d.channel == "push" and p.push:
                    from pywebpush import webpush

                    webpush(
                        subscription_info=p.push,
                        data=json.dumps({"message": msg}),
                        vapid_private_key=os.environ["VAPID_PRIVATE"],
                        vapid_claims={"sub": os.environ["VAPID_CONTACT"]},
                        timeout=6,
                    )
                else:
                    d.attempts = 3
                d.sent = d.attempts <= 3 and (
                    (d.channel == "email" and bool(p.email_alerts))
                    or (d.channel == "push" and bool(p.push))
                )
            except Exception:
                logging.warning("Delivery %s failed", pk)
            d.save()
