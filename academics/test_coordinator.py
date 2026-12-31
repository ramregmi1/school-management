from .test_student import student
from datetime import timedelta
import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone
from .models import Alert, Course, Duty, Session, Result, Profile, Event, Ticket

pytestmark = pytest.mark.django_db
path = "/api/coordinator/"


def person(uid):
    return Profile.objects.get(user__username=uid)


def monday():
    return timezone.localdate() + timedelta(days=21 - timezone.localdate().weekday())


def course():
    return Course.objects.get(name="C Programming", section__label="A")


def plan():
    c = course()
    return dict(
        section=c.section_id,
        start=str(monday()),
        days="0,1,2,3,4",
        weeks=2,
        periods=2,
        begin="07:00",
        duration=60,
        gap=10,
        rooms="Lab 1,Lab 2",
        **{"count_" + str(c.pk): 3},
    )


@pytest.fixture
def coord(student):
    client, _ = student
    client.force_login(person("coord").user)
    return client


def post(c, action, status=200, **data):
    r = c.post(path, dict(action=action, **data))
    assert r.status_code == status, r.content[:300]
    return r.json()


def test_planning(coord):
    c = course()
    Event.objects.create(
        title="Closure", campus=c.teacher.campus, closed=True, day=monday()
    )
    Ticket.objects.create(
        owner=c.teacher,
        kind="Leave",
        start=monday() + timedelta(days=1),
        end=monday() + timedelta(days=1),
        status="Approved",
    )
    count = Session.objects.count()
    opts = plan()
    preview = post(coord, "preview", **opts)
    assert len(preview["rows"]) == 6 and Session.objects.count() == count
    assert preview["rows"][0]["start"].startswith(str(monday() + timedelta(days=2)))
    post(coord, "publish", token=preview["token"], **opts)
    assert Session.objects.count() == count + 6
    post(coord, "publish", 400, token=preview["token"], **opts)
    assert Session.objects.count() == count + 6
    assert (
        Alert.objects.filter(
            session__start__date__gte=monday(), owner=person("ram")
        ).count()
        == 6
    )
    assert not Alert.objects.filter(
        session__start__date__gte=monday(), owner=person("hari")
    ).exists()
    opts.update(days="0")
    post(coord, "preview", 400, **opts)


def test_conflicts(coord):
    c = course()
    first = dict(
        course=c.pk,
        room="Lab 1",
        kind="Lab",
        start=str(monday()) + "T07:00",
        end=str(monday()) + "T08:00",
    )
    post(coord, "single", **first)
    for other in [
        Course.objects.get(name="Digital Logic"),
        Course.objects.get(name="Discrete Structure"),
    ]:
        post(coord, "single", 400, **dict(first, course=other.pk))
    post(coord, "single", 400, **dict(first, room="Other"))
    s = Session.objects.latest("id")
    post(coord, "edit", id=s.pk, revision=0, **dict(first, room="Lab 3"))
    post(coord, "cancel", 400, id=s.pk, revision=0)
    post(coord, "cancel", id=s.pk, revision=1)
    assert Alert.objects.filter(
        owner=person("ram"), session=s, obsolete=False, message__startswith="Cancelled"
    ).exists()


def test_cross_program_conflict(coord):
    opts = plan()
    preview = post(coord, "preview", **opts)
    c = Course.objects.get(name="Business Statistics")
    t = timezone.make_aware(
        timezone.datetime.combine(monday(), timezone.datetime.min.time())
    ) + timedelta(hours=7)
    Session.objects.create(course=c, start=t, end=t + timedelta(hours=1), room="999")
    post(coord, "publish", 400, token=preview["token"], **opts)
    rows = post(coord, "preview", **opts)["rows"]
    assert rows != preview["rows"]


def test_privacy(coord):
    outside = Course.objects.get(name="Business Statistics")
    assert "Business Statistics" not in str(coord.get(path).json())
    post(coord, "assign", 404, course=outside.pk, audience="All", message="X")
    post(
        coord, "allocate", 404, course=course().pk, teacher=person("school-teacher").pk
    )
    post(
        coord,
        "notice",
        403,
        course=course().pk,
        audience=person("hari").pk,
        message="X",
    )
    assert not coord.get(path + "reports/", {"course": outside.pk}).json()["tables"][
        "Students"
    ]["rows"]
    for uid in ["desk", "teacher", "it", "ram", "chief"]:
        coord.force_login(person(uid).user)
        assert coord.get(path).status_code == 403
        assert coord.get(path + "reports/").status_code == 403


def test_transfer(coord):
    c = course()
    old = c.teacher
    new = person("math")
    s = c.session_set.order_by("start").first()
    future = c.session_set.order_by("start").last()
    conflict = Session.objects.create(
        course=Course.objects.get(name="Discrete Structure"),
        start=future.start,
        end=future.end,
        room="499",
    )
    post(coord, "allocate", 400, course=c.pk, teacher=new.pk)
    conflict.cancelled = True
    conflict.save()
    c.session_set.filter(start__lte=timezone.now(), end__gt=timezone.now()).update(
        cancelled=True
    )
    post(coord, "allocate", course=c.pk, teacher=new.pk)
    s.refresh_from_db()
    future.refresh_from_db()
    assert s.instructor == old and future.instructor == new
    for t, expected in [(old, False), (new, True)]:
        coord.force_login(t.user)
        assert (
            c.pk
            in [g["id"] for g in coord.get("/api/teacher/dashboard/").json()["groups"]]
        ) == expected


