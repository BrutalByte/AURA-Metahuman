import sys
import os
import yaml
import requests
import json
from PyQt6.QtWidgets import QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton
from PyQt6.QtCore import Qt, QUrl, QTimer, QFile, QTextStream
from PyQt6.QtWebEngineWidgets import QWebEngineView
from PyQt6.QtGui import QIcon

class AuraDesktop(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('AURA Desktop')
        self.setGeometry(100, 100, 1200, 800)
        
        # Create main widget and layout
        main_widget = QWidget()
        self.setCentralWidget(main_widget)
        layout = QHBoxLayout(main_widget)
        
        # Left panel for chat and controls
        left_panel = QWidget()
        left_layout = QVBoxLayout(left_panel)
        
        # Chat history area (using QWebEngineView for rich text display)
        self.chat_view = QWebEngineView()
        chat_html_path = os.path.join(os.path.dirname(__file__), 'gui', 'chat.html')
        self.chat_view.setUrl(QUrl.fromLocalFile(chat_html_path))
        left_layout.addWidget(self.chat_view)
        
        # Input area
        input_widget = QWidget()
        input_layout = QHBoxLayout(input_widget)
        self.message_input = QLineEdit()
        self.message_input.setPlaceholderText('Type your message here...')
        self.send_button = QPushButton('Send')
        input_layout.addWidget(self.message_input)
        input_layout.addWidget(self.send_button)
        left_layout.addWidget(input_widget)
        
        # Service status display
        self.service_status_widget = QWidget()
        self.service_status_layout = QHBoxLayout(self.service_status_widget)
        self.service_status_layout.setContentsMargins(0, 0, 0, 0)
        self.service_status_labels = {}
        left_layout.addWidget(self.service_status_widget)
        
        # Right panel for knowledge graph visualization
        right_panel = QWidget()
        right_layout = QVBoxLayout(right_panel)
        
        # Graph view (using QWebEngineView for Neo4j Browser integration)
        self.graph_view = QWebEngineView()
        self.graph_view.setUrl(QUrl(f'http://localhost:7474'))
        right_layout.addWidget(self.graph_view)
        
        # Add panels to main layout
        layout.addWidget(left_panel)
        layout.addWidget(right_panel)
        layout.setStretch(0, 40)  # Left panel takes 40% of width
        layout.setStretch(1, 60)  # Right panel takes 60% of width
        
        # Connect signals
        self.send_button.clicked.connect(self.send_message)
        self.message_input.returnPressed.connect(self.send_message)
        
        # Load config
        self.config = self.load_config()
        
        # Initialize services status
        self.service_status = {}
        self.check_services()
        
        # Timer to periodically check services
        self.service_check_timer = QTimer(self)
        self.service_check_timer.timeout.connect(self.check_services)
        self.service_check_timer.start(30000) # Check every 30 seconds
    
    def load_config(self):
        """Load desktop configuration from YAML file"""
        config_path = os.path.join(os.path.dirname(__file__), 'config', 'desktop_config.yaml')
        try:
            with open(config_path, 'r') as f:
                return yaml.safe_load(f)
        except FileNotFoundError:
            print('Error: desktop_config.yaml not found.')
            return None
        except yaml.YAMLError as e:
            print(f'Error parsing desktop_config.yaml: {e}')
            return None

    def check_services(self):
        """Check if required services are running and update status display"""
        if not self.config or 'services' not in self.config:
            return

        services = self.config['services']
        
        # Clear existing labels
        for i in reversed(range(self.service_status_layout.count())):
            widget = self.service_status_layout.itemAt(i).widget()
            if widget is not None:
                widget.setParent(None)

        for service_name, service_info in services.items():
            address = service_info.get('address')
            if not address:
                continue

            health_endpoint = service_info.get('health_endpoint', '/health')
            
            status_label = QLabel(f'{service_name.capitalize()}: ')
            status_indicator = QLabel('●') # Unicode circle for status
            status_indicator.setStyleSheet('font-size: 1.2em;')

            try:
                response = requests.get(f'http://{address}{health_endpoint}', timeout=2)
                if response.status_code == 200:
                    self.service_status[service_name] = 'Online'
                    status_indicator.setStyleSheet('color: #00FF00; font-size: 1.2em;') # Green
                else:
                    self.service_status[service_name] = 'Offline'
                    status_indicator.setStyleSheet('color: #FF0000; font-size: 1.2em;') # Red
            except requests.exceptions.RequestException:
                self.service_status[service_name] = 'Offline'
                status_indicator.setStyleSheet('color: #FF0000; font-size: 1.2em;') # Red
            
            self.service_status_layout.addWidget(status_label)
            self.service_status_layout.addWidget(status_indicator)
            self.service_status_labels[service_name] = (status_label, status_indicator)
        
        self.service_status_layout.addStretch(1) # Push items to left

    def send_message(self):
        """Handle sending messages"""
        message = self.message_input.text()
        if not message:
            return

        self.message_input.clear()
        self.add_message_to_chat('You', message)

        if not self.config or 'services' not in self.config:
            self.add_message_to_chat('AURA', 'Error: Service configuration not found.')
            return

        llm_service_address = self.config['services'].get('llm', {}).get('address')
        llm_model = self.config['services'].get('llm', {}).get('model')
        if not llm_service_address or not llm_model:
            self.add_message_to_chat('AURA', 'Error: LLM service address or model not configured.')
            return

        try:
            response = requests.post(
                f'http://{llm_service_address}/v1/chat/completions',
                json={
                    "model": llm_model,
                    "messages": [{"role": "user", "content": message}]
                },
                timeout=30
            )
            response.raise_for_status()
            response_data = response.json()
            aura_response = response_data['choices'][0]['message']['content']
            self.add_message_to_chat('AURA', aura_response)
        except requests.exceptions.RequestException as e:
            self.add_message_to_chat('AURA', f'Error communicating with LLM service: {e}')
        except (KeyError, IndexError) as e:
            self.add_message_to_chat('AURA', f'Error parsing LLM service response: {e}')

    def add_message_to_chat(self, sender, message):
        """Add a message to the chat view using JavaScript in the QWebEngineView"""
        # Escape single quotes in message to prevent JavaScript errors
        escaped_message = message.replace("'", "\\'")
        self.chat_view.page().runJavaScript(
            f"addMessage('{sender}', '{escaped_message}');"
        )

def main():
    app = QApplication(sys.argv)
    window = AuraDesktop()
    window.show()
    sys.exit(app.exec())

if __name__ == '__main__':
    main()
