"""Campus IT controls and technical conversations across portal roles."""

from urllib.parse import parse_qs, urlsplit

import pytest
from django.core import mail
from django.test import Client

from .models import (
    Activity, Alert, Enrollment, Profile, Result, SupportBackup, SupportCase,
    Ticket, User,
)
from .test_student import student

pytestmark = pytest.mark.django_db
OFFICE = "/api/office/"
SUPPORT = "/api/support/"
NEW = dict(name="Asha Shah", username="asha_it_test", number="IT-900",
           email="asha@example.test", role="Teacher")


def person(name):
    return User.objects.get(username=name).profile


def login(name):
    c = Client()
    c.force_login(person(name).user)
    return c


@pytest.fixture
def it(student):
    return login("it")


def post(c, action, status=200, url=OFFICE, **fields):
    r = c.post(url, dict(action=action, **fields))
    assert r.status_code == status, (r.status_code, r.content[:500])
    return r.json() if status == 200 else None


def ticket(c, subject="Cannot open classroom"):
    return post(c, "open", url=SUPPORT, subject=subject, category="Portal",
                message="Please check my account.")["id"]


def link_payload(message):
    query = parse_qs(urlsplit(message.body.strip().splitlines()[-1]).query)
    password = "New-test-pass-21892!"
    return dict(action="reset", uid=query["uid"][0], token=query["token"][0],
                new_password1=password, new_password2=password)


def test_it_directory_has_no_private_records(it):
    Ticket.objects.create(owner=person("ram"), kind="Complaint", message="Private student complaint")
    Activity.objects.create(person=person("coord"), action="Private assessment")
    data = it.get(OFFICE).json()
    assert data["role"] == "IT"
    assert {a["username"] for a in data["accounts"]} == {
        "teacher", "math", "ram", "hari", "sandip", "sita"
    }
    assert not data["cases"] and not data["results"]
    for secret in ("Anita Shah", "coord@", "Private assessment", "rita@",
                   "Private student complaint", "internal", "password", "emergency"):
        assert secret not in str(data)
    for url in ["/api/coordinator/", "/api/coordinator/reports/",
                "/api/student/dashboard/", "/api/teacher/dashboard/", SUPPORT]:
        assert it.get(url).status_code == 403
    assert it.get(f"/api/files/photo/{person('coord').pk}/").status_code == 404
    for op in ("program", "respond", "verify", "admit", "edit_student", "promote"):
        post(it, op, 403)


@pytest.mark.parametrize("name", ["coord","chief","desk","admin","it","university","rita"])
def test_protected_targets(it, name):
    p = person(name)
    for action in ("deactivate", "reset", "revoke", "rename"):
        post(it, action, 404, id=p.pk, version=0)
    p.user.refresh_from_db()
    assert p.user.is_active and not mail.outbox


def test_reject_staff_with_student_profile_and_non_it_calls(it):
    u = person("ram").user
    u.is_staff = True
    u.save()
    post(it, "reset", 404, id=u.profile.pk, version=0)
    assert "ram@" not in str(it.get(OFFICE).json()["accounts"])
    for name in ("chief","coord","desk","admin","ram","teacher","university"):
        post(login(name), "create_account", 403, **NEW)
    assert Client().get(OFFICE).status_code == 403
    secure = Client(enforce_csrf_checks=True)
    secure.force_login(person("it").user)
    post(secure, "create_account", 403, **NEW)