def test_register(coord):
    s = course().session_set.order_by("start").first()
    a = person("ram")
    b = person("teacher")
    fields = {
        "mark_" + str(a.pk): "Late",
        "was_" + str(a.pk): "Present",
        "mark_" + str(b.pk): "Absent",
    }
    post(
        coord,
        "roll",
        403,
        id=s.pk,
        **fields,
        **{"mark_" + str(person("hari").pk): "Present"},
    )
    assert not s.attendance_set.filter(person=b).exists()
    post(coord, "roll", id=s.pk, **fields)
    assert s.attendance_set.get(person=a).state == "Late"
    assert s.attendance_set.get(person=b).state == "Absent"
    post(coord, "roll", 400, id=s.pk, **fields)
    post(coord, "roll", 404, id=course().session_set.latest("start").pk, **fields)
    stats = coord.get(path + "reports/", {"course": course().pk}).json()["tables"]
    assert (
        stats["Students"]["rows"][0][-2] == 80 and stats["Teachers"]["rows"][0][-2] == 0
    )
    assert stats["Performance"]["rows"][0][-3] == 83
    assert stats["Teachers"]["rows"][0][-1] == "Low"


def test_group_tasks(coord):
    a = person("ram")
    b = person("teacher")
    post(
        coord,
        "assign",
        course=course().pk,
        audience="All",
        message="Handout",
        priority="High",
        due=str(monday()) + "T12:00",
        file=SimpleUploadedFile("note.txt", b"notes"),
    )
    tasks = Duty.objects.filter(text="Handout")
    assert set(tasks.values_list("owner_id", flat=True)) == {a.pk, b.pk}
    t = tasks.get(owner=a)
    link = f"/api/files/duty/{t.pk}/"
    coord.force_login(person("sandip").user)
    assert coord.get(link).status_code == 404
    coord.force_login(a.user)
    assert b"".join(coord.get(link).streaming_content) == b"notes"
    for decision in ("Return", "Complete"):
        coord.force_login(a.user)
        assert (
            coord.post("/api/student/duty/", dict(id=t.pk, reply="Done")).status_code
            == 200
        )
        coord.force_login(person("coord").user)
        post(coord, "review", decision=decision, feedback="Reviewed", id=t.pk)
    t.refresh_from_db()
    assert t.finished


def test_new_course(coord):
    post(
        coord,
        "create",
        section=course().section_id,
        title="Statistics",
        code="ST101",
        teacher=person("math").pk,
    )
    new = Course.objects.get(code="ST101")
    assert new.roster().get().student == person("ram")
    post(
        coord,
        "create",
        400,
        section=new.section_id,
        title="Statistics",
        code="ST101",
        teacher=person("math").pk,
    )


def test_cover(coord):
    c = course()
    replacement = person("math")
    args = dict(
        kind="Theory",
        course=c.pk,
        start=str(monday()) + "T11:00",
        end=str(monday()) + "T12:00",
        room="Room 8",
    )
    post(coord, "single", **args)
    session = Session.objects.latest("pk")
    post(
        coord,
        "edit",
        404,
        id=session.pk,
        revision=0,
        instructor=person("school-teacher").pk,
        **args,
    )
    post(coord, "edit", id=session.pk, revision=0, instructor=replacement.pk, **args)
    post(
        coord,
        "single",
        400,
        **dict(
            args, course=Course.objects.get(name="Discrete Structure").pk, room="Room 9"
        ),
    )
    coord.force_login(replacement.user)
    data = coord.get("/api/teacher/dashboard/").json()
    assert any(x["id"] == session.id for x in data["routine"])
    assert c.pk not in [g["id"] for g in data["groups"]]
    assert coord.post("/api/teacher/marks/", dict(course=c.pk)).status_code == 404
    coord.force_login(c.teacher.user)
    assert not any(
        x["id"] == session.id for x in coord.get("/api/teacher/routine/").json()
    )
    coord.force_login(person("ram").user)
    assert next(
        x for x in coord.get("/api/student/routine/").json() if x["id"] == session.id
    )["teacher"] == str(replacement)


def test_section_tasks_and_notices(coord):
    p = course()
    post(
        coord,
        "assign",
        course=p.pk,
        audience="SectionTeachers",
        message="Review timetable",
        priority="Urgent",
        due=str(monday()) + "T12:00",
    )
    tasks = Duty.objects.filter(text="Review timetable")
    assert tasks.count() == 2 and {x.owner for x in tasks} == {
        person("math"),
        person("teacher"),
    }
    post(coord, "notice", course=p.pk, audience="Students", message="Class only")
    assert list(
        Alert.objects.filter(message__contains="Class only").values_list(
            "owner__user__username", flat=True
        )
    ) == ["ram"]
    r = Result.objects.create(
        enrollment=p.roster().get(), course=p, internal=20, external=45, exam="New"
    )
    post(coord, "verify", id=r.pk)
    r.refresh_from_db()
    assert r.state == "Verified"
    post(coord, "verify", 404, id=r.pk)


def test_teacher_capacity_and_roster_scope(coord):
    opts = plan()
    other = Course.objects.get(name="Digital Logic")
    opts.update({f"count_{other.id}": 3, "periods": 1})
    post(coord, "preview", 400, **opts)
    opts.update(periods=2)
    proposed = post(coord, "preview", **opts)["rows"]
    assert len({x["start"] for x in proposed}) == 12
    assert len({(x["course"], x["start"][:10]) for x in proposed}) == 12
    # Removing the coordinator assignment revokes the pending preview too.
    snapshot = post(coord, "preview", **opts)
    program = other.section.program
    program.coordinator = None
    program.save()
    post(coord, "publish", 400, token=snapshot["token"], **opts)
    assert coord.get(path).json()["courses"] == []
