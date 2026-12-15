import csv
import json
from pathlib import Path
from datetime import datetime
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlparse, parse_qs
from io import StringIO

BASE = Path(__file__).resolve().parent.parent
ROSTER = BASE / "Attendance" / "roster.csv"
LOG = BASE / "Attendance" / "attendance.csv"

HTML = r"""
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>AURA School Attendance</title>
<style>
* { box-sizing: border-box; }
body {
  margin: 0; padding: 25px; background: #101827;
  color: #f4f7fb; font-family: Arial, sans-serif;
}
header { text-align: center; margin-bottom: 25px; }
h1 { color: #55c8ff; margin: 0 0 8px; letter-spacing: 2px; }
.subtitle { color: #a9b8ca; margin: 5px; }
.datetime { color: #55c8ff; margin-top: 12px; }
.cards {
  display: grid; grid-template-columns: repeat(auto-fit,minmax(220px,1fr));
  gap: 18px; max-width: 1100px; margin: auto;
}
.card {
  background: #1d2a3d; border: 1px solid #30445f;
  border-radius: 15px; padding: 22px;
}
.card h2 { color: #55c8ff; margin-top: 0; }
.count { font-size: 34px; font-weight: bold; margin: 14px 0; }
.detail { color: #b7c6d8; line-height: 1.8; }
.section { max-width: 1100px; margin: 22px auto; }
.controls {
  display: flex; flex-wrap: wrap; gap: 12px;
  align-items: center; margin-top: 15px;
}
input, button {
  border-radius: 8px; padding: 11px 14px; font-size: 14px;
}
input {
  background: #101827; color: white;
  border: 1px solid #49617d;
}
button {
  background: #168ac0; color: white; border: 0;
  cursor: pointer; font-weight: bold;
}
button:hover { background: #20a5e3; }
table { width: 100%; border-collapse: collapse; margin-top: 15px; }
th, td {
  padding: 13px 10px; text-align: left;
  border-bottom: 1px solid #35445a;
}
th { color: #55c8ff; }
.status {
  display: inline-flex; width: 29px; height: 29px;
  align-items: center; justify-content: center;
  border-radius: 50%; font-weight: bold; font-size: 14px;
}
.P { background: #145b3b; color: #62f2a4; border: 1px solid #36ce83; }
.L { background: #684719; color: #ffd078; border: 1px solid #e9a83d; }
.A { background: #652d36; color: #ff929d; border: 1px solid #f06a78; }
.time { color: #b7c6d8; }
.updated { text-align: center; color: #9eafc3; margin: 22px; }
.legend { color: #b7c6d8; margin-top: 14px; }
@media(max-width:600px) {
  body { padding: 12px; }
  th,td { padding: 10px 5px; font-size: 13px; }
}
</style>
</head>
<body>
<header>
  <h1>AURA SCHOOL ASSISTANT</h1>
  <div class="subtitle">Smart Classroom Attendance System</div>
  <div class="subtitle">Live Attendance Dashboard</div>
  <div class="datetime" id="clock">Loading date and time...</div>
</header>

<div class="cards">
  <div class="card">
    <h2>Class 9</h2>
    <div class="count" id="c9">--</div>
    <div class="detail" id="d9">Loading...</div>
  </div>
  <div class="card">
    <h2>Class 10</h2>
    <div class="count" id="c10">--</div>
    <div class="detail" id="d10">Loading...</div>
  </div>
  <div class="card">
    <h2>Teachers</h2>
    <div class="count" id="teachers">--</div>
    <div class="detail" id="teacherDetail">Loading...</div>
  </div>
</div>

<div class="section card">
  <h2>Attendance Records</h2>
  <div class="controls">
    <label for="recordDate">Select date:</label>
    <input type="date" id="recordDate">
    <button onclick="loadRecords()">View Records</button>
    <button onclick="downloadCSV()">Download CSV</button>
  </div>
  <div class="legend">
    <span class="status P">P</span> Present
    &nbsp;&nbsp; <span class="status L">L</span> Late
    &nbsp;&nbsp; <span class="status A">A</span> Absent
  </div>
</div>

<div class="section card">
  <h2>Monthly Attendance History</h2>
  <div class="controls">
    <label for="monthInput">Select month:</label>
    <input type="month" id="monthInput">
    <button onclick="loadMonthlyRecords()">View Month</button>
    <button onclick="downloadMonthlyCSV()">Download Monthly CSV</button>
  </div>
  <div class="detail" id="monthSummary">Select a month to view saved records.</div>
  <table>
    <thead>
      <tr><th>Date</th><th>Name</th><th>Role</th><th>Class</th><th>Status</th><th>Arrival Time</th></tr>
    </thead>
    <tbody id="monthlyRows"></tbody>
  </table>
</div>

<div class="section card">
  <h2>Student Attendance</h2>
  <table>
    <thead><tr><th>Name</th><th>Class</th><th>Status</th><th>Arrival Time</th></tr></thead>
    <tbody id="students"></tbody>
  </table>
</div>

<div class="section card">
  <h2>Teacher Attendance</h2>
  <table>
    <thead><tr><th>Name</th><th>Status</th><th>Arrival Time</th></tr></thead>
    <tbody id="teacherRows"></tbody>
  </table>
</div>

<div class="updated" id="updated">Connecting to AURA...</div>

<script>
const dateInput = document.getElementById('recordDate');
const monthInput = document.getElementById('monthInput');

function localMonth() {
  const d = new Date();
  return d.getFullYear() + '-' + String(d.getMonth()+1).padStart(2,'0');
}

function localDate() {
  const d = new Date();
  return d.getFullYear() + '-' +
    String(d.getMonth()+1).padStart(2,'0') + '-' +
    String(d.getDate()).padStart(2,'0');
}
dateInput.value = localDate();
monthInput.value = localMonth();

function safe(value) {
  const el = document.createElement('span');
  el.textContent = String(value ?? '');
  return el.innerHTML;
}

function badge(status) {
  const letter = status === 'Present' ? 'P' :
                 status === 'Late' ? 'L' : 'A';
  return `<span class="status ${letter}" title="${safe(status)}">${letter}</span>`;
}

function setSummary(id, item) {
  document.getElementById(id).textContent =
    (item.present + item.late) + ' / ' + item.total;
  document.getElementById('d' + id.slice(1)).textContent =
    item.present + ' Present · ' + item.late +
    ' Late · ' + item.absent + ' Absent';
}

async function loadRecords() {
  const selectedDate = dateInput.value || localDate();
  try {
    const response = await fetch('/data?date=' + encodeURIComponent(selectedDate));
    if (!response.ok) throw new Error('Unable to load records');
    const data = await response.json();

    setSummary('c9', data.classes['9']);
    setSummary('c10', data.classes['10']);

    document.getElementById('teachers').textContent =
      (data.teachers.present + data.teachers.late) +
      ' / ' + data.teachers.total;
    document.getElementById('teacherDetail').textContent =
      data.teachers.present + ' Present · ' +
      data.teachers.late + ' Late · ' +
      data.teachers.absent + ' Absent';

    document.getElementById('students').innerHTML =
      data.students.map(p => `
        <tr>
          <td>${safe(p.name)}</td>
          <td>${safe(p.class)}</td>
          <td>${badge(p.status)}</td>
          <td class="time">${safe(p.time || '--')}</td>
        </tr>`).join('');

    document.getElementById('teacherRows').innerHTML =
      data.teacher_list.map(p => `
        <tr>
          <td>${safe(p.name)}</td>
          <td>${badge(p.status)}</td>
          <td class="time">${safe(p.time || '--')}</td>
        </tr>`).join('') ||
      '<tr><td colspan="3">No teacher registered yet</td></tr>';

    document.getElementById('updated').textContent =
      'Showing attendance for ' + selectedDate +
      ' · Last refreshed: ' + new Date().toLocaleTimeString();
  } catch (error) {
    document.getElementById('updated').textContent =
      'Unable to load attendance data. Please check the server.';
  }
}

function downloadCSV() {
  const selectedDate = dateInput.value || localDate();
  window.location.href = '/download?date=' + encodeURIComponent(selectedDate);
}

async function loadMonthlyRecords() {
  const selectedMonth = monthInput.value || localMonth();
  try {
    const response = await fetch('/month?month=' + encodeURIComponent(selectedMonth));
    if (!response.ok) throw new Error('Unable to load monthly records');
    const data = await response.json();

    document.getElementById('monthSummary').textContent =
      selectedMonth + ': ' + data.total + ' saved records · ' +
      data.present + ' Present · ' + data.late + ' Late';

    document.getElementById('monthlyRows').innerHTML =
      data.records.map(r => `
        <tr>
          <td>${safe(r.date)}</td>
          <td>${safe(r.name)}</td>
          <td>${safe(r.role)}</td>
          <td>${safe(r.class)}</td>
          <td>${badge(r.status)}</td>
          <td class="time">${safe(r.time || '--')}</td>
        </tr>`).join('') ||
      '<tr><td colspan="6">No saved attendance records for this month.</td></tr>';
  } catch (error) {
    document.getElementById('monthSummary').textContent =
      'Unable to load monthly records. Please check the server.';
  }
}

function downloadMonthlyCSV() {
  const selectedMonth = monthInput.value || localMonth();
  window.location.href = '/month-download?month=' + encodeURIComponent(selectedMonth);
}

function updateClock() {
  document.getElementById('clock').textContent =
    new Date().toLocaleString();
}

dateInput.addEventListener('change', loadRecords);
monthInput.addEventListener('change', loadMonthlyRecords);
updateClock();
loadRecords();
loadMonthlyRecords();
setInterval(updateClock, 1000);
setInterval(() => {
  if (dateInput.value === localDate()) loadRecords();
}, 3000);
</script>
</body>
</html>
"""

