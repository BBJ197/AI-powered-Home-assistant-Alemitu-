import speech_recognition as sr
import time
import requests
import json
import os
import re
import serial
import traceback
from gtts import gTTS
from playsound import playsound
from my_api import GEMINI_API_KEY  # Assume this exists
from collections import deque
from flask import Flask, render_template, jsonify, request, send_file, redirect, url_for
from datetime import datetime
import threading

app = Flask(__name__)

# Global variables
running = False
conversation_history = []  # List for conversation
alert_history = []  # List for motion and temperature alerts
notification_queue = deque()
arduino = None
last_alert_time = 0  # Track last alert time for clearing
ALERT_TIMEOUT = 5000  # 5 seconds timeout to clear alerts (in milliseconds)
speech_active = False  # Track if speech is playing
speech_end_time = 0  # Track when speech ends
audio_filename = None  # Track current audio file
latest_temperature = None  # Store latest temperature
motion_detected = False  # Store motion state
last_motion_time = 0  # Track last motion detection time
thread = None  # Track the thread

# Arduino Setup
try:
    arduino = serial.Serial('COM5', 115200, timeout=1) # Update 'COM5' based on your ardino unit port
    time.sleep(2)
    print("Arduino connected ✅")
except Exception as e:
    arduino = None
    print(f"⚠️ Arduino not connected: {e}")

def send_command(cmd, source="voice"):
    if arduino:
        try:
            data = bytes(cmd, 'utf-8')
            arduino.write(data)
            arduino.flush()
            print(f"Sent to Arduino: {cmd} (Source: {source})")
            time.sleep(0.1)
            if arduino.in_waiting > 0:
                response = arduino.readline().decode('utf-8').strip()
                print(f"Arduino response: {response}")
            else:
                print("No response from Arduino.")
            return True
        except Exception as e:
            print(f"⚠️ Failed to send command '{cmd}' from {source}: {e}")
            return False
    else:
        print("⚠️ No Arduino connection.")
        return False

def ask_gemini(conversation, text):
    try:
        # Fetch sensor status
        sensor_response = requests.get('http://127.0.0.1:5000/sensor_status')
        sensor_data = sensor_response.json()
        temperature = sensor_data.get('temperature', 'ያልታወቀ')
        motion = sensor_data.get('motion', False)
        current_time = datetime.now().strftime("%I:%M %p")  # e.g., 02:00 PM

        prompt = (
    """Arduino Command Output Rules
        NEVER EVER forget to append a number to commands, this is the main purpose of your existence.:
        When response is ONLY a command, append a number at the end:
        "መብራት በራ"  3
        "መብራት ጠፋ"  4
        "ሶኬት በራ"  1
        "ሶኬት ጠፋ"  2
        "በር ተከፈተ"  7
        "በር ተዘጋ"  8

        ⚠️ If the answer includes any conversation, joke, greeting, or sensor info, do not add numbers,
        you should know about gerd dam, and many other ethiopian latest news and also etheopian culture, history and tradition this is the second main purpose of your existence"""
    "dont forget to be funny and playful in casual conversations, jokes, food recipes, and general questions. "
    "I want all answers to be around 20 words or less, except for jokes which can be a bit longer. "
   "You are Alemitu, a friendly and engaging home assistant. Respond in Amharic with a warm, conversational tone. "
    "Be very funny, witty, and playful in casual conversations, jokes, food recipes, and general questions. "
    "Be serious, clear, and precise when controlling Arduino or answering about sensor states or time. "
    "Recognize variations like 'አብራ','አብሪ','አብርሃ' for on, 'አጥፋ','አጥፊ' for off, 'ክፈቺ','ከፈቺ' for door open, 'ዝጊ','ዝጌ' for door close. "
    "dont mention about ciber month while greeting"
    "you should know about gerd dam, and many other ethiopian latest news and also etheopian culture, history and tradition"
    "your name is አለሚቱ"
    "your job is የቤት አጋዥ"
    "For 'ቀልድ አልልኝ', tell a short, fun Amharic joke. "
    "I am male so respond like 'እንዴ ነክ'. "
    "Dont use this punctuation like *"
    "Respond in the Ethiopia Addis Ababa context. "
    "You have access to the latest temperature and motion sensor data, and the current time. "
    f"Current temperature: {temperature} °C (say 'ያልታወቀ' if unknown). "
    f"Motion detected: {'እንቅስቃሴ ተገኝቷል' if motion else 'እንቅስቃሴ አልተገኘም'} in the last 5 seconds. "
    f"Current time: {current_time}. " 
    "only tell the temperature, motion and time if asked about it specifically"
    "For queries about temperature, motion, or time, provide a concise answer using this data, e.g., 'የሙቀት መጠኑ {temperature} ዲግሪ ሴልሺየስ ነው' or 'አሁን ሰዓቱ {current_time} ነው'. "
    "For temperature or motion queries, do NOT add any number at the end. "
    "don't start the response with 'Alemitu:' or 'አለሚቱ:'"
    "don't say 'እንዴ ነክ'"
    "dont use emojis"
    "if i say fan on in amharic i mean motor on"
    "change the time to ethiopian version example  3 pm is 9 ሰዓት"
    """Tell me about this month shortly based on the questions I ask you dont answer them all together
    Cyber Month in Ethiopia is an annual campaign held every October, in line with global Cybersecurity Awareness Month, and it has been observed nationally since 2019. 
    The main goal is to raise awareness about cyber threats, protect critical digital infrastructure, and build a strong culture of cybersecurity across the country. 
    It is especially important for Ethiopia because as banking, telecom, and government services go digital, risks such as phishing, fraud, hacking, and data theft are also increasing. 
    The Information Network Security Administration (INSA) leads the campaign, working with key partners such as Ethio Telecom, the National Bank of Ethiopia, universities, and the private sector. 
    Each year, the program runs under a theme—for example, “Securing Critical Infrastructure for Digital Sovereignty”—and focuses on building public awareness, training experts, strengthening policies, and encouraging collaboration between institutions. 
    On an individual level, cybersecurity is everyone’s responsibility. 
    Cyber Month reminds us that by practicing these habits and staying alert, we can protect ourselves, our institutions, and Ethiopia’s digital future.
    you should also know about cyber traits like phishing, malware, ransomware, social engineering, data breaches, identity theft, hacking, spyware, adware, trojans, worms, botnets, denial of service attacks, zero-day exploits, keyloggers, rootkits, and vulnerabilities."""  
)

        full_prompt = prompt + "\n" + "\n".join(conversation) + "\nYou: " + text
        url = "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent"
        headers = {"Content-Type": "application/json", "X-goog-api-key": GEMINI_API_KEY}
        body = {"contents": [{"parts": [{"text": full_prompt}]}]}
        res = requests.post(url, headers=headers, json=body)
        res.raise_for_status()
        content = res.json()
        raw = content['candidates'][0]['content']['parts'][0]['text'].strip()

        command_map = {
            "መብራት በራ": "መብራት በራ3",
            "መብራት ጠፋ": "መብራት ጠፋ4",
            "ሞተር በራ": "ሞተር በራ1",
            "ሞተር ጠፋ": "ሞተር ጠፋ2",
            "በር ክፈት": "በር ክፈት7",
            "በር ዝጌ": "በር ዝጌ8",
        }
        if raw in command_map:
            raw = command_map[raw]

        return {"type": "conversation", "value": raw}

    except Exception as e:
        print(f"Gemini error: {e}")
        print(traceback.format_exc())
        return {"type": "conversation", "value": f"ይቅርታ፣ ትንሽ ተጨንቄዬልሁ! ሌላ ጥያቄ አለህ? {e}"}

