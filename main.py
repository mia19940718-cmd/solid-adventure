import threading
import socket
import json
import time
import asyncio
import platform
import os
from kivy.app import App
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.button import Button
from kivy.uix.textinput import TextInput
from kivy.clock import Clock
from kivy.utils import platform as kivy_platform

# Global state
SERVER_IP = None
SERVER_PORT = 8765
DEVICE_ID = None

def get_device_info():
    info = {
        "model": platform.machine(),
        "system": platform.system(),
        "release": platform.release(),
        "width": 1080, # Placeholder
        "height": 1920
    }
    # Android specific checks (using pyjnius if available)
    if kivy_platform == 'android':
        try:
            from jnius import autoclass
            Build = autoclass('android.os.Build')
            info['model'] = Build.MODEL
            info['brand'] = Build.BRAND
            info['device'] = Build.DEVICE
        except:
            pass
    return info

class MobileClientApp(App):
    def build(self):
        self.layout = BoxLayout(orientation='vertical', padding=20, spacing=10)
        
        self.status_label = Label(text="等待连接...\nWaiting for connection...", halign='center')
        self.layout.add_widget(self.status_label)
        
        self.ip_input = TextInput(text='', hint_text='Manually enter Server IP', multiline=False, size_hint_y=None, height=50)
        self.layout.add_widget(self.ip_input)
        
        self.connect_btn = Button(text="Connect Manually", size_hint_y=None, height=50)
        self.connect_btn.bind(on_press=self.manual_connect)
        self.layout.add_widget(self.connect_btn)
        
        return self.layout

    def on_start(self):
        global DEVICE_ID
        # Generate a semi-persistent ID
        DEVICE_ID = str(int(time.time() * 1000)) 
        
        # Start UDP Listener
        self.udp_thread = threading.Thread(target=self.udp_listener, daemon=True)
        self.udp_thread.start()
        
        # Start WebSocket Loop in a thread
        self.ws_thread = threading.Thread(target=self.start_ws_loop, daemon=True)
        self.ws_thread.start()

    def update_status(self, text):
        Clock.schedule_once(lambda dt: setattr(self.status_label, 'text', text))

    def udp_listener(self):
        self.update_status("正在监听广播 (Listening UDP)...")
        udp_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        udp_sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        udp_sock.bind(('0.0.0.0', 9999)) # Listen on 9999
        
        while True:
            try:
                data, addr = udp_sock.recvfrom(1024)
                msg = data.decode('utf-8')
                if msg.startswith("PYREMOTE_SERVER:"):
                    # Format: PYREMOTE_SERVER:IP:PORT
                    parts = msg.split(":")
                    if len(parts) >= 2:
                        server_ip = parts[1]
                        server_port = parts[2] if len(parts) > 2 else 8765
                        self.connect_to_server(server_ip, int(server_port))
            except Exception as e:
                print(f"UDP Error: {e}")
                time.sleep(1)

    def manual_connect(self, instance):
        ip = self.ip_input.text.strip()
        if ip:
            self.connect_to_server(ip, 8765)

    def connect_to_server(self, ip, port):
        global SERVER_IP, SERVER_PORT
        if SERVER_IP == ip:
            return # Already trying or connected
        SERVER_IP = ip
        SERVER_PORT = port
        self.update_status(f"发现服务器: {ip}\nConnecting...")
        
        # Trigger async connection logic if needed
        # In this design, the ws_loop checks SERVER_IP variable

    def start_ws_loop(self):
        asyncio.run(self.ws_connect_loop())

    async def ws_connect_loop(self):
        import websockets
        while True:
            if SERVER_IP:
                uri = f"ws://{SERVER_IP}:{SERVER_PORT}"
                try:
                    async with websockets.connect(uri) as websocket:
                        self.update_status(f"已连接到 {SERVER_IP}\nConnected!")
                        
                        # Register
                        reg_msg = {
                            "type": "register",
                            "role": "mobile",
                            "device_id": DEVICE_ID,
                            "info": get_device_info()
                        }
                        await websocket.send(json.dumps(reg_msg))
                        
                        # Listen for messages
                        async for message in websocket:
                            data = json.loads(message)
                            print(f"Received: {data}")
                            # Handle commands here (e.g. show toast, vibrate)
                            
                except Exception as e:
                    self.update_status(f"连接断开 (Disconnected): {e}\nRetrying...")
                    await asyncio.sleep(3)
            else:
                await asyncio.sleep(1)

if __name__ == '__main__':
    MobileClientApp().run()
