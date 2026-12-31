"""One-way import. Never open a pilot database for writing."""

from pathlib import Path
import sqlite3, secrets
from datetime import datetime
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils.timezone import make_aware
from academics.models import *


class Command(BaseCommand):
    def add_arguments(self, parser):
        parser.add_argument("database")

    @transaction.atomic
    def handle(self, database, **opts):
        if User.objects.exists() or Institution.objects.exists():
            raise CommandError("Use an empty destination only.")
        db = sqlite3.connect(Path(database).resolve().as_uri() + "?mode=ro", uri=True)
        db.row_factory = sqlite3.Row

        def rows(table):
            return db.execute("SELECT * FROM " + table)

        def timestamp(t):
            return make_aware(datetime.fromisoformat(t))

        orgs = {
            o["id"]: Institution.objects.create(name=o["id"], university=o["parent"])
            for o in rows("org")
        }
        programs = {
            (r["org"], r["name"]): Program.objects.create(
                campus=orgs[r["org"]],
                department=r["name"],
                name=r["name"],
                kind=r["kind"],
                levels=r["levels"],
                active=r["active"],
            )
            for r in rows("programs")
        }
        groups = {
            g["id"]: Section.objects.create(
                program=programs[g["org"], g["program"]],
                batch="Pilot",
                year="Pilot",
                level=g["level"],
                label=g["section"],
            )
            for g in rows("groups")
        }
        people = {}
        courses = {}
        keys = {}
        enrollments = {}
        sessions = {}
        for r in rows("users"):
            uid = r["id"]
            role = r["role"].split()[0]
            admin = role == "Administrator"
            keys[uid] = secrets.token_urlsafe(14)
            user = User.objects.create_user(
                uid,
                password=keys[uid],
                first_name=r["name"],
                is_staff=admin,
                is_superuser=admin,
            )
            p = people[uid] = Profile.objects.create(
                user=user,
                campus=orgs[r["org"]]
                if r["org"]
                else Institution.objects.get_or_create(name="Platform")[0],
                role=role,
                number=uid,
            )
            if role == "Student":
                enrollments[uid] = Enrollment.objects.create(
                    student=p, section=groups[r["grp"]], roll=uid
                )
            if role == "Teacher":
                courses[uid] = Course.objects.create(
                    teacher=p,
                    section=groups[r["grp"]],
                    name=r["subject"],
                    code="P" + str(p.pk),
                )
            if role == "Coordinator":
                pr = programs[r["org"], r["program"]]
                pr.coordinator = p
                pr.save()
        for c in courses.values():
            for e in c.section.enrollment_set.all():
                Registration.objects.create(course=c, enrollment=e)
        for l in rows("lessons"):
            s = Session(
                course=courses[l["teacher"]],
                start=timestamp(l["start"]),
                end=timestamp(l["end"]),
                room=l["room"],
                cancelled=l["status"] == "Cancelled",
                revision=int(l["status"] == "Updated"),
            )
            s.silent = True
            s.save()
            sessions[l["id"]] = s
        for r in rows("attendance"):
            Attendance.objects.create(
                person=people[r["user"]],
                state=r["state"],
                session=sessions[int(r["lesson"])],
            )
        for r in rows("results"):
            Result.objects.create(
                enrollment=enrollments[r["user"]],
                course=sessions[int(r["lesson"])].course,
                exam="Pilot session " + str(r["lesson"]),
                internal=0,
                external=r["marks"],
                state=r["state"],
            )
        for r in rows("items"):
            if r["kind"] == "Task":
                Duty.objects.create(
                    owner=people[r["recipient"]],
                    author=people[r["author"]],
                    text=r["body"],
                    reply=r["reply"],
                )
            else:
                Alert.objects.create(
                    owner=people[r["recipient"]],
                    key="pilot:" + str(r["id"]),
                    message=r["body"],
                    created=timestamp(r["stamp"]),
                )
        for r in rows("audit"):
            Activity.objects.create(
                person=people[r["actor"]],
                action=r["action"],
                created=timestamp(r["stamp"]),
            )
        db.close()
        for k, v in keys.items():
            self.stdout.write(k + " / " + v)
