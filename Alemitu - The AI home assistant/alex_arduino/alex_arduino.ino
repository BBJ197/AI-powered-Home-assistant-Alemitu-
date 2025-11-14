#include <Servo.h>
#include <DHT.h>

// Pin definitions
const int GREEN_LED = 5;
const int YELLOW_LED = 6;
const int RED_LED = 7;
const int SERVO_PIN = 9;
const int PIR_PIN = 8;       // Motion sensor pin
const int DHT_PIN = 10;      // DHT sensor pin
const int BLINK_LED = 3;    // New LED for motion and temp alerts

// DHT sensor setup
#define DHTTYPE DHT11        // Use DHT11 (or DHT22 if applicable)
DHT dht(DHT_PIN, DHTTYPE);

// Servo object
Servo doorServo;

// Temperature threshold (in Celsius)
const float TEMP_THRESHOLD = 23.2; // From your previous request

// Variables for motion detection
unsigned long lastMotionTime = 0;
const unsigned long MOTION_COOLDOWN = 500; // 2 seconds cooldown for faster notifications

// Variables for temperature notification
unsigned long lastTempNotificationTime = 0;
const unsigned long TEMP_COOLDOWN = 1000; // 30 seconds cooldown

// Variables for LED blinking
unsigned long lastBlinkTime = 0;
const unsigned long BLINK_INTERVAL = 1000; // Blink every 500ms
bool blinkState = false;
bool shouldBlink = false;

void setup() {
  Serial.begin(115200); // High baud rate for faster communication
  while (!Serial) {}  // Wait for serial connection
  
  // Initialize pins
  pinMode(GREEN_LED, OUTPUT);
  pinMode(YELLOW_LED, OUTPUT);
  pinMode(RED_LED, OUTPUT);
  pinMode(BLINK_LED, OUTPUT);  // Initialize new LED pin
  pinMode(PIR_PIN, INPUT);
  doorServo.attach(SERVO_PIN);
  dht.begin();
  
  // Initial state
  digitalWrite(GREEN_LED, HIGH);
  digitalWrite(YELLOW_LED, HIGH);
  digitalWrite(RED_LED, LOW);
  digitalWrite(BLINK_LED, LOW);  // Initialize blink LED to OFF
  doorServo.write(20);  // Door closed
  
 
  
  Serial.println("Arduino Ready");
}

void processCommand(char command) {
  Serial.print("Received: ");
  Serial.println(command);
  
  switch (command) {
    case '2':
      digitalWrite(GREEN_LED, HIGH);
      Serial.println("Green LED turned ON");
      break;
    case '1':
      digitalWrite(GREEN_LED, LOW);
      Serial.println("Green LED turned OFF");
      break;
    case '4':
      digitalWrite(YELLOW_LED, HIGH);
      Serial.println("Yellow LED turned ON");
      break;
    case '3':
      digitalWrite(YELLOW_LED, LOW);
      Serial.println("Yellow LED turned OFF");
      break;
    case '5':
      digitalWrite(RED_LED, HIGH);
      Serial.println("Red LED turned ON");
      break;
    case '6':
      digitalWrite(RED_LED, LOW);
      Serial.println("Red LED turned OFF");
      break;
    case '7':
      doorServo.write(80);
      Serial.println("Door opened");
      break;
    case '8':
      doorServo.write(20);
      Serial.println("Door closed");
      break;
    case '9':
      digitalWrite(GREEN_LED, HIGH);
      digitalWrite(YELLOW_LED, HIGH);
      digitalWrite(RED_LED, HIGH);
      Serial.println("All LEDs turned ON");
      break;
    case '0':
      digitalWrite(GREEN_LED, LOW);
      digitalWrite(YELLOW_LED, LOW);
      digitalWrite(RED_LED, LOW);
      Serial.println("All LEDs turned OFF");
      break;
    default:
      Serial.print("Unknown command: ");
      Serial.println(command);
      break;
  }
}

void handleBlinkLED() {
  if (shouldBlink) {
    unsigned long currentTime = millis();
    if (currentTime - lastBlinkTime >= BLINK_INTERVAL) {
      blinkState = !blinkState;
      digitalWrite(BLINK_LED, blinkState ? HIGH : LOW);
      lastBlinkTime = currentTime;
    }
  } else {
    digitalWrite(BLINK_LED, LOW);  // Ensure LED is off when not blinking
    blinkState = false;
  }
}

void checkSensors() {
  // Check motion sensor
  if (digitalRead(PIR_PIN) == HIGH) {
    unsigned long currentTime = millis();
    if (currentTime - lastMotionTime > MOTION_COOLDOWN) {
      Serial.println("M"); // Send motion detection signal
      lastMotionTime = currentTime;
      shouldBlink = true;  // Start blinking for motion
    }
  } else {
    // Stop blinking if no motion for cooldown period
    if (millis() - lastMotionTime > MOTION_COOLDOWN) {
      shouldBlink = false;
    }
  }

  // Check temperature
  unsigned long currentTime = millis();
  if (currentTime - lastTempNotificationTime > TEMP_COOLDOWN) {
    float temp = dht.readTemperature();
    if (!isnan(temp) && temp > TEMP_THRESHOLD) {
      Serial.print("T:");
      Serial.println(temp); // Send temperature alert with value
      lastTempNotificationTime = currentTime;
      shouldBlink = true;  // Start blinking for high temperature
    }
  } else {
    // Stop blinking if temperature check is in cooldown
    if (millis() - lastTempNotificationTime > TEMP_COOLDOWN) {
      shouldBlink = false;
    }
  }
}                            

void loop() {
  // Process incoming commands
  while (Serial.available() > 0) { // Process all available bytes
    char command = Serial.read();
    processCommand(command);
  }

  // Check sensors periodically
  checkSensors();
  
  // Handle LED blinking
  handleBlinkLED();
  
  delay(100);  // Reduced delay for smoother blinking
}