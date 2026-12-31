from django.db import models as m
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.utils import timezone
from django.core.validators import MinValueValidator, MaxValueValidator


def fk(model, **kw):
    return m.ForeignKey(model, on_delete=m.PROTECT, **kw)


def text(n=150, **kw):
    return m.CharField(max_length=n, **kw)


def choice(values, default):
    return text(32, choices=[(x, x) for x in values.split()], default=default)


def bands():
    return [
        [90, "A", 4],
        [80, "B+", 3.5],
        [70, "B", 3],
        [60, "C+", 2.5],
        [50, "C", 2],
        [40, "D", 1],
        [0, "F", 0],
    ]


def offsets():
    return [30, 15, 5]


class Institution(m.Model):
    name = text(unique=True)
    university = text(blank=True)
    threshold = m.PositiveSmallIntegerField(
        default=80, validators=[MaxValueValidator(100), MinValueValidator(1)]
    )
    late_counts = m.BooleanField(default=True)
    exclude_leave = m.BooleanField(default=True)
    grades = m.JSONField(default=bands)

    def __str__(self):
        return self.name


class Profile(m.Model):
    user = m.OneToOneField(User, on_delete=m.CASCADE)
    role = choice(
        "Student Teacher Coordinator Receptionist IT Chief University Administrator",
        "Student",
    )
    campus = fk(Institution)
    number = text(unique=True)
    phone = text(blank=True)
    address = text(blank=True)
    emergency = text(blank=True)
    dob = m.DateField(null=True, blank=True)
    gender = text(blank=True)
    avatar = m.FileField(upload_to="photos", blank=True)
    office = text(blank=True)
    designation = text(blank=True)
    reminders = m.JSONField(default=offsets)
    email_alerts = m.BooleanField(default=False)
    push = m.JSONField(default=dict, blank=True)
    session_version = m.PositiveIntegerField(default=0, editable=False)

    def __str__(self):
        return self.user.get_full_name() or self.user.username


class Program(m.Model):
    campus = fk(Institution)
    code = text(32, null=True, blank=True)
    department = text()
    name = text()
    kind = text(default="Semester")
    levels = m.PositiveIntegerField(default=8)
    active = m.BooleanField(default=True)
    archived = m.BooleanField(default=False)
    coordinator = fk(Profile, null=True, blank=True)

    class Meta:
        unique_together = ("campus", "name")
        constraints = [
            m.UniqueConstraint(fields=["campus", "code"], name="campus_program_code"),
            m.CheckConstraint(
                condition=m.Q(archived=False) | m.Q(active=False),
                name="archived_program_inactive",
            ),
        ]

    def __str__(self):
        return f"{self.campus} / {self.name}"


class Section(m.Model):
    program = fk(Program)
    batch = text()
    year = text()
    level = m.PositiveIntegerField()
    label = text()

    class Meta:
        unique_together = ("program", "batch", "year", "level", "label")

    def __str__(self):
        return f"{self.program.name} · {self.program.kind} {self.level} · Section {self.label} · {self.batch}"


class Enrollment(m.Model):
    student = fk(Profile)
    section = fk(Section)
    roll = text()
    since = m.DateField(default=timezone.localdate)
    active = m.BooleanField(default=True)

    class Meta:
        constraints = [
            m.UniqueConstraint(
                fields=["student"], condition=m.Q(active=True), name="one_active"
            )
        ]

    def clean(self):
        if (
            self.student.campus_id != self.section.program.campus_id
            or self.student.role != "Student"
        ):
            raise ValidationError("Invalid campus or student.")

    def __str__(self):
        return f"{self.student} / {self.section}"


class Course(m.Model):
    section = fk(Section)
    teacher = fk(Profile)
    name = text()
    code = text(32)
    credits = m.PositiveIntegerField(default=3)
    theory = m.PositiveIntegerField(default=36)
    lab = m.PositiveIntegerField(default=12)
    syllabus = m.TextField(blank=True)
    active = m.BooleanField(default=True)
    students = m.ManyToManyField(Enrollment, through="Registration")

    class Meta:
        unique_together = ("section", "code")

    def clean(self):
        if (
            self.teacher.campus_id != self.section.program.campus_id
            or self.teacher.role != "Teacher"
        ):
            raise ValidationError("Invalid teaching assignment.")

    def __str__(self):
        return f"{self.code} · {self.section}"

    def roster(self):
        return self.students.filter(
            active=True,
            section=self.section,
            student__campus=self.section.program.campus,
            student__user__is_active=True,
        )


class Registration(m.Model):
    enrollment = fk(Enrollment)
    course = fk(Course)

    class Meta:
        unique_together = ("enrollment", "course")

    def clean(self):
        if self.course.section_id != self.enrollment.section_id:
            raise ValidationError("Different section.")


