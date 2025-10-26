#include <HX711.h>
#include <DHT.h>

#define DHTPIN 2
#define DHTTYPE DHT11

#define LOADCELL_DOUT_PIN 4
#define LOADCELL_SCK_PIN 5

#define RED_LED 8
#define GREEN_LED 7
#define BUZZER 9
#define LID_SENSOR 6

// ---------- Sensors ----------
DHT dht(DHTPIN, DHTTYPE);
HX711 scale;

// ---------- Reminder ----------
unsigned long reminderInterval = 30000; // 30 sec
unsigned long lastReminder = 0;
bool reminderActive = false;

void setup() {
  Serial.begin(9600);

  pinMode(RED_LED, OUTPUT);
  pinMode(GREEN_LED, OUTPUT);
  pinMode(BUZZER, OUTPUT);
  pinMode(LID_SENSOR, INPUT_PULLUP);

  dht.begin();
  scale.begin(LOADCELL_DOUT_PIN, LOADCELL_SCK_PIN);
  scale.set_scale(420);  
  scale.tare();

  Serial.println("Smart Medicine Box Test Started!");
}

float getAverageWeight(int samples = 10) {
  float total = 0;
  for (int i = 0; i < samples; i++) {
    total += scale.get_units(1);
    delay(10);
  }
  float avg = total / samples;
  if (avg < 0) avg = 0;
  return avg;
}

void loop() {
  float weight = getAverageWeight(10);

  int rawLid = digitalRead(LID_SENSOR);
  int lid = (rawLid == LOW) ? 1 : 0; // 1 = closed, 0 = open

  float temp = dht.readTemperature();
  float hum = dht.readHumidity();
  if (isnan(temp)) temp = 0;
  if (isnan(hum)) hum = 0;

  // ---------- Red LED Logic ----------
  if (weight < 0.5) {  // box empty
    digitalWrite(RED_LED, HIGH);
  } else {
    digitalWrite(RED_LED, LOW);
  }

  // ---------- Reminder Logic ----------
  unsigned long currentMillis = millis();

  if (!reminderActive && currentMillis - lastReminder >= reminderInterval) {
    reminderActive = true;
    digitalWrite(GREEN_LED, HIGH);
    digitalWrite(BUZZER, HIGH); // continuous until lid opened
    Serial.println("Reminder triggered!");
  }

  // Turn off green LED + buzzer only if lid opened
  if (reminderActive && lid == 0) { // lid opened
    reminderActive = false;
    digitalWrite(GREEN_LED, LOW);
    digitalWrite(BUZZER, LOW);
    lastReminder = millis(); // reset for next reminder
    Serial.println("Lid opened, reminder cleared.");
  }

  // ---------- Serial Output ----------
  Serial.print(weight, 1); Serial.print(",");
  Serial.print(lid); Serial.print(",");
  Serial.print(temp, 1); Serial.print(",");
  Serial.println(hum, 1);

  delay(1000);
}