@pytest.mark.parametrize("role", ["Student", "Teacher"])
def test_account_setup_is_private_and_does_not_enroll(it,role):
    result = post(it, "create_account", **(NEW | dict(role=role)))
    p = person(NEW["username"])
    assert p.role == role and p.campus == person("it").campus
    assert not p.user.is_staff and not p.user.is_superuser
    assert not Enrollment.objects.filter(student=p).exists()
    assert len(mail.outbox) == 1 and mail.outbox[0].to == [p.user.email]
    payload = link_payload(mail.outbox[0])
    assert payload["token"] not in str(result) + str(it.get(OFFICE).json())
    c = Client()
    assert c.post("/api/auth/", payload).status_code == 200
    assert c.post("/api/auth/", payload).status_code == 400
    assert c.post("/api/auth/", dict(id=p.number, password=payload["new_password1"])).status_code == 200
    assert c.get(f"/api/{role.lower()}/dashboard/").status_code == 200


def test_invite_failure_and_role_injection_rollback(it,monkeypatch):
    for role in ["IT","Administrator","Coordinator","Chief","Receptionist"]:
        post(it, "create_account", 403, **(NEW | dict(role=role)))
    for changes in (dict(is_staff="1"),dict(number="teacher"),dict(password="test"),
                    dict(campus=person("rita").campus_id),dict(email="RAM@example.test")):
        post(it, "create_account", 400, **(NEW | changes))
    monkeypatch.setattr("academics.it.send_mail", lambda *args: 0)
    post(it, "create_account", 400, **NEW)
    assert not User.objects.filter(username=NEW["username"]).exists()
    assert not Activity.objects.filter(person=person("it"),action__startswith="Created").exists()


def test_reset_delivery_rate_limit_replay_and_session(it,student):
    c, p = student
    args = dict(id=p.pk,version=0)
    post(it, "reset", 400, **args, email="other@example.test")
    post(it, "reset", 400, **args, password="chosen by staff")
    before = p.user.password
    post(it, "reset", **args)
    post(it, "reset", 400, **args)
    p.user.refresh_from_db()
    assert p.user.password == before and len(mail.outbox) == 1
    assert mail.outbox[0].to == [p.user.email]
    payload = link_payload(mail.outbox[0])
    assert payload["token"] not in str(it.get(OFFICE).json())
    assert Client().post("/api/auth/", payload).status_code == 200
    assert Client().post("/api/auth/", payload).status_code == 400
    assert c.get("/api/student/dashboard/").status_code == 403


def test_account_lifecycle_and_stale_versions(it,student):
    c,p = student
    old = p.enrollment_set.get().pk
    post(it, "rename", 400, id=p.pk, version=0, username="teacher")
    post(it, "rename", id=p.pk, version=0, username="ram.renamed")
    assert c.get("/api/student/dashboard/").status_code == 403
    p.refresh_from_db()
    assert p.user.username == "ram.renamed"
    post(it, "deactivate", 400, id=p.pk, version=0)
    p.user.set_password("Current-password91!")
    p.user.save()
    auth = dict(id=p.number, password="Current-password91!")
    assert c.post("/api/auth/", auth).status_code == 200
    post(it,"deactivate",id=p.pk,version=1)
    post(it,"reset",400,id=p.pk,version=2)
    assert Client().post("/api/auth/",auth).status_code == 403
    post(it,"activate",id=p.pk,version=2)
    assert c.get("/api/student/dashboard/").status_code == 403
    assert c.post("/api/auth/",auth).status_code == 200
    post(it,"revoke",id=p.pk,version=3)
    assert c.get("/api/student/dashboard/").status_code == 403
    assert p.enrollment_set.get().pk == old and p.role == "Student"
    assert Activity.objects.filter(person=person("it")).count() == 4


