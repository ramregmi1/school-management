import io, pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from legacy import app
from academics.models import *


@pytest.mark.django_db
def test_migration(tmp_path, monkeypatch, settings):
    settings.PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
    src = tmp_path / "pilot.db"
    monkeypatch.setattr(app, "DB", str(src))
    app.init()
    with app.connect() as con:
        con.execute("insert into results values(NULL,'1','ram',77,'Published')")
        con.execute("insert into attendance values('1','ram','Present')")
    original = src.read_bytes()
    call_command("import_pilot", str(src), stdout=io.StringIO())
    assert src.read_bytes() == original
    assert Enrollment.objects.count() == 4 and Registration.objects.count() == 4
    assert Duty.objects.count() == 4 and Attendance.objects.count() == 1
    assert Result.objects.get().external == 77
    with pytest.raises(CommandError):
        call_command("import_pilot", str(src))
