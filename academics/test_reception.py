"""End-to-end checks for the campus registry, sharing the academic demo fixtures."""

from urllib.parse import parse_qs, urlsplit

import pytest
from django.test import Client

from .models import (
    Activity, Alert, Attendance, Course, Enrollment, Profile, Program,
    Registration, Result, Section, User,
)
from .test_student import student

pytestmark = pytest.mark.django_db
URL = "/api/office/"
NEW = dict(
    number="2026-ABC-42", username="aasha", name="Aasha Lama",
    email="aasha@example.test", dob="2004-09-07", phone="12345",
)


def person(username):
    return User.objects.get(username=username).profile


def group(level=1, label="A"):
    return Section.objects.get(program__name="CSIT", level=level, label=label)


@pytest.fixture
def desk(student):
    client, _ = student
    client.force_login(person("desk").user)
    return client


def post(client, action, status=200, **fields):
    response = client.post(URL, dict(action=action, **fields))
    assert response.status_code == status, (response.status_code, response.content)
    if status == 200:
        return response.json()


def test_campus_directory_and_private_data(desk):
    Activity.objects.create(person=person("coord"), action="Confidential review")
    Activity.objects.create(person=person("it"), action="Private administration")
    data = desk.get(URL).json()
    assert data["role"] == "Receptionist"
    assert {s["name"] for s in data["students"]} == {"Ram","Sita","Sandip","Hari"}
    assert len(data["programs"]) == 2
    assert len(data["sections"]) == 4
    for term in ["Anita Shah", "Confidential review", "Private administration",
                 "coordinator", "Summit School", "rita@", "tasks", "secret"]:
        assert term not in str(data)
    assert desk.get("/api/coordinator/").status_code == 403
    assert desk.get("/api/coordinator/reports/").status_code == 403
    post(desk, "respond", 403)


@pytest.mark.parametrize("uid", ["ram", "coord", "teacher", "it", "chief", "admin", "university"])
def test_only_desk_can_admit(desk,uid):
    desk.force_login(person(uid).user)
    post(desk, "admit", 403, **NEW)
    assert not User.objects.filter(username=NEW["username"]).exists()


def test_auth_and_csrf(desk):
    client = Client(enforce_csrf_checks=True)
    assert client.get(URL).status_code == 403
    client.force_login(person("desk").user)
    post(client, "admit", 403, **NEW)


def test_admit_enroll_setup_login_roster(desk):
    section = group()
    response = post(desk, "admit", **NEW, section=section.pk, roll="88",
                    role="Chief", campus=person("rita").campus_id)
    s = person("aasha")
    assert s.role == "Student" and s.campus == person("desk").campus
    assert s.number == NEW["number"] and str(s.dob) == NEW["dob"]
    assert not s.user.is_staff and not s.user.is_superuser
    assert s.enrollment_set.get().registration_set.count() == 4
    assert response["setup"] not in str(desk.get(URL).json())
    assert not Activity.objects.filter(action__contains="token=").exists()
    query = parse_qs(urlsplit(response["setup"]).query)
    new_password = "Unique-Student42!"
    payload = dict(action="reset", uid=query["uid"][0], token=query["token"][0],
                   new_password1=new_password, new_password2=new_password)
    c = Client()
    assert c.post("/api/auth/",payload).status_code == 200
    assert c.post("/api/auth/",payload).status_code == 400
    assert c.post("/api/auth/",dict(id=s.number,password=new_password)).status_code == 200
    data = c.get("/api/student/dashboard/").json()
    assert len(data["subjects"]) == 4 and data["enrollment"]["roll"] == "88"
    assert data["routine"] and not data["results"]
    c.force_login(person("teacher").user)
    groups = c.get("/api/teacher/dashboard/").json()["groups"]
    assert sum(row["name"] == NEW["name"] for g in groups for row in g["students"]) == 1


