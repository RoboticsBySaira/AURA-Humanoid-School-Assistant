import csv
from pathlib import Path
from datetime import datetime, time

BASE = Path(__file__).resolve().parent.parent
ROSTER = BASE / "Attendance" / "roster.csv"
LOG = BASE / "Attendance" / "attendance.csv"

SCHOOL_START = time(8, 30)


def mark_attendance(name, recognition_method="confirmed"):
    if not ROSTER.exists() or not LOG.exists():
        return "ATTENDANCE FILES NOT FOUND"

    with ROSTER.open(newline="", encoding="utf-8") as f:
        people = list(csv.DictReader(f))

    person = next(
        (
            p for p in people
            if p.get("name", "").strip().casefold() == name.strip().casefold()
            and p.get("active", "").strip().casefold() == "yes"
        ),
        None
    )

    if not person:
        return "NOT REGISTERED"

    now = datetime.now().astimezone()
    date = now.strftime("%Y-%m-%d")
    arrival_time = now.strftime("%H:%M:%S")

    status = "Present" if now.time().replace(tzinfo=None) <= SCHOOL_START else "Late"

    with LOG.open(newline="", encoding="utf-8") as f:
        records = list(csv.DictReader(f))

    for record in records:
        if (
            record.get("date") == date
            and record.get("name", "").strip().casefold()
            == person["name"].strip().casefold()
        ):
            return (
                f"ALREADY MARKED: {person['name']} "
                f"({record.get('status', 'Recorded')} at "
                f"{record.get('time', 'unknown time')})"
            )

    with LOG.open("a", newline="", encoding="utf-8") as f:
        csv.writer(f).writerow([
            date,
            arrival_time,
            person["name"],
            person.get("role", ""),
            person.get("class", ""),
            status,
            recognition_method
        ])

    return f"RECORDED: {person['name']} — {status} at {arrival_time}"


if __name__ == "__main__":
    print("AURA attendance recorder ready.")
    print("School start time: 08:30 AM")
    print("No attendance marked.")