def test_conversation_workflow_scopes_and_reopen(it,student):
    c, p = student
    key = ticket(c)
    assert not login("hari").get(SUPPORT).json()["cases"]
    assert login("coord").get(SUPPORT).status_code == 403
    assert "Cannot open classroom" not in str(login("chief").get(OFFICE).json())
    post(login("hari"),"follow_up",404, url=SUPPORT,id=key,revision=1,message="wrong")
    post(it,"claim",id=key,revision=1,priority="Urgent")
    post(it,"reply",400,id=key,revision=1,priority="Urgent",message="stale")
    post(it,"reply",id=key,revision=2,priority="Urgent",message="Try signing in again.")
    post(it,"resolve",400,id=key,revision=3,priority="Normal",message=" ")
    post(it,"resolve",id=key,revision=3,priority="Normal",message="Fixed.")
    row = c.get(SUPPORT).json()["cases"][0]
    assert row["status"]=="Resolved" and len(row["thread"])==3
    assert row["thread"][-1]["staff"] and row["thread"][-1]["text"]=="Fixed."
    assert "assigned" not in row
    assert Alert.objects.filter(owner=p, message__contains="Resolved").exists()
    post(c,"reopen",url=SUPPORT,id=key,revision=4,message="Still happening.")
    item=it.get(OFFICE).json()["cases"][0]
    assert item["status"]=="Open" and item["mine"] and item["revision"]==5


def test_requester_roles_and_campus_boundary(it):
    ticket(login("desk"),"Scanner issue")
    ticket(login("teacher"),"Wifi issue")
    other = ticket(login("rita"),"School account issue")
    post(it,"claim",404,id=other,revision=1,priority="High")
    assert {x["subject"] for x in it.get(OFFICE).json()["cases"]} == {"Scanner issue","Wifi issue"}
    post(login("teacher"),"open",400,url=SUPPORT,subject="New",category="Complaint",message="Invalid")
    post(login("ram"),"claim",403,url=SUPPORT,id=other)
    post(login("desk"),"follow_up",url=SUPPORT,id=SupportCase.objects.get(owner=person("desk")).pk,
         revision=1,message="Still waiting")


def test_technical_backup_restores_only_missing_local_cases(it):
    first = ticket(login("teacher"), "Local problem")
    other = ticket(login("rita"), "Elsewhere")
    keep = ticket(login("ram"), "Another problem")
    post(it,"backup")
    backup = SupportBackup.objects.get()
    assert backup.count == 2
    post(it,"claim",id=keep,revision=1,priority="High")
    SupportCase.objects.filter(pk__in=[first,other]).delete()
    post(it,"restore",id=backup.pk)
    assert SupportCase.objects.get(pk=first).subject=="Local problem"
    assert SupportCase.objects.get(pk=keep).priority=="High"
    assert not SupportCase.objects.filter(pk=other).exists()
    post(it,"restore",id=backup.pk)
    assert SupportCase.objects.count()==2
    with backup.file.open("wb") as f:
        f.write(b"changed")
    post(it,"restore",400,id=backup.pk)
    backup.campus=person("rita").campus
    backup.save()
    post(it,"restore",404,id=backup.pk)


def test_it_notices_and_result_handoff(it):
    post(it,"notice",400,to="Chief",message="Not allowed")
    post(it,"notice",to="All",message="Planned maintenance")
    assert Alert.objects.filter(message="Planned maintenance").count()==6
    assert not Alert.objects.filter(owner=person("rita"),message="Planned maintenance").exists()
    e=person("ram").enrollment_set.get()
    r=Result.objects.create(enrollment=e, course=e.section.course_set.first(),
                            exam="IT release", internal=14, external=66)
    post(it,"advance",404,id=r.pk)
    for name in ["coord","chief"]:
        post(login(name),"advance",id=r.pk)
    data=it.get(OFFICE).json()["results"]
    assert [row["id"] for row in data]==[r.pk]
    assert not {"external","internal","practical","total"} & data[0].keys()
    post(it,"advance",400,id=r.pk,external=90)
    post(it,"advance",id=r.pk)
    post(login("desk"),"advance",404,id=r.pk)
    r.refresh_from_db()
    assert r.external==66 and r.state=="Published"
    assert Alert.objects.filter(key__endswith=f":result:{r.pk}").get().owner == e.student
    assert not it.get(OFFICE).json()["results"]
    assert "IT release" not in str(login("hari").get("/api/student/results/").json())