class Session(m.Model):
    instructor = fk(Profile, null=True, blank=True, editable=False)

    def save(self, *args, **kwargs):
        if not self.instructor_id:
            self.instructor_id = self.course.teacher_id
        super().save(*args, **kwargs)

    course = fk(Course)
    start = m.DateTimeField()
    end = m.DateTimeField()
    room = text()
    kind = choice("Theory Lab Online Exam", "Theory")
    instructions = m.TextField(blank=True)
    url = m.URLField(blank=True)
    cancelled = m.BooleanField(default=False)
    revision = m.PositiveIntegerField(default=0)

    def clean(self):
        if self.start >= self.end:
            raise ValidationError("Invalid time range.")
        other = Session.objects.exclude(pk=self.pk).filter(
            cancelled=False,
            start__lt=self.end,
            end__gt=self.start,
            course__section__program__campus=self.course.section.program.campus,
        )
        if (
            not self.cancelled
            and other.filter(
                m.Q(room__iexact=self.room)
                | m.Q(course__section=self.course.section)
                | m.Q(instructor=self.instructor or self.course.teacher)
            ).exists()
        ):
            raise ValidationError("Schedule conflict.")
        if (
            self.pk
            and Session.objects.exclude(course=self.course).filter(pk=self.pk).exists()
        ):
            raise ValidationError("Cancel and recreate for another course.")

    def __str__(self):
        return f"{self.course} {timezone.localtime(self.start):%d %b %H:%M}"


class Attendance(m.Model):
    session = fk(Session)
    person = fk(Profile)
    state = choice("Present Absent Late Leave", "Present")

    class Meta:
        unique_together = ("session", "person")


class Work(m.Model):
    course = fk(Course)
    title = text()
    body = m.TextField()
    due = m.DateTimeField()
    marks = m.PositiveIntegerField(default=10)
    file = m.FileField(upload_to="tasks", blank=True)


class Submission(m.Model):
    work = fk(Work)
    student = fk(Profile)
    answer = m.TextField(blank=True)
    file = m.FileField(upload_to="answers", blank=True)
    state = choice("Draft Submitted Returned Evaluated", "Draft")
    score = m.PositiveIntegerField(null=True, blank=True)
    feedback = m.TextField(blank=True)
    created = m.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-pk"]


class Material(m.Model):
    course = fk(Course)
    title = text()
    file = m.FileField(upload_to="resources", blank=True)
    url = m.URLField(blank=True)


class Result(m.Model):
    enrollment = fk(Enrollment)
    course = fk(Course)
    exam = text(default="Final")
    internal = m.PositiveSmallIntegerField()
    external = m.PositiveSmallIntegerField()
    practical = m.PositiveSmallIntegerField(default=0)
    state = choice("Submitted Verified Approved Published", "Submitted")

    class Meta:
        unique_together = ("enrollment", "course", "exam")

    def clean(self):
        if (
            self.internal + self.external + self.practical > 100
            or not self.course.students.filter(pk=self.enrollment_id).exists()
        ):
            raise ValidationError("Invalid result.")


class Ticket(m.Model):
    owner = fk(Profile)
    kind = choice("Leave Complaint Attendance Result Reschedule", "Leave")
    message = m.TextField()
    start = m.DateField(null=True, blank=True)
    end = m.DateField(null=True, blank=True)
    file = m.FileField(upload_to="requests", blank=True)
    response = m.TextField(blank=True)
    status = choice("Pending Approved Declined Resolved", "Pending")
    created = m.DateTimeField(auto_now_add=True)


class Alert(m.Model):
    owner = fk(Profile)
    message = m.TextField()
    key = text(unique=True)
    created = m.DateTimeField(default=timezone.now)
    read = m.BooleanField(default=False)
    session = fk(Session, null=True, blank=True)
    obsolete = m.BooleanField(default=False)

    class Meta:
        ordering = ["-pk"]


class Delivery(m.Model):
    alert = fk(Alert)
    channel = text()
    attempts = m.PositiveIntegerField(default=0)
    sent = m.BooleanField(default=False)

    class Meta:
        unique_together = ("alert", "channel")


class Event(m.Model):
    closed = m.BooleanField(default=False)
    campus = fk(Institution)
    title = text()
    day = m.DateField()


class Activity(m.Model):
    person = fk(Profile)
    action = m.TextField()
    created = m.DateTimeField(auto_now_add=True)


class SupportCase(m.Model):
    """A private technical conversation, separate from academic tickets."""

    campus = fk(Institution)
    owner = fk(Profile, related_name="support_cases")
    assigned = fk(Profile, related_name="support_queue", null=True, blank=True)
    subject = text()
    category = choice("Account Portal Network Device Other", "Portal")
    priority = choice("Normal High Urgent", "Normal")
    status = choice("Open Working Resolved", "Open")
    thread = m.JSONField(default=list)
    revision = m.PositiveIntegerField(default=1)
    created = m.DateTimeField(default=timezone.now)
    updated = m.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-updated", "-pk"]
        indexes = [m.Index(fields=["campus", "status", "-updated"], name="support_queue")]


class SupportBackup(m.Model):
    campus = fk(Institution)
    created = m.DateTimeField(auto_now_add=True)
    count = m.PositiveIntegerField()
    file = m.FileField(upload_to="support-backups", max_length=160)


class Duty(m.Model):
    course = fk(Course, null=True, blank=True)
    due = m.DateTimeField(null=True, blank=True)
    priority = choice("Normal High Urgent", "Normal")
    feedback = m.TextField(blank=True)
    finished = m.BooleanField(default=False)
    file = m.FileField(upload_to="duties", blank=True)
    created = m.DateTimeField(default=timezone.now)
    owner = fk(Profile)
    author = fk(Profile, related_name="assigned")
    text = m.TextField()
    reply = m.TextField(blank=True)