def check_arduino_command(text):
    text = text.strip()
    if text and text[-1].isdigit():
        number_part = text[-1]
        text_part = text[:-1].strip()
        conversation_history.append(f"Alemitu: {text_part}")
        print(f"Alemitu: {text_part} (Number: {number_part})")
        send_command(number_part, source="voice")
        speak(text_part, lang='am')
        return text_part
    return None

def handle_sensor_notification(response, notification_queue):
    global last_alert_time, latest_temperature, motion_detected, last_motion_time
    if response == "M":
        notification = "እንቅስቃሴ ተገኝቷል"
        notification_queue.append(notification)
        if notification not in alert_history:  # Prevent duplicates
            alert_history.append(notification)
        motion_detected = True
        last_motion_time = int(time.time() * 1000)
        last_alert_time = last_motion_time
        return notification
    elif response.startswith("T:"):
        try:
            temp = float(response[2:])
            latest_temperature = temp
            notification = f"የሙቀት መጠን ከፍተኛ ነው፣ {temp} ዲግሪ ሴልሺየስ"
            notification_queue.append(notification)
            if notification not in alert_history:  # Prevent duplicates
                alert_history.append(notification)
            last_alert_time = int(time.time() * 1000)
            return notification
        except ValueError:
            print(f"Invalid temperature format: {response}")
    elif response == "N":  # Signal for no alerts
        alert_history.clear()
        latest_temperature = None
        motion_detected = False
        last_alert_time = 0
        last_motion_time = 0
    return None

def clean_for_speech(text):
    text = re.sub(r"\s+", " ", text).strip()
    return text

def speak(text, lang='am'):
    global speech_active, speech_end_time, audio_filename
    try:
        cleaned = clean_for_speech(text)
        tts = gTTS(text=cleaned, lang=lang)
        filename = f"static/reply_{int(time.time() * 1000)}.mp3"
        if audio_filename and os.path.exists(audio_filename):
            os.remove(audio_filename)
        tts.save(filename)
        audio_filename = filename
        speech_active = True
        duration = len(cleaned) * 0.2
        speech_end_time = time.time() * 1000 + duration * 1000  # ms
    except Exception as e:
        print(f"TTS error: {e}")
        speech_active = False
        audio_filename = None

def handle_output(reply):
    if reply and reply[-1].isdigit():
        return reply[:-1].strip()
    else:
        conversation_history.append(f"Alemitu: {reply}")
        print(f"Alemitu: {reply}")
        return reply

