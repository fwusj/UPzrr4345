import sys
import sqlite3
import serial
from datetime import datetime
from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QApplication, QMainWindow, QTableWidgetItem, QHeaderView
from interface import Ui_MainWindow

DB_NAME = "upr.db"
COM_PORT = "COM5"

def connect_db():
    return sqlite3.connect(DB_NAME)

def create_database():
    with connect_db() as conn:
        cur = conn.cursor()

        cur.execute("""
            CREATE TABLE IF NOT EXISTS settings (
                id INTEGER PRIMARY KEY,
                temperature_limit REAL NOT NULL,
                mode TEXT NOT NULL
            )
        """)

        cur.execute("""
            CREATE TABLE IF NOT EXISTS readings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                temperature REAL NOT NULL,
                mode TEXT NOT NULL,
                window_state TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
        """)

        cur.execute("""
            CREATE TABLE IF NOT EXISTS history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                action TEXT NOT NULL,
                reason TEXT NOT NULL,
                temperature REAL NOT NULL,
                created_at TEXT NOT NULL
            )
        """)

        cur.execute("""
            INSERT OR IGNORE INTO settings
            (id, temperature_limit, mode)
            VALUES (1, 27.0, 'Автоматический')
        """)

        conn.commit()

def get_settings():
    with connect_db() as conn:
        cur = conn.cursor()
        cur.execute("""
            SELECT temperature_limit, mode
            FROM settings
            WHERE id = 1
        """)
        return cur.fetchone()

def save_settings(limit, mode):
    with connect_db() as conn:
        conn.execute("""
            UPDATE settings
            SET temperature_limit = ?, mode = ?
            WHERE id = 1
        """, (limit, mode))

def save_reading(temperature, mode, state):
    with connect_db() as conn:
        conn.execute("""
            INSERT INTO readings
            (temperature, mode, window_state, created_at)
            VALUES (?, ?, ?, ?)
        """, (
            temperature,
            mode,
            state,
            str(datetime.now())
        ))

def save_action(action, reason, temperature):
    with connect_db() as conn:
        conn.execute("""
            INSERT INTO history
            (action, reason, temperature, created_at)
            VALUES (?, ?, ?, ?)
        """, (
            action,
            reason,
            temperature,
            str(datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
        ))

class MyForm(QMainWindow, Ui_MainWindow):
    def __init__(self):
        super().__init__()
        self.setupUi(self)

        self.temperature = 0.0
        self.state = "Закрыто"

        self.serial = serial.Serial(COM_PORT, 9600, timeout=0)
        self.serial_buffer = ""

        self.serial_timer = QTimer(self)
        self.serial_timer.timeout.connect(self.read_serial)
        self.serial_timer.start(100)

        QTimer.singleShot(2000, self.send_current_state)

        limit, mode = get_settings()
        self.tempSpin.setValue(limit)
        self.modeCombo.setCurrentText(mode)

        self.modeCombo.currentTextChanged.connect(self.change_mode)
        self.tempSpin.valueChanged.connect(self.change_limit)
        self.btnOpen.clicked.connect(self.open_window)
        self.btnClose.clicked.connect(self.close_window)

        self.update_controls()

        header = self.tableState.horizontalHeader()
        for col in range(0, 5):
            header.setSectionResizeMode(col, QHeaderView.ResizeMode.ResizeToContents)

        if self.current_mode() == "Автоматический":
            self.apply_automatic_mode()

        self.update_labels()
        self.show_statistics()
        self.statistics_timer = QTimer(self)
        self.statistics_timer.timeout.connect(self.show_statistics)
        self.statistics_timer.start(2000)

        self.statusbar.showMessage("Программа запущена.")

    def current_mode(self):
        return self.modeCombo.currentText()

    def read_serial(self):
        if self.serial.in_waiting:
            self.serial_buffer += self.serial.read(
                self.serial.in_waiting
            ).decode("utf-8", errors="ignore")

        while "\n" in self.serial_buffer:
            line, self.serial_buffer = self.serial_buffer.split("\n", 1)

            if line.startswith("TEMP:"):
                try:
                    self.temperature = float(line[5:])

                    if self.current_mode() == "Автоматический":
                        self.apply_automatic_mode()

                    self.update_labels()

                    save_reading(
                        self.temperature,
                        self.current_mode(),
                        self.state
                    )
                except ValueError:
                    pass

    def send_state(self, state):
        self.serial.write(f"STATE:{state}\n".encode())

    def send_current_state(self):
        state = "OPEN" if self.state == "Открыто" else "CLOSED"
        self.send_state(state)

    def current_limit(self):
        return self.tempSpin.value()

    def update_controls(self):
        manual = self.current_mode() == "Ручной"
        self.btnOpen.setEnabled(manual)
        self.btnClose.setEnabled(manual)

    def update_labels(self):
        self.tempValue.setText(f"{self.temperature:.1f} °C")
        self.windowValue.setText(self.state)

    def set_window_state(self, new_state, reason):
        if new_state == self.state:
            return

        self.state = new_state

        action = "Открытие" if new_state == "Открыто" else "Закрытие"

        state = "OPEN" if new_state == "Открыто" else "CLOSED"
        self.send_state(state)

        save_action(action, reason, self.temperature)
        self.update_labels()

        self.statusbar.showMessage(
            f"{action} окна. Температура: {self.temperature:.1f} °C",
            4000
        )

    def show_statistics(self):
        with connect_db() as conn:
            cur = conn.cursor()
            cur.execute("""
                SELECT id, action, reason, temperature, created_at
                FROM history
                ORDER BY id DESC
                LIMIT 10
            """)
            rows = cur.fetchall()

        self.tableState.setRowCount(len(rows))
        self.tableState.setColumnCount(5)
        self.tableState.setHorizontalHeaderLabels([
            "id", "Действие", "Причина", "Температура", "Время"
        ])

        for i, row in enumerate(rows):
            for j, value in enumerate(row):
                if j == 3:
                    value = f"{value} °C"

                self.tableState.setItem(
                    i, j, QTableWidgetItem(str(value))
                )

    def change_mode(self, mode):
        save_settings(self.current_limit(), mode)
        self.update_controls()

        if mode == "Автоматический":
            self.apply_automatic_mode()
            self.tempSpin.setEnabled(True)
            self.statusbar.showMessage("Включен автоматический режим.", 3000)
        else:
            self.tempSpin.setDisabled(True)
            self.statusbar.showMessage("Включен ручной режим.", 3000)

        save_reading(self.temperature, mode, self.state)

    def change_limit(self, value):
        save_settings(value, self.current_mode())

        if self.current_mode() == "Автоматический":
            self.apply_automatic_mode()

    def apply_automatic_mode(self):
        if self.temperature > self.current_limit():
            self.set_window_state("Открыто", "Высокая температура")
        else:
            self.set_window_state("Закрыто", "Низкая температура")



    def open_window(self):
        if self.current_mode() != "Ручной":
            return

        self.set_window_state("Открыто", "Ручное управление")
        save_reading(self.temperature, self.current_mode(), self.state)

    def close_window(self):
        if self.current_mode() != "Ручной":
            return

        self.set_window_state("Закрыто", "Ручное управление")
        save_reading(self.temperature, self.current_mode(), self.state)

if __name__ == "__main__":
    create_database()

    app = QApplication([])
    window = MyForm()
    window.show()

    sys.exit(app.exec())