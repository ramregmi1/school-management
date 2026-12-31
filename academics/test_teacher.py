import pytest
from django.utils import timezone
from django.core.files.uploadedfile import SimpleUploadedFile
from datetime import timedelta
from .models import *
from .test_student import student

pytestmark = pytest.mark.django_db
root = "/api/teacher/"


@pytest.fixture
def teacher(student):
    c, p = student
    t = User.objects.get(username="teacher")
    c.force_login(t)
    course = Course.objects.get(teacher=t.profile, section__program__name="CSIT")
    e = p.enrollment_set.get()
    return c, p, t, course, e


def test_assignments(teacher):
    c, p, t, course, e = teacher
    data = c.get(root + "dashboard/").json()
    assert len(data["groups"]) == 2
    assert {s["name"] for g in data["groups"] for s in g["students"]} == {"Ram", "Sita"}
    assert c.get("/api/student/dashboard/").status_code == 403
    due = (timezone.localtime() + timedelta(days=2)).strftime("%Y-%m-%dT%H:%M")
    assert (
        c.post(
            root + "assign/",
            dict(course=course.pk, title="Lab", body="Write code", due=due, marks=10),
        ).status_code
        == 200
    )
    w = Work.objects.get(title="Lab")
    c.force_login(p.user)
    path = f"/api/student/assignments/{w.pk}/submit/"
    c.post(path, {"answer": "secret draft", "draft": "1"})
    c.force_login(t)
    assert "secret draft" not in str(c.get(root + "dashboard/").json())
    c.force_login(p.user)
    assert c.post(path, {"answer": "answer"}).status_code == 200
    c.force_login(t)
    sub = Submission.objects.first()
    assert (
        c.post(
            root + "review/", {"id": sub.pk, "feedback": "Try again", "return": "1"}
        ).status_code
        == 200
    )
    c.force_login(p.user)
    assert c.post(path, {"answer": "fixed"}).status_code == 200
    c.force_login(t)
    assert (
        c.post(
            root + "review/",
            dict(id=Submission.objects.first().pk, feedback="Good", score=9),
        ).status_code
        == 200
    )
    c.force_login(p.user)
    assert c.get(f"/api/student/assignments/{w.pk}/").json()["history"][0]["score"] == 9


def test_scope(teacher):
    c, p, t, course, e = teacher
    s = Session.objects.filter(course=course, start__lte=timezone.now()).first()
    wrong = Enrollment.objects.get(student__user__username="hari")
    assert (
        c.post(
            root + "record/",
            dict(course=course.pk, student=wrong.pk, session=s.pk, state="Late"),
        ).status_code
        == 404
    )
    assert (
        c.post(
            root + "record/",
            dict(course=course.pk, student=e.pk, session=s.pk, state="Late"),
        ).status_code
        == 200
    )
    assert Attendance.objects.get(person=p, session=s).state == "Late"
    wrong_course = Course.objects.exclude(teacher=t.profile).first()
    assert (
        c.post(root + "marks/", dict(course=wrong_course.pk, student=e.pk)).status_code
        == 404
    )
    assert (
        c.post(
            root + "marks/",
            dict(
                course=course.pk,
                student=e.pk,
                exam="Final",
                internal=20,
                external=50,
                practical=10,
            ),
        ).status_code
        == 200
    )
    assert (
        c.post(
            root + "resource/",
            dict(
                course=course.pk,
                title="Note",
                file=SimpleUploadedFile("note.txt", b"lecture"),
            ),
        ).status_code
        == 200
    )
    c.force_login(p.user)
    assert not any(r["exam"] == "Final" for r in c.get("/api/student/results/").json())
    file = c.get("/api/student/materials/").json()[0]["file"]
    assert b"".join(c.get(file).streaming_content) == b"lecture"
    c.force_login(wrong.student.user)
    assert c.get(file).status_code == 404


def test_publish(teacher):
    c, p, t, course, e = teacher
    item = Result.objects.create(
        course=course, enrollment=e, internal=10, external=67, exam="Final"
    )

    def step(uid, allowed):
        c.force_login(User.objects.get(username=uid))
        response = c.post("/api/office/", dict(action="advance", id=item.pk))
        assert response.status_code == (200 if allowed else 404)

    step("desk", False)
    step("coord", True)
    step("it", False)
    step("chief", True)
    step("desk", True)
    c.force_login(p.user)
    assert any(r["exam"] == "Final" for r in c.get("/api/student/results/").json())
    c.force_login(User.objects.get(username="sandip"))
    assert c.get("/api/student/results/").json() == []