def read_csv(path):
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))

def dashboard_data(selected_date):
    people = [
        p for p in read_csv(ROSTER)
        if p.get("active", "").strip().casefold() == "yes"
    ]
    records = read_csv(LOG)

    daily = {}
    for record in records:
        if record.get("date") == selected_date:
            name = record.get("name", "").strip().casefold()
            status = record.get("status", "").strip()
            if status in ("Present", "Late") and name not in daily:
                daily[name] = record

    students, teachers = [], []
    for person in people:
        record = daily.get(person.get("name", "").strip().casefold(), {})
        item = {
            "name": person.get("name", ""),
            "class": person.get("class", ""),
            "status": record.get("status", "Absent"),
            "time": record.get("time", "")
        }
        if "teacher" in person.get("role", "").strip().casefold():
            teachers.append(item)
        else:
            students.append(item)

    classes = {}
    for cls in ("9", "10"):
        members = [p for p in students if p["class"].strip() == cls]
        classes[cls] = {
            "total": len(members),
            "present": sum(p["status"] == "Present" for p in members),
            "late": sum(p["status"] == "Late" for p in members),
            "absent": sum(p["status"] == "Absent" for p in members)
        }

    return {
        "classes": classes,
        "teachers": {
            "total": len(teachers),
            "present": sum(p["status"] == "Present" for p in teachers),
            "late": sum(p["status"] == "Late" for p in teachers),
            "absent": sum(p["status"] == "Absent" for p in teachers)
        },
        "students": students,
        "teacher_list": teachers
    }

