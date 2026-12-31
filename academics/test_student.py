from datetime import timedelta
import pytest
from django.test import Client
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone
from django.core.cache import cache
from django.contrib.auth.hashers import MD5PasswordHasher
from .models import *
from .management.commands.demo import seed
from .services import remind
from .tasks import tick

pytestmark = pytest.mark.django_db


@pytest.fixture
def student(client, settings, tmp_path):
    settings.PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
    settings.MEDIA_ROOT = tmp_path
    cache.clear()
    keys = seed()
    assert (
        client.post("/api/auth/", dict(id="ram", password=keys["ram"])).status_code
        == 200
    )
    return client, User.objects.get(username="ram").profile


root = "/api/student/"


def test_identity(student):
    c, p = student
    page = c.get(root + "dashboard/").json()
    assert (
        page["profile"]["name"] == "Ram" and page["coordinator"]["name"] == "Anita Shah"
    )
    assert all(
        "Section A" in s["group"] and "Semester 1" in s["group"]
        for s in page["routine"]
    )
    assert c.get("/api/teacher/dashboard/").status_code == 403
    assert c.get("/api/export/routine.ics").content.startswith(b"BEGIN")
    for name in ["attendance", "routine", "results"]:
        assert b"".join(
            c.get("/api/export/" + name + ".pdf").streaming_content
        ).startswith(b"%PDF")
    for who, label in [
        ("hari", "Section B"),
        ("sandip", "Semester 2"),
        ("sita", "BBA"),
        ("rita", "Grade"),
    ]:
        c.force_login(User.objects.get(username=who))
        data = c.get(root + "dashboard/").json()
        assert data["routine"] and all(label in s["group"] for s in data["routine"])
        assert not data["results"] and not data["assignments"]
    assert (
        c.post(
            root + f"assignments/{Work.objects.first().pk}/submit/", {"answer": "x"}
        ).status_code
        == 404
    )


def test_submission(student):
    c, p = student
    path = root + f"assignments/{Work.objects.first().pk}/submit/"
    assert c.post(path, {"answer": "draft", "draft": 1}).status_code == 200
    assert (
        c.post(path, {"file": SimpleUploadedFile("answer.txt", b"UCMS")}).status_code
        == 200
    )
    assert c.post(path, {"answer": "again"}).status_code == 400
    f = Submission.objects.first()
    link = f"/api/files/submission/{f.pk}/"
    assert b"".join(c.get(link).streaming_content) == b"UCMS"
    c.force_login(User.objects.get(username="hari"))
    assert c.get(link).status_code == 404


def test_alerts(student):
    c, p = student
    s = Session.objects.filter(course__students__student=p).first()
    s.start = timezone.now() + timedelta(minutes=12)
    s.end = s.start + timedelta(hours=1)
    s.save()
    remind(p)
    remind(p)

    def current():
        return Alert.objects.filter(
            owner=p, session=s, obsolete=False, key__contains=":due:"
        )

    assert current().count() == 1
    s.start += timedelta(days=1)
    s.end += timedelta(days=1)
    s.save()
    assert not current().exists()
    s.start = timezone.now() + timedelta(minutes=4)
    s.save()
    remind(p)
    assert current().count() == 1
    s.cancelled = True
    s.save()
    tick()
    assert not current().exists()
    assert c.post(root + "notifications/read-all/").status_code == 200
    assert not p.alert_set.filter(read=False).exists()


def test_progress(student):
    c, p = student
    assert c.get(root + "attendance/").json()["overall"]["percent"] == 90
    e = p.enrollment_set.get()
    e.active = False
    e.save()
    s = Section.objects.get(program__name="CSIT", level=2)
    new = Enrollment.objects.create(student=p, section=s, roll="1")
    Registration.objects.create(course=s.course_set.first(), enrollment=new)
    data = c.get(root + "dashboard/").json()
    assert (
        len(data["history"]) == 2
        and len(data["results"]) == 4
        and data["routine"][0]["subject"] == "Discrete Structure"
    )
    assert not data["assignments"]


def test_profile_and_requests(student):
    c, p = student
    assert (
        c.patch(
            root + "profile/",
            {"phone": "123", "role": "Teacher"},
            content_type="application/json",
        ).status_code
        == 200
    )
    p.refresh_from_db()
    assert p.phone == "123" and p.role == "Student"
    assert (
        c.post(
            root + "leave/", dict(start="2027-01-01", end="2027-01-02", message="Leave")
        ).status_code
        == 200
    )
    assert c.post(root + "complaints/", dict(message="Private")).status_code == 200
    assert (
        c.post(
            root + "attendance/corrections/",
            dict(id=Attendance.objects.filter(person=p).first().pk, message="Review"),
        ).status_code
        == 200
    )
    assert (
        c.post(
            root + "results/corrections/",
            dict(
                id=Result.objects.filter(enrollment__student=p).first().pk,
                message="Review",
            ),
        ).status_code
        == 200
    )
    assert (
        c.post(
            root + "profile/", {"file": SimpleUploadedFile("x.html", b"bad")}
        ).status_code
        == 400
    )
    secure = Client(enforce_csrf_checks=True)
    secure.force_login(p.user)
    assert secure.post(root + "profile/", dict(phone="0")).status_code == 403


def test_deadline_and_private_results(student):
    client, p = student
    r = Result.objects.first()
    r.state = "Submitted"
    r.save()
    assert len(client.get(root + "results/").json()) == 3
    w = Work.objects.first()
    w.due = timezone.now() + timedelta(hours=6)
    w.save()
    remind(p)
    remind(p)
    assert (
        p.alert_set.filter(obsolete=False, key__contains=f":work:{w.pk}:").count() == 1
    )
    w.due = timezone.now() - timedelta(minutes=1)
    w.save()
    assert (
        client.post(
            root + f"assignments/{w.pk}/submit/", dict(answer="late")
        ).status_code
        == 400
    )


def test_password_recovery(student):
    from django.core import mail
    from urllib.parse import urlparse, parse_qs

    client, p = student
    client.post("/api/auth/", dict(action="logout"))
    client.post("/api/auth/", dict(action="forgot", email=p.user.email))
    q = parse_qs(urlparse(mail.outbox[-1].body.strip().splitlines()[-1]).query)
    pwd = "Test-new-password92817"
    assert (
        client.post(
            "/api/auth/",
            dict(
                action="reset",
                uid=q["uid"][0],
                token=q["token"][0],
                new_password1=pwd,
                new_password2=pwd,
            ),
        ).status_code
        == 200
    )
    assert (
        client.post("/api/auth/", dict(id=p.user.email, password=pwd)).status_code
        == 200
    )
    p.user.is_active = False
    p.user.save()
    assert client.get(root + "dashboard/").status_code == 403


def test_delivery(student, settings):
    from django.core import mail
    from .services import notify

    c, p = student
    p.email_alerts = True
    p.save()
    a = notify(p, "Private update", "email-test")
    tick()
    tick()
    assert Delivery.objects.get(alert=a).sent
    assert len([m for m in mail.outbox if m.to == [p.user.email]]) >= 1
    assert all("Private update" not in m.body for m in mail.outbox)
    assert Delivery.objects.get(alert=a).attempts == 1
