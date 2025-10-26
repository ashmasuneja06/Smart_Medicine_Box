import serial
import time
import requests
import smtplib
from email.mime.text import MIMEText
import os
import pandas as pd
from flask import Flask, render_template_string
import threading
import firebase_admin
from firebase_admin import credentials, firestore

# ---------- ThingSpeak Configuration ----------
THINGSPEAK_API = "OPAPZZ0MCCOPS05E"
THINGSPEAK_URL = "https://api.thingspeak.com/update"

# ---------- Email Configuration ----------
EMAIL = "ashmasuneja2006@gmail.com"
PASSWORD = "fyrs pkqz uclb uvwi"  # Gmail App Password
TO = "ashmasuneja85@gmail.com"

# ---------- Reminder ----------
REMINDER_INTERVAL = 29  # seconds
last_reminder = time.time()  
reminder_active = False
gui_message = "SYSTEM IS RUNNING..."

# Path to JSON key
cred = credentials.Certificate("/home/pi/firebase.json")
firebase_admin.initialize_app(cred)

# Firestore client
db = firestore.client()

# ---------- Serial Setup ----------
ser = serial.Serial('/dev/ttyACM0', 9600, timeout=1)
time.sleep(2)

# ---------- CSV Logger ----------
csv_file = "medicine.csv"
def log_data(weight, lid, temp, hum):
    df = pd.DataFrame([[time.strftime("%Y-%m-%d %H:%M:%S"), weight, lid, temp, hum]],
                      columns=["Timestamp", "Weight", "Lid", "Temp", "Humidity"])
    df.to_csv(csv_file, mode='a', header=not os.path.exists(csv_file), index=False)

# ---------- Email ----------
def send_email(subject, message):
    msg = MIMEText(message)
    msg["Subject"] = subject
    msg["From"] = EMAIL
    msg["To"] = TO
    try:
        with smtplib.SMTP("smtp.gmail.com", 587) as smtp:
            smtp.starttls()
            smtp.login(EMAIL, PASSWORD)
            smtp.send_message(msg)
        print("EMAIL SENT SUCCESSFULLY!")
    except Exception as e:
        print("Email failed:", e)

# ---------- Speak ----------
def speak(message):
    threading.Thread(target=lambda: os.system(f'espeak "{message}"')).start()

# ---------- Flask Dashboard ----------
app = Flask(__name__)
latest_data = {"weight": 0, "lid": 0, "temp": 0, "hum": 0, "message": gui_message}

html = """
<!DOCTYPE html>
<html>
<head>
  <title>Smart Medicine Box</title>
  <meta http-equiv="refresh" content="1">
  <style>
    body { font-family: Arial; background-color: lightgrey; text-align:center; }
    .card { margin:20px auto; padding:20px; width:350px; background:pink; border-radius:12px; box-shadow:0 2px 8px rgba(0,0,0,0.1); }
    h2, p { color:darkblue; }
  </style>
</head>
<body>
  <h1>Smart Medicine Box</h1>
  <div class="card">
    <h2>Weight: {{weight}} g</h2>
    <h2>Lid Status (1=closed, 0=open): {{lid}}</h2>
    <h2>Temp: {{temp}} °C</h2>
    <h2>Humidity: {{hum}} %</h2>
    <p><strong>Status:</strong> {{message}}</p>
  </div>
</body>
</html>
"""

@app.route('/')
def home():
    return render_template_string(html, **latest_data)

def run_flask():
    app.run(host="0.0.0.0", port=5000, debug=False)

# ---------- Main Loop ----------
def main():
    global last_reminder, reminder_active, gui_message
    print("Smart Medicine Box Running...")
    print("Dashboard: http://192.168.137.106:5000")

    while True:
        if ser.in_waiting > 0:
            line = ser.readline().decode("utf-8").strip()
            if "," in line:
                try:
                    weight, lid, temp, hum = line.split(",")
                    weight = float(weight)
                    lid = int(lid)
                    temp = float(temp)
                    hum = float(hum)
                except:
                    continue

                latest_data.update(weight=weight, lid=lid, temp=temp, hum=hum,message=gui_message)

                log_data(weight, lid, temp, hum)
                print(f"Weight: {weight:.1f} g | Lid: {lid} (1=closed, 0=open) | Temp: {temp:.1f}°C | Humidity: {hum:.1f}%")

                # ---------- Firestore Update ----------
                data = {
                        'timestamp': time.strftime("%Y-%m-%d %H:%M:%S"),
                        'weight': weight,
                        'lid': lid,
                        'temperature': temp,
                        'humidity': hum,
                        "reminder_active": reminder_active,
                    }
                try:
                    db.collection('smart_medicine_box').document("latest").set(data)
                except Exception as e:
                    print("Firestore update failed:", e)
                    continue

                # ---------- ThingSpeak ----------
                try:
                    params = {
                        'api_key': THINGSPEAK_API,
                        'field1': weight,
                        'field2': temp,
                        'field3': hum,
                        'field4': lid
                    }
                    requests.get(THINGSPEAK_URL, params=params, timeout=5)
                except:
                    print("ThingSpeak upload failed")

                current_time = time.time()

                # ---------- Reminder Logic ----------
                if not reminder_active and current_time - last_reminder >= REMINDER_INTERVAL:
                    threading.Thread(target=lambda: speak("Hello! It's time to take your medicine")).start()
                    gui_message = "REMINDER: It's time to take your medicine!"
                    latest_data["message"] = gui_message
                    print(gui_message)
                    reminder_active = True
                    threading.Thread(target=lambda: send_email(
                        "Medicine Reminder", 
                        "Hello! It's time to take your medicine."
                        "Please open the box and take you dose."
                        "Wait for the next reminder."
                    )).start()

                    last_reminder = current_time

                # ---------- Lid Open Logic ----------
                if reminder_active and lid == 0:
                    reminder_active = False
                    threading.Thread(target=lambda: speak("Medicine taken, wait for the next dose reminder.")).start()
                    gui_message = "Medicine taken. Wait for the next dose reminder."
                    latest_data["message"] = gui_message
                    print(gui_message)

                    last_reminder = time.time()

                # ---------- Continuous GUI update ----------
                if not reminder_active and lid == 1:
                    latest_data["message"] = "System is running..."
                    gui_message = "System is running..."

        time.sleep(0.05)  

# ---------- Run ----------
if __name__ == "__main__":
    threading.Thread(target=run_flask, daemon=True).start()
    main()