def monthly_data(selected_month):
    records = [
        r for r in read_csv(LOG)
        if (r.get("date") or "").startswith(selected_month)
    ]
    records.sort(key=lambda r: (r.get("date", ""), r.get("time", "")))

    return {
        "total": len(records),
        "present": sum(r.get("status", "").strip().casefold() == "present" for r in records),
        "late": sum(r.get("status", "").strip().casefold() == "late" for r in records),
        "records": [
            {
                "date": r.get("date", ""),
                "name": r.get("name", ""),
                "role": r.get("role", ""),
                "class": r.get("class", ""),
                "status": r.get("status", ""),
                "time": r.get("time", "")
            }
            for r in records
        ]
    }


class DashboardHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        parsed = urlparse(self.path)
        params = parse_qs(parsed.query)

        if parsed.path == "/data":
            selected_date = params.get("date", [datetime.now().astimezone().strftime("%Y-%m-%d")])[0]
            body = json.dumps(dashboard_data(selected_date)).encode("utf-8")
            content_type = "application/json; charset=utf-8"
            filename = None

        elif parsed.path == "/download":
            selected_date = params.get("date", [datetime.now().astimezone().strftime("%Y-%m-%d")])[0]
            data = dashboard_data(selected_date)
            output = StringIO()
            writer = csv.writer(output)
            writer.writerow(["Date", "Name", "Role", "Class", "Status", "Arrival Time"])
            for person in data["students"]:
                writer.writerow([selected_date, person["name"], "Student", person["class"], person["status"], person["time"]])
            for person in data["teacher_list"]:
                writer.writerow([selected_date, person["name"], "Teacher", "", person["status"], person["time"]])
            body = output.getvalue().encode("utf-8-sig")
            content_type = "text/csv; charset=utf-8"
            filename = f"attendance_{selected_date}.csv"

        elif parsed.path == "/month":
            selected_month = params.get("month", [datetime.now().astimezone().strftime("%Y-%m")])[0]
            try:
                datetime.strptime(selected_month, "%Y-%m")
            except ValueError:
                self.send_error(400, "Invalid month")
                return
            body = json.dumps(monthly_data(selected_month)).encode("utf-8")
            content_type = "application/json; charset=utf-8"
            filename = None

        elif parsed.path == "/month-download":
            selected_month = params.get("month", [datetime.now().astimezone().strftime("%Y-%m")])[0]
            try:
                datetime.strptime(selected_month, "%Y-%m")
            except ValueError:
                self.send_error(400, "Invalid month")
                return
            output = StringIO()
            writer = csv.writer(output)
            writer.writerow(["Date", "Name", "Role", "Class", "Status", "Arrival Time"])
            for r in monthly_data(selected_month)["records"]:
                writer.writerow([r["date"], r["name"], r["role"], r["class"], r["status"], r["time"]])
            body = output.getvalue().encode("utf-8-sig")
            content_type = "text/csv; charset=utf-8"
            filename = f"attendance_{selected_month}.csv"

        elif parsed.path == "/":
            body = HTML.encode("utf-8")
            content_type = "text/html; charset=utf-8"
            filename = None

        else:
            self.send_error(404)
            return

        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        if filename:
            self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format, *args):
        pass

if __name__ == "__main__":
    server = HTTPServer(("0.0.0.0", 8765), DashboardHandler)
    print("AURA Attendance Dashboard is running.")
    print("Open: http://localhost:8765")
    print("Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nDashboard stopped.")
        server.server_close()
