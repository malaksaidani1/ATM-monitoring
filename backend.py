from flask import Flask, render_template_string
from flask_socketio import SocketIO
from ultralytics import YOLO
import cv2
import time


app = Flask(__name__)
socketio = SocketIO(app, cors_allowed_origins="*")


# Load the YOLO model
model = YOLO("best.pt")


# ATM configuration
atm_config = {
    "ATM1": {
        "video_source": "http://192.168.1.70:8080/video",
        "location": {"lat": 36.752887, "lng": 3.042048}
    }}


task_flags = {atm_id: False for atm_id in atm_config}


HTML_TEMPLATE = """
<!DOCTYPE html>
<html>
<head>
    <title>ATM Monitoring System</title>
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <link rel="stylesheet" href="https://unpkg.com/leaflet@1.7.1/dist/leaflet.css" />
    <script src="https://cdn.socket.io/4.5.4/socket.io.js"></script>
    <script src="https://unpkg.com/leaflet@1.7.1/dist/leaflet.js"></script>
    <style>
        body { font-family: Arial, sans-serif; margin: 0; padding: 0; }
        .header { background: #007aff; color: white; padding: 20px; text-align: center; }
        .tabs { display: flex; background: #f2f2f2; }
        .tab { flex: 1; padding: 15px; text-align: center; cursor: pointer; }
        .active-tab { background: #007aff; color: white; }
        #map { height: 70vh; width: 100%; }
        #list-view { padding: 20px; display: none; }
        .atm-item { display: flex; align-items: center; padding: 15px; margin-bottom: 10px;
                background: #f8f8f8; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); }
        .status-indicator { width: 20px; height: 20px; border-radius: 50%; margin-right: 15px; }
        .status-green { background: #4CAF50; }
        .status-orange { background: #FF9800; }
        .status-red { background: #F44336; }
        .count-badge { background: #607D8B; color: white; padding: 3px 8px; border-radius: 10px;
                    font-size: 0.8em; margin-left: auto; }
    </style>
</head>
<body>
    <div class="header">
        <h1>ATM Monitoring System</h1>
    </div>

    <div class="tabs">
        <div class="tab active-tab" data-tab="map">Map View</div>
        <div class="tab" data-tab="list">List View</div>
    </div>

    <div id="map-view">
        <div id="map"></div>
    </div>

    <div id="list-view">
        <div id="atm-list"></div>
    </div>

    <script>
        let atmData = {};
        let map;
        const atmConfig = {
            "ATM1": {
                "location": {"lat": 36.752887, "lng": 3.042048}
            }
        };

        document.addEventListener('DOMContentLoaded', () => {
            map = L.map('map').setView([36.7525, 3.042], 13);
            L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png').addTo(map);

            const socket = io();

            socket.on('connect', () => console.log('Connected to server'));
            socket.on('people_count', updateATMData);

            document.querySelectorAll('.tab').forEach(tab => {
                tab.addEventListener('click', (event) => {
                    const tabName = event.target.getAttribute('data-tab');
                    showTab(tabName);
                });
            });

            showTab('map');
        });

        function showTab(tabName) {
            document.getElementById('map-view').style.display = tabName === 'map' ? 'block' : 'none';
            document.getElementById('list-view').style.display = tabName === 'list' ? 'block' : 'none';
            document.querySelectorAll('.tab').forEach(tab => {
                tab.classList.toggle('active-tab', tab.getAttribute('data-tab') === tabName);
            });
        }

        function updateATMData(data) {
            console.log('Received data:', data);
            atmData = data;
            updateMap();
            updateList();
        }

        function updateMap() {
            map.eachLayer(layer => {
                if (layer instanceof L.Marker) {
                    map.removeLayer(layer);
                }
            });

            for (const [atmId, count] of Object.entries(atmData)) {
                const config = atmConfig[atmId];
                if (config) {
                    const status = getStatus(count);
                    const icon = L.divIcon({
                        html: `<img src="/static/atm-${status}.png" style="width:40px;height:40px;">`,
                        className: 'atm-marker',
                        iconSize: [40, 40],
                        iconAnchor: [20, 40]
                    });

                    L.marker([config.location.lat, config.location.lng], { icon: icon })
                        .addTo(map)
                        .bindPopup(`
                            <b>${atmId}</b><br>
                            People: ${count}<br>
                        `);
                }
            }
        }

        function updateList() {
            const listContainer = document.getElementById('atm-list');
            listContainer.innerHTML = '';

            if (Object.keys(atmData).length === 0) {
                listContainer.innerHTML = '<div style="padding: 20px; text-align: center;">No ATM data available</div>';
                return;
            }

            for (const [atmId, count] of Object.entries(atmData)) {
                const status = getStatus(count);
                const item = document.createElement('div');
                item.className = 'atm-item';
                item.innerHTML = `
                    <div class="status-indicator status-${status}"></div>
                    <div style="flex: 1">${atmId}</div>
                    <div class="count-badge">${count} people</div>
                `;
                item.onclick = () => alert(`
                    ATM: ${atmId}
                    People Count: ${count}
                    Status: ${status.toUpperCase()}
                `);
                listContainer.appendChild(item);
            }
        }

        function getStatus(count) {
            if (count < 5) return 'green';
            if (count < 10) return 'orange';
            return 'red';
        }

        function getStatusColor(status) {
            return {
                'green': '#4CAF50',
                'orange': '#FF9800',
                'red': '#F44336'
            }[status];
        }
    </script>
</body>
</html>
"""


def process_video(atm_id, source, results_dict):
    cap = cv2.VideoCapture(source)
    if not cap.isOpened():
        print(f"Error: Could not open video stream for {atm_id}")
        return


    try:
        while task_flags.get(atm_id, False):
            ret, frame = cap.read()
            frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            if not ret:
                print(f"Failed to grab frame from {atm_id}")
                break


            # Run YOLO inference
            results = model(frame_rgb)
            person_count = sum(1 for box in results[0].boxes if int(box.cls[0]) == 0)
            results_dict[atm_id] = person_count
            socketio.emit('people_count', {
    'ATM1': person_count,  # Explicit key-value format
    'ATM2': 0              # Example second ATM
})
            # Throttle processing
            time.sleep(0.1)
    finally:
        cap.release()
        print(f"Stopped processing for {atm_id}")


@app.route('/')
def index():
    return render_template_string(HTML_TEMPLATE, atm_config=atm_config)


@socketio.on('connect')
def handle_connect():
    print("Browser connected - starting video processing")
    for atm_id in atm_config:
        if not task_flags.get(atm_id, False):
            task_flags[atm_id] = True
            socketio.start_background_task(
                process_video,
                atm_id,
                atm_config[atm_id]["video_source"],
                {atm_id: 0}
            )


@socketio.on('disconnect')
def handle_disconnect():
    print("Browser disconnected - stopping processing")
    for atm_id in task_flags:
        task_flags[atm_id] = False


if __name__ == '__main__':
    socketio.run(app, host='0.0.0.0', port=5000, debug=True)