def test_deferred_enrollment_and_edit(desk):
    post(desk, "admit", **NEW)
    s = person("aasha")
    assert not s.enrollment_set.exists()
    post(desk, "edit_student", student=s.pk, name="Aasha Rai", email="other@example.test",
         phone="432", role="Teacher", address="Office road", emergency="555")
    s.refresh_from_db()
    assert str(s) == "Aasha Rai" and s.role == "Student" and s.phone == "432"
    assert s.user.email == NEW["email"]
    post(desk, "enroll", student=s.pk, section=group().pk, roll="77")
    post(desk, "enroll", 400, student=s.pk, section=group(2).pk, roll="77")
    e = s.enrollment_set.get()
    post(desk, "roll", student=s.pk, current=e.pk, section=e.section_id, roll="99")
    assert s.enrollment_set.get().roll == "99"


def test_bad_admission_rolls_back_identity(desk):
    foreign = person("rita").enrollment_set.get().section
    post(desk, "admit", 404, **NEW, section=foreign.pk, roll="100")
    post(desk, "admit", 400, **NEW, section=group().pk, roll="1")
    for change in [dict(email="bad"),dict(dob="2999-01-01"),dict(roll="77"),
                   dict(username="Ram"),dict(username=person("teacher").number),
                   dict(number="teacher"),dict(number=person("ram").number),
                   dict(email="RAM@EXAMPLE.TEST"),dict(name=" ")]:
        post(desk, "admit", 400, **(NEW | change))
    assert not User.objects.filter(username="aasha").exists()
    assert not Profile.objects.filter(number=NEW["number"]).exists()
    assert not Activity.objects.filter(person=person("desk"), action__startswith="Admitted").exists()


def test_campus_and_role_boundaries(desk):
    foreign = person("rita").enrollment_set.get()
    post(desk, "edit_student", 404, student=foreign.student_id, name="Wrong")
    post(desk, "edit_student", 404, student=person("coord").pk, name="Wrong")
    post(desk, "section", 404, program=foreign.section.program_id)
    post(desk, "status", 404, id=foreign.section.program_id, state="Archived")
    e = person("ram").enrollment_set.get()
    post(desk, "transfer", 404, current=e.pk, section=foreign.section_id,
         student=e.student_id, roll="7")
    assert person("ram").enrollment_set.get().active


def test_promote_retains_attendance_results_and_registrations(desk):
    ram = person("ram")
    old = ram.enrollment_set.get()
    marks = list(old.result_set.values_list("pk",flat=True))
    before = Attendance.objects.filter(person=ram).count()
    move = dict(student=ram.pk, current=old.pk, section=group(2).pk, roll="15")
    post(desk, "promote", **move)
    post(desk, "promote", 400, **move)
    old.refresh_from_db()
    assert not old.active and old.registration_set.count() == 4
    record = next(s for s in desk.get(URL).json()["students"] if s["id"] == ram.pk)
    assert record["previous"][0]["id"] == old.pk
    assert record["placement"]["section"] == group(2).pk
    assert list(old.result_set.values_list("pk",flat=True)) == marks
    assert ram.enrollment_set.get(active=True).registration_set.count() == 1
    assert not Course.objects.get(section=group(),code="CSIT101").roster().filter(student=ram).exists()
    assert group(2).course_set.get().roster().filter(student=ram).exists()
    desk.force_login(ram.user)
    data = desk.get("/api/student/dashboard/").json()
    assert len(data["history"]) == 2 and len(data["results"]) == 4
    assert sum(len(x["attendance"]) for x in data["history"]) == before > 0
    assert data["routine"] and {x["subject"] for x in data["routine"]} == {"Discrete Structure"}
    assert any("Promoted" in x["message"] for x in data["notifications"])


def test_reject_wrong_progression_and_transfer(desk):
    e = person("ram").enrollment_set.get()
    source = e.section
    next_section = group(2)
    skipped = Section.objects.create(program=source.program, batch=source.batch,
                                     year="2027",level=3,label="A")
    wrong_batch = Section.objects.create(program=source.program, batch="2021",
                                         year="2027",level=2,label="A")
    args = dict(student=e.student_id, current=e.pk, roll="15")
    for target in [source, skipped, wrong_batch, group(1,"B"),
                   person("sita").enrollment_set.get().section]:
        post(desk, "promote", 400, **args, section=target.pk)
    post(desk, "transfer", 400, **args, section=next_section.pk)
    post(desk, "promote", 400, **(args | dict(roll="2")), section=next_section.pk)
    assert e.student.enrollment_set.get().active
    post(desk, "transfer", **args, section=group(1,"B").pk)
    assert e.student.enrollment_set.get(active=True).section.label == "B"


