const lightBtn = document.getElementById('light-btn');
const motorBtn = document.getElementById('motor-btn');
const doorBtn = document.getElementById('door-btn');
const visualizer = document.querySelector('.visualizer');
const bars = document.querySelectorAll('.bar');
const audioElement = document.getElementById('speech-audio');
const mouth = document.querySelector('.mouth');

// Web Audio API setup
let audioContext = null;
let analyser = null;
let dataArray = null;

function setupAudioAnalyzer() {
    if (!audioContext) {
        audioContext = new (window.AudioContext || window.webkitAudioContext)();
        analyser = audioContext.createAnalyser();
        analyser.fftSize = 256;
        dataArray = new Uint8Array(analyser.frequencyBinCount);
        const source = audioContext.createMediaElementSource(audioElement);
        source.connect(analyser);
        analyser.connect(audioContext.destination);
    }
}

function updateVisualizer() {
    if (!analyser) return;
    analyser.getByteFrequencyData(dataArray);
    let avg = 0;
    bars.forEach((bar, index) => {
        const value = dataArray[index * 2] || 0; // Sample every other bin
        const height = (value / 255) * 50 + 10; // Scale to 10-60px
        bar.style.height = `${height}px`;
        avg += value;
    });
    avg /= bars.length;
    const mouthHeight = (avg / 255) * 20 + 5; // Scale mouth 5-25px
    mouth.style.height = `${mouthHeight}px`;
    if (audioElement.paused) {
        visualizer.classList.remove('active');
        bars.forEach(bar => bar.style.height = '10px');
        mouth.style.height = '5px';
    } else {
        visualizer.classList.add('active');
        requestAnimationFrame(updateVisualizer);
    }
}

function toggleButton(button, commandOn, commandOff) {
    const isOn = button.classList.contains('toggled');
    const command = isOn ? commandOff : commandOn;
    fetch(`/control/${command}`, { method: 'POST' })
        .then(res => res.json())
        .then(data => {
            if (data.status === 'success') {
                console.log(`Command ${command} executed`);
                button.classList.toggle('toggled');
                if (button.id === 'light-btn') {
                    button.textContent = isOn ? 'መብራት ጠፋ' : 'መብራት በራ';
                } else if (button.id === 'motor-btn') {
                    button.textContent = isOn ? 'ሞተር ጠፋ' : 'ሞተር በራ';
                } else if (button.id === 'door-btn') {
                    button.textContent = isOn ? 'በር ዝጋ' : 'በር ክፈት';
                }
            } else {
                console.error(`Command ${command} failed: ${data.message}`);
                alert(`ስህተት: ${data.message}`);
            }
        })
        .catch(err => {
            console.error(`Control error for ${command}:`, err);
            alert(`ስህተት በመላክ ላይ: ${command}`);
        });
}

if (lightBtn) lightBtn.onclick = () => toggleButton(lightBtn, 'light_on', 'light_off');
if (motorBtn) motorBtn.onclick = () => toggleButton(motorBtn, 'motor_on', 'motor_off');
if (doorBtn) doorBtn.onclick = () => toggleButton(doorBtn, 'door_open', 'door_close');