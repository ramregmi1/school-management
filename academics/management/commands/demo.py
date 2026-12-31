import secrets
from datetime import timedelta
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone
from academics.models import *
from academics.services import notify


def seed():
    if Profile.objects.exists():
        raise CommandError("Demo requires an empty portal.")
    school = Institution.objects.create(
        name="Himal College", university="Valley University"
    )
    university = Institution.objects.create(name="Valley University")
    other = Institution.objects.create(name="Summit School")
    keys = {}

    def add(uid, name, role, campus=school):
        keys[uid] = secrets.token_urlsafe(10)
        u = User.objects.create_user(
            uid,
            uid + "@example.test",
            keys[uid],
            first_name=name,
            is_staff=uid == "admin",
            is_superuser=uid == "admin",
        )
        return Profile.objects.create(
            user=u,
            role=role,
            campus=campus,
            number="UC-" + str(u.pk).zfill(4),
            office="Block A · 10 am to 2 pm",
            designation=role,
        )

    coord = add("coord", "Anita Shah", "Coordinator")
    teacher = add("teacher", "Maya Rai", "Teacher")
    math = add("math", "Nisha Karki", "Teacher")
    for uid, role in [
        ("desk", "Receptionist"),
        ("it", "IT"),
        ("chief", "Chief"),
        ("university", "University"),
        ("admin", "Administrator"),
    ]:
        add(uid, uid.title(), role, university if role == "University" else school)
    prog = Program.objects.create(
        campus=school,
        name="CSIT",
        department="Information Technology",
        coordinator=coord,
    )
    bba = Program.objects.create(campus=school, name="BBA", department="Management")
    grade = Program.objects.create(
        campus=other, name="Grade", department="Primary", kind="Grade"
    )
    now = timezone.localtime().replace(second=0, microsecond=0)
    for i, (uid, pr, level, label, names) in enumerate(
        [
            (
                "ram",
                prog,
                1,
                "A",
                ["C Programming", "Digital Logic", "Mathematics I", "Physics"],
            ),
            ("sandip", prog, 2, "A", ["Discrete Structure"]),
            ("hari", prog, 1, "B", ["C Programming"]),
            ("sita", bba, 1, "A", ["Business Statistics"]),
            ("rita", grade, 1, "A", ["Reading"]),
        ]
    ):
        s = Section.objects.create(
            program=pr,
            batch=str(now.year),
            year=str(now.year),
            level=level,
            label=label,
        )
        p = add(uid, uid.title(), "Student", pr.campus)
        e = Enrollment.objects.create(student=p, section=s, roll=str(i + 1))
        for j, name in enumerate(names):
            t = (
                add("school-teacher", "Kiran", "Teacher", other)
                if i == 4
                else (teacher if (i, j) in [(0, 0), (3, 0)] else math)
            )
            c = Course.objects.create(
                name=name,
                section=s,
                code=pr.name + str(level * 100 + j + 1),
                teacher=t,
                syllabus="Foundations, guided practice, lab exercises and assessment.",
            )
            Registration.objects.create(course=c, enrollment=e)
            for k in range(-5, 8):
                start = (now + timedelta(days=k)).replace(
                    hour=7 + j * 2 if i == 0 else 15 + i, minute=0
                )
                lesson = Session(
                    course=c,
                    start=start,
                    end=start + timedelta(hours=1),
                    room=str(201 + j + 10 * i),
                    kind="Lab" if j == 0 else "Theory",
                )
                lesson.silent = True
                lesson.save()
                if k < 0:
                    Attendance.objects.create(
                        session=lesson,
                        person=p,
                        state="Absent" if k == -1 and j < 2 else "Present",
                    )
            exam = now + timedelta(days=9 + j + i * 4)
            Session.objects.create(
                course=c,
                start=exam,
                end=exam + timedelta(hours=2),
                room="Hall " + str(i),
                kind="Exam",
                instructions="Bring your campus ID.",
            )
            if i == 0:
                Result.objects.create(
                    enrollment=e,
                    course=c,
                    internal=20,
                    external=55 + j * 4,
                    practical=8,
                    exam="Midterm",
                    state="Published",
                )
                if j < 3:
                    Work.objects.create(
                        course=c,
                        title=[
                            "Loops and arrays",
                            "Build a truth table",
                            "Problem set 3",
                        ][j],
                        body="Show your steps and include a worked example.",
                        due=now + timedelta(days=j + 1),
                    )
        Duty.objects.create(
            owner=p,
            author=coord if i != 4 else t,
            text="Review this week’s study plan.",
        )
    Event.objects.create(
        campus=school, title="Campus open day", day=now.date() + timedelta(days=4)
    )
    Duty.objects.create(owner=teacher, author=coord, text="Prepare the lab schedule.")
    notify(
        User.objects.get(username="ram").profile,
        "Welcome to your semester. Check your weekly routine.",
    )
    return keys


class Command(BaseCommand):
    @transaction.atomic
    def handle(self, **kw):
        for k, v in seed().items():
            self.stdout.write(k + " / " + v)