def test_program_lifecycle_and_sections(desk):
    fields = dict(name="Information Systems", code="bis", department="IT", levels=4, kind="Year")
    post(desk, "program", **fields)
    pr = Program.objects.get(code="BIS")
    post(desk, "program", 400, **(fields | dict(name="Another name")))
    post(desk, "program", 400, **(fields | dict(levels=0, name="Invalid")))
    post(desk, "edit_program", id=pr.pk, **(fields | dict(department="Computing")))
    pr.refresh_from_db()
    assert pr.department == "Computing"
    entry = dict(program=pr.pk, batch="2026", year="2028", label="C", level=3)
    post(desk, "section", **entry)
    g = pr.section_set.get()
    post(desk, "section", 400, **entry)
    post(desk, "section", 400, **(entry | dict(level=5)))
    post(desk, "section", id=g.pk, **(entry | dict(label="B")))
    post(desk, "edit_program", 400, id=pr.pk, **(fields | dict(levels=2)))
    post(desk, "edit_program", 400, id=pr.pk, **(fields | dict(kind="Grade")))
    post(desk, "status", id=pr.pk, state="Inactive")
    post(desk, "admit", 404, **NEW, section=g.pk, roll="3")
    post(desk, "section", 404, **entry)
    post(desk, "status", id=pr.pk, state="Active")
    post(desk, "admit", **NEW, section=g.pk, roll="3")
    post(desk, "section", 400, id=g.pk, **entry)
    assert person("aasha").enrollment_set.get().section.label == "B"


def test_archive_preserves_existing_records(desk):
    pr = group().program
    old = person("ram").enrollment_set.get()
    post(desk, "status", id=pr.pk, state="Archived")
    pr.refresh_from_db()
    assert pr.archived and not pr.active
    post(desk, "admit", 404, **NEW, section=old.section_id, roll="4")
    assert old.result_set.count() == 4
    assert old.registration_set.count() == 4
    post(desk, "status", id=pr.pk, state="Active")
    assert not Program.objects.get(pk=pr.pk).archived


def test_results_approval_privacy_and_replay(desk):
    e = person("ram").enrollment_set.get()
    c = e.section.course_set.first()
    r = Result.objects.create(enrollment=e, course=c, internal=14, external=63)
    post(desk, "advance", 404, id=r.pk)
    assert desk.get(URL).json()["results"] == []
    for role in ["coord", "chief"]:
        desk.force_login(person(role).user)
        post(desk, "advance", id=r.pk)
    desk.force_login(person("desk").user)
    foreign = person("rita").enrollment_set.get()
    other = Result.objects.create(
        enrollment=foreign, course=foreign.section.course_set.get(),
        internal=10, external=60, state="Approved"
    )
    assert [m["id"] for m in desk.get(URL).json()["results"]] == [r.pk]
    post(desk, "advance", 404, id=other.pk)
    post(desk, "advance", 400, id=r.pk, external=80)
    post(desk, "advance", id=r.pk)
    post(desk, "advance", 404, id=r.pk)
    r.refresh_from_db()
    assert r.state == "Published" and r.external == 63
    assert desk.get(URL).json()["results"] == []
    alerts = Alert.objects.filter(key__endswith=f":result:{r.pk}")
    assert alerts.get().owner == e.student
    assert Activity.objects.filter(person=person("desk"),action__startswith="Published result").count()==1


def test_notices_are_scoped(desk):
    post(desk, "notice", 400, to="Coordinator", message="No")
    post(desk, "notice", 400, to="All", message=" ")
    result = post(desk, "notice", to="Teacher", message="Staff meeting")
    assert result["count"] == 2
    assert set(Alert.objects.filter(message="Staff meeting").values_list(
        "owner__user__username", flat=True)) == {"teacher","math"}
    post(desk, "notice", to="All", message="Welcome to campus")
    assert Alert.objects.filter(message="Welcome to campus").count() == 6
    assert not Alert.objects.filter(owner=person("rita"), message="Welcome to campus").exists()
