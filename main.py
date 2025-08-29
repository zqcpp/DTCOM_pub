import sys
import os
import serial
import time
import serial.tools.list_ports
from PyQt5 import QtGui
from PyQt5.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QTextEdit, QPushButton,
    QLabel, QLineEdit, QComboBox, QFileDialog, QMessageBox,
    QRadioButton, QButtonGroup, QCheckBox
)
from PyQt5.QtGui import QIntValidator
from PyQt5.QtCore import QThread, pyqtSignal, QTimer

MAX_FILE_SIZE = 600 * 1024 * 1024  # 600MB
MAX_DISPLAY_CHARS = 50000          # GUI显示区最大字符数，超过删除开头


class SerialReader(QThread):
    data_received = pyqtSignal(bytes)

    def __init__(self, ser, save_dir):
        super().__init__()
        self.ser = ser
        self.running = True
        self.save_dir = save_dir
        self.file_index = 1
        self.file = self._open_new_file()

    def _open_new_file(self):
        port_name = self.ser.port.replace(":", "")
        timestamp = time.strftime("%Y%m%d_%H%M%S")
        filename = os.path.join(self.save_dir, f"{port_name}_{timestamp}_{self.file_index}.txt")
        return open(filename, "wb")  # 二进制保存

    def run(self):
        while self.running:
            if self.ser.in_waiting:
                data = self.ser.read(self.ser.in_waiting)
                self.data_received.emit(data)
                self.file.write(data)
                self.file.flush()
                if self.file.tell() >= MAX_FILE_SIZE:
                    self.file.close()
                    self.file_index += 1
                    self.file = self._open_new_file()

    def stop(self):
        self.running = False
        if self.file:
            self.file.close()