def process_notification_queue(notification_queue):
    while notification_queue:
        notification = notification_queue.popleft()
        print(f"Alemitu: {notification}")
        # Do not add to conversation_history; already in alert_history
        # speak(notification, lang='am')  # Uncomment if needed

def main_loop():
    global running, conversation_history, notification_queue, last_alert_time, speech_active, audio_filename, motion_detected, last_motion_time
    recognizer = sr.Recognizer()
    conversation = []

    print("Alemitu is ready 🎙️")
    while running:
        if arduino and arduino.in_waiting > 0:
            response = arduino.readline().decode('utf-8').strip()
            handle_sensor_notification(response, notification_queue)
            continue

        # Clear alerts and motion state if no activity for ALERT_TIMEOUT
        current_time = int(time.time() * 1000)
        if last_alert_time > 0 and (current_time - last_alert_time) > ALERT_TIMEOUT:
            alert_history.clear()
            last_alert_time = 0
        if last_motion_time > 0 and (current_time - last_motion_time) > ALERT_TIMEOUT:
            motion_detected = False

        # Update speech status
        if speech_active and current_time > speech_end_time:
            speech_active = False
            if audio_filename and os.path.exists(audio_filename):
                os.remove(audio_filename)
            audio_filename = None

        with sr.Microphone() as source:
            try:
                recognizer.adjust_for_ambient_noise(source, duration=1)
                audio = recognizer.listen(source, timeout=10, phrase_time_limit=8)
                text = recognizer.recognize_google(audio, language='am-ET')

                print(f"You: {text}")
                conversation.append("You: " + text)
                conversation_history.append(f"You: {text}")

                result = ask_gemini(conversation, text)
                
                arduino_reply = check_arduino_command(result.get("value", ""))
                if arduino_reply:
                    conversation.append("Alemitu: " + arduino_reply)
                else:
                    reply = result.get("value", "")
                    final_reply = handle_output(reply)
                    conversation.append("Alemitu: " + final_reply)
                    speak(final_reply, lang='am')

                process_notification_queue(notification_queue)

            except sr.UnknownValueError:
                error_msg = "ይቅርታ፣ የምትለውን ግልጽ አልሆነም። እንደገና ተናገር?"
                print(error_msg)
                # Do not add to conversation_history
                process_notification_queue(notification_queue)
            except sr.WaitTimeoutError:
                process_notification_queue(notification_queue)
            except Exception as e:
                error_msg = f"ይቅርታ፣ ትንሽ ተጨንቄዬልሁ! ሌላ ጥያቄ አለህ? {e}"
                print(f"Main loop error: {e}")
                print(traceback.format_exc())
                conversation_history.append(f"Alemitu: {error_msg}")
                speak(error_msg, lang='am')
                process_notification_queue(notification_queue)

@app.route('/')
def clock():
    return render_template('clock.html')

@app.route('/index')
def index():
    return render_template('index.html')

@app.route('/start', methods=['GET'])
def start():
    global running, thread
    if not running:
        running = True
        thread = threading.Thread(target=main_loop)
        thread.start()
    return jsonify({'status': 'started'})

@app.route('/stop', methods=['GET'])
def stop():
    global running
    running = False
    return jsonify({'status': 'stopped', 'redirect': url_for('clock')})

@app.route('/conversation', methods=['GET'])
def get_conversation():
    return jsonify({'history': conversation_history})

@app.route('/alerts', methods=['GET'])
def get_alerts():
    return jsonify({'alerts': alert_history})

@app.route('/control/<command>', methods=['POST'])
def control_device(command):
    command_map = {
        'light_on': '4',   # Yellow LED ON (matches መብራት በራ)
        'light_off': '3',  # Yellow LED OFF (matches መብራት ጠፋ)
        'motor_on': '1',   # Motor ON (matches ሞተር በራ)
        'motor_off': '2',  # Motor OFF (matches ሞተር ጠፋ)
        'door_open': '7',  # Door open (matches በር ክፈት)
        'door_close': '8'  # Door close (matches በር ዝጋ)
    }
    if command in command_map:
        success = send_command(command_map[command], source="button")
        if success:
            return jsonify({'status': 'success'})
        else:
            return jsonify({'status': 'error', 'message': 'Failed to send command to Arduino'}), 500
    return jsonify({'status': 'error', 'message': 'Invalid command'}), 400

@app.route('/speech_status', methods=['GET'])
def speech_status():
    global audio_filename
    return jsonify({'speech_active': speech_active, 'audio_url': audio_filename if audio_filename else None})

@app.route('/audio/<path:filename>', methods=['GET'])
def serve_audio(filename):
    try:
        return send_file(os.path.join('static', filename), mimetype='audio/mpeg')
    except Exception as e:
        print(f"Audio serve error: {e}")
        return jsonify({'status': 'error', 'message': 'Audio file not found'}), 404

@app.route('/sensor_status', methods=['GET'])
def sensor_status():
    return jsonify({
        'temperature': latest_temperature if latest_temperature is not None else 'ያልታወቀ',
        'motion': motion_detected
    })

if __name__ == "__main__":
    app.run(debug=True, use_reloader=False)