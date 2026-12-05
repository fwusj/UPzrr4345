#include <DHT.h>
#include <DHT_U.h>
#include <Servo.h>

#define DHTPIN 2
#define DHTTYPE DHT11

DHT dht(DHTPIN, DHTTYPE);
Servo windowServo;
const int SERVO = 9;
unsigned long lastSend = 0;

void setup() {
  Serial.begin(9600);
  dht.begin();
  windowServo.attach(SERVO);
  windowServo.write(0);
}

void loop() {
  if (Serial.available()) {
    String command = Serial.readStringUntil('\n');
    command.trim();

    if (command == "STATE:OPEN") {
      windowServo.write(90);
    }
    if (command == "STATE:CLOSED") {
      windowServo.write(0);
    }
  }
  
  if (millis() - lastSend >= 2000) {
    float temperature = dht.readTemperature();

    if(!isnan(temperature)) {
      Serial.print("TEMP:");
      Serial.println(temperature, 1);
    }

    lastSend = millis();
  }
}