class SerialTool(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("zqcpp串口助手v0.3")
        self.ser = None
        self.reader = None
        self.send_timer = QTimer()
        self.send_timer.timeout.connect(self.send_data)

        layout = QVBoxLayout()

        # 串口配置
        port_layout = QHBoxLayout()
        self.port_cb = QComboBox()
        self.refresh_ports()
        self.baud_cb = QComboBox()
        self.baud_cb.addItems(["9600", "115200", "230400", "460800", "921600"])
        self.open_btn = QPushButton("打开串口")
        self.open_btn.clicked.connect(self.toggle_serial)
        port_layout.addWidget(QLabel("端口"))
        port_layout.addWidget(self.port_cb)
        port_layout.addWidget(QLabel("波特率"))
        port_layout.addWidget(self.baud_cb)
        port_layout.addWidget(self.open_btn)
        layout.addLayout(port_layout)

        # 接收区
        self.recv_text = QTextEdit()
        self.recv_text.setReadOnly(True)
        layout.addWidget(self.recv_text)

        # 发送模式选择
        mode_layout = QHBoxLayout()
        self.text_mode_rb = QRadioButton("文本模式")
        self.text_mode_rb.setChecked(True)
        self.byte_mode_rb = QRadioButton("字节长度模式")
        self.mode_group = QButtonGroup()
        self.mode_group.addButton(self.text_mode_rb)
        self.mode_group.addButton(self.byte_mode_rb)
        mode_layout.addWidget(QLabel("发送模式"))
        mode_layout.addWidget(self.text_mode_rb)
        mode_layout.addWidget(self.byte_mode_rb)
        layout.addLayout(mode_layout)

        # HEX显示切换
        hex_layout = QHBoxLayout()
        self.hex_cb = QCheckBox("HEX显示")
        hex_layout.addWidget(self.hex_cb)
        layout.addLayout(hex_layout)

        # 接收数据显示开关
        self.display_cb = QCheckBox("显示接收数据")
        self.display_cb.setChecked(True)
        layout.addWidget(self.display_cb)

        # 发送区
        send_layout = QHBoxLayout()
        self.send_input = QLineEdit()
        self.interval_input = QLineEdit()
        self.interval_input.setValidator(QIntValidator(10, 10000))
        self.interval_input.setText("1000")  # 默认间隔1000ms
        self.send_btn = QPushButton("发送一次")
        self.send_btn.clicked.connect(lambda: self.send_data(once=True))
        self.auto_send_btn = QPushButton("自动发送")
        self.auto_send_btn.clicked.connect(self.toggle_auto_send)
        send_layout.addWidget(QLabel("发送内容"))
        send_layout.addWidget(self.send_input)
        send_layout.addWidget(QLabel("间隔(ms)"))
        send_layout.addWidget(self.interval_input)
        send_layout.addWidget(self.send_btn)
        send_layout.addWidget(self.auto_send_btn)
        layout.addLayout(send_layout)

        # 保存路径
        self.save_dir_btn = QPushButton("选择保存路径")
        self.save_dir_btn.clicked.connect(self.select_save_dir)
        self.save_dir = os.getcwd()
        layout.addWidget(self.save_dir_btn)

        self.setLayout(layout)

    def refresh_ports(self):
        self.port_cb.clear()
        ports = [p.device for p in serial.tools.list_ports.comports()]
        self.port_cb.addItems(ports)

    def toggle_serial(self):
        if self.ser and self.ser.is_open:
            self.close_serial()
        else:
            try:
                self.ser = serial.Serial(
                    self.port_cb.currentText(),
                    int(self.baud_cb.currentText()),
                    timeout=0.01
                )
                self.reader = SerialReader(self.ser, self.save_dir)
                self.reader.data_received.connect(self.show_data)
                self.reader.start()
                self.open_btn.setText("关闭串口")
            except Exception as e:
                QMessageBox.critical(self, "错误", str(e))

    def close_serial(self):
        if self.reader:
            self.reader.stop()
            self.reader.wait()
        if self.ser:
            self.ser.close()
        self.open_btn.setText("打开串口")

    def show_data(self, data):
        if self.display_cb.isChecked():
            cursor = self.recv_text.textCursor()
            cursor.movePosition(QtGui.QTextCursor.End)
            if self.hex_cb.isChecked():
                hex_str = ' '.join(f'{b:02X}' for b in data)
                cursor.insertText(hex_str)
            else:
                try:
                    text = data.decode('utf-8', errors='ignore')
                    text = text.replace('\r\n', '\n').replace('\r', '\n')
                    cursor.insertText(text)
                except:
                    cursor.insertText(str(data))
            # 限制显示区字符数
            if len(self.recv_text.toPlainText()) > MAX_DISPLAY_CHARS:
                text_full = self.recv_text.toPlainText()
                self.recv_text.setPlainText(text_full[-MAX_DISPLAY_CHARS:])
            self.recv_text.ensureCursorVisible()

    def send_data(self, once=False):
        if self.ser and self.ser.is_open:
            content = self.send_input.text()
            if self.byte_mode_rb.isChecked():
                if content.isdigit():
                    length = int(content)
                    data = b'1' * length
                else:
                    QMessageBox.warning(self, "警告", "请输入有效的数字字节长度")
                    return
            else:
                data = content.encode()
            self.ser.write(data)
            if once:
                return

    def toggle_auto_send(self):
        if self.send_timer.isActive():
            self.send_timer.stop()
            self.auto_send_btn.setText("自动发送")
        else:
            try:
                interval = int(self.interval_input.text())
                self.send_timer.start(interval)
                self.auto_send_btn.setText("停止发送")
            except ValueError:
                QMessageBox.warning(self, "警告", "请输入有效的发送间隔数值")

    def select_save_dir(self):
        path = QFileDialog.getExistingDirectory(self, "选择保存路径", os.getcwd())
        if path:
            self.save_dir = path

    def closeEvent(self, event):
        self.close_serial()
        event.accept()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = SerialTool()
    window.show()
    sys.exit(app.exec_())
