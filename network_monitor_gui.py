#!/usr/bin/env python3
"""
网络连接监控工具GUI - 增强版
"""

import sys
import os
import time
from datetime import datetime
from typing import Optional, Dict, Any, List

from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QTableWidget, QTableWidgetItem, QPushButton, QLabel, QStatusBar,
    QHeaderView, QMessageBox, QDialog, QTextEdit, QGroupBox, 
    QSpinBox, QCheckBox, QLineEdit, QFormLayout, QDialogButtonBox,
    QTabWidget, QFrame, QSplitter, QSizePolicy, QMenu, QAction
)
from PyQt5.QtCore import Qt, QTimer, pyqtSignal, QObject, QThread, QMutex
from PyQt5.QtGui import QFont, QColor, QTextCursor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from ssh_manager import SSHManager, SSHConnectionError
from connection_monitor import ConnectionMonitor, ConnectionDiff

DARK_THEME = """
QMainWindow {
    background-color: #1e1e1e;
}

QWidget {
    background-color: #1e1e1e;
    color: #d4d4d4;
}

QGroupBox {
    color: #d4d4d4;
    font-weight: bold;
    border: 1px solid #3c3c3c;
    border-radius: 5px;
    margin-top: 10px;
    padding-top: 10px;
}

QGroupBox::title {
    subcontrol-origin: margin;
    left: 10px;
    padding: 0 5px 0 5px;
    color: #569cd6;
}

QPushButton {
    background-color: #0e639c;
    color: white;
    border: none;
    padding: 8px 16px;
    border-radius: 4px;
    font-weight: bold;
    min-height: 20px;
}

QPushButton:hover {
    background-color: #1177bb;
}

QPushButton:pressed {
    background-color: #0d5a8a;
}

QPushButton:disabled {
    background-color: #555555;
    color: #888888;
}

QPushButton:checked {
    background-color: #343a40;
    border: 2px solid #ffffff;
}

QTableWidget {
    background-color: #252526;
    alternate-background-color: #2d2d2d;
    color: #d4d4d4;
    gridline-color: #3c3c3c;
    selection-background-color: #094771;
    border: 1px solid #3c3c3c;
}

QTableWidget::item {
    padding: 5px;
    border-bottom: 1px solid #3c3c3c;
}

QTableWidget::item:selected {
    background-color: #094771;
}

QHeaderView::section {
    background-color: #3c3c3c;
    color: #d4d4d4;
    padding: 8px;
    border: 1px solid #555555;
    font-weight: bold;
}

QStatusBar {
    background-color: #007acc;
    color: white;
}

QStatusBar QLabel {
    background-color: #007acc;
    color: white;
    padding: 0 5px;
}

QLabel {
    color: #d4d4d4;
}

QTextEdit {
    background-color: #1e1e1e;
    color: #d4d4d4;
    border: 1px solid #3c3c3c;
    font-family: 'Monaco', 'Menlo', 'Consolas', monospace;
    font-size: 12px;
}

QSpinBox {
    background-color: #3c3c3c;
    color: #d4d4d4;
    border: 1px solid #555555;
    padding: 5px;
    border-radius: 3px;
}

QSpinBox::up-button, QSpinBox::down-button {
    background-color: #0e639c;
    border: none;
    width: 20px;
}

QCheckBox {
    color: #d4d4d4;
    spacing: 8px;
}

QCheckBox::indicator {
    width: 18px;
    height: 18px;
    border-radius: 3px;
    border: 1px solid #555555;
    background-color: #3c3c3c;
}

QCheckBox::indicator:checked {
    background-color: #0e639c;
    border: 1px solid #0e639c;
}

QDialog {
    background-color: #1e1e1e;
}

QMessageBox {
    background-color: #1e1e1e;
}

QMessageBox QLabel {
    color: #d4d4d4;
    font-size: 13px;
}

QMessageBox QPushButton {
    min-width: 80px;
}

QLineEdit {
    background-color: #3c3c3c;
    color: #d4d4d4;
    border: 1px solid #555555;
    padding: 8px;
    border-radius: 3px;
    selection-background-color: #094771;
}

QLineEdit:focus {
    border: 1px solid #0e639c;
}

QTabWidget::pane {
    border: 1px solid #3c3c3c;
    background-color: #1e1e1e;
}

QTabBar::tab {
    background-color: #3c3c3c;
    color: #d4d4d4;
    padding: 8px 16px;
    border: 1px solid #555555;
    border-bottom: none;
    border-top-left-radius: 4px;
    border-top-right-radius: 4px;
    margin-right: 2px;
}

QTabBar::tab:selected {
    background-color: #0e639c;
    color: white;
}

QTabBar::tab:hover:!selected {
    background-color: #4c4c4c;
}

QMenu {
    background-color: #252526;
    color: #d4d4d4;
    border: 1px solid #3c3c3c;
}

QMenu::item {
    padding: 8px 25px;
    border: none;
}

QMenu::item:selected {
    background-color: #094771;
}

QMenu::separator {
    height: 1px;
    background-color: #3c3c3c;
    margin: 4px 8px;
}

QSplitter::handle {
    background-color: #3c3c3c;
}
"""

class PasswordDialog(QDialog):
    def __init__(self, title: str, prompt: str, parent=None, is_sudo: bool = False):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setMinimumSize(400, 150)
        self._is_sudo = is_sudo
        self._init_ui(prompt)
        
    def _init_ui(self, prompt: str):
        layout = QVBoxLayout(self)
        layout.setSpacing(15)
        layout.setContentsMargins(20, 20, 20, 20)
        
        prompt_label = QLabel(prompt)
        prompt_label.setWordWrap(True)
        layout.addWidget(prompt_label)
        
        form_layout = QFormLayout()
        
        self.password_edit = QLineEdit()
        self.password_edit.setEchoMode(QLineEdit.Password)
        self.password_edit.setMinimumWidth(250)
        
        if self._is_sudo:
            form_layout.addRow("sudo 密码:", self.password_edit)
        else:
            form_layout.addRow("密码:", self.password_edit)
            
        layout.addLayout(form_layout)
        
        self.save_checkbox = QCheckBox("记住密码（本次会话）")
        self.save_checkbox.setChecked(True)
        layout.addWidget(self.save_checkbox)
        
        button_box = QDialogButtonBox(
            QDialogButtonBox.Ok | QDialogButtonBox.Cancel
        )
        button_box.accepted.connect(self.accept)
        button_box.rejected.connect(self.reject)
        
        ok_button = button_box.button(QDialogButtonBox.Ok)
        ok_button.setText("确认")
        ok_button.setStyleSheet("background-color: #28a745;")
        
        cancel_button = button_box.button(QDialogButtonBox.Cancel)
        cancel_button.setText("取消")
        
        layout.addWidget(button_box)
        
        self.password_edit.setFocus()
        
    def get_password(self) -> str:
        return self.password_edit.text()
        
    def should_save(self) -> bool:
        return self.save_checkbox.isChecked()

class SSHConfigDialog(QDialog):
    def __init__(self, ssh_manager: SSHManager, parent=None):
        super().__init__(parent)
        self.ssh = ssh_manager
        self.setWindowTitle("SSH 连接配置")
        self.setMinimumSize(500, 300)
        self._init_ui()
        
    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(15)
        layout.setContentsMargins(20, 20, 20, 20)
        
        info_label = QLabel("请配置SSH连接参数以连接到远程服务器：")
        info_label.setStyleSheet("font-size: 14px; color: #569cd6;")
        layout.addWidget(info_label)
        
        form_layout = QFormLayout()
        form_layout.setSpacing(10)
        
        self.host_edit = QLineEdit()
        self.host_edit.setText(self.ssh.host or "")
        self.host_edit.setPlaceholderText("例如: 192.168.1.100 或 example.com")
        form_layout.addRow("主机地址:", self.host_edit)
        
        self.username_edit = QLineEdit()
        self.username_edit.setText(self.ssh.username or "")
        self.username_edit.setPlaceholderText("例如: root 或 ubuntu")
        form_layout.addRow("用户名:", self.username_edit)
        
        self.password_edit = QLineEdit()
        self.password_edit.setEchoMode(QLineEdit.Password)
        self.password_edit.setText(self.ssh.password or "")
        form_layout.addRow("密码:", self.password_edit)
        
        self.sudo_password_edit = QLineEdit()
        self.sudo_password_edit.setEchoMode(QLineEdit.Password)
        self.sudo_password_edit.setPlaceholderText("如果sudo密码与SSH密码相同，请留空")
        form_layout.addRow("sudo密码 (可选):", self.sudo_password_edit)
        
        layout.addLayout(form_layout)
        
        self.test_button = QPushButton("测试连接")
        self.test_button.clicked.connect(self._test_connection)
        layout.addWidget(self.test_button)
        
        self.status_label = QLabel("")
        self.status_label.setStyleSheet("font-size: 12px;")
        layout.addWidget(self.status_label)
        
        button_box = QDialogButtonBox(
            QDialogButtonBox.Ok | QDialogButtonBox.Cancel
        )
        button_box.accepted.connect(self._on_ok)
        button_box.rejected.connect(self.reject)
        
        ok_button = button_box.button(QDialogButtonBox.Ok)
        ok_button.setText("连接")
        ok_button.setStyleSheet("background-color: #28a745;")
        
        cancel_button = button_box.button(QDialogButtonBox.Cancel)
        cancel_button.setText("取消")
        
        layout.addWidget(button_box)
        
    def _test_connection(self):
        self.status_label.setText("正在测试连接...")
        self.status_label.setStyleSheet("color: #ffc107;")
        QApplication.processEvents()
        
        host = self.host_edit.text().strip()
        username = self.username_edit.text().strip()
        password = self.password_edit.text()
        
        if not host or not username:
            self.status_label.setText("错误: 请填写主机地址和用户名")
            self.status_label.setStyleSheet("color: #dc3545;")
            return
            
        original_host = self.ssh.host
        original_username = self.ssh.username
        original_password = self.ssh.password
        
        self.ssh.host = host
        self.ssh.username = username
        self.ssh.password = password
        
        try:
            self.ssh.close()
            if self.ssh.connect(timeout=10):
                self.status_label.setText("✅ 连接成功！")
                self.status_label.setStyleSheet("color: #28a745;")
            else:
                error = self.ssh.get_last_error()
                self.status_label.setText(f"❌ 连接失败: {error}")
                self.status_label.setStyleSheet("color: #dc3545;")
        finally:
            self.ssh.host = original_host
            self.ssh.username = original_username
            self.ssh.password = original_password
            
    def _on_ok(self):
        host = self.host_edit.text().strip()
        username = self.username_edit.text().strip()
        password = self.password_edit.text()
        sudo_password = self.sudo_password_edit.text()
        
        if not host or not username:
            QMessageBox.warning(self, "警告", "请填写主机地址和用户名！")
            return
            
        self.ssh.host = host
        self.ssh.username = username
        self.ssh.password = password
        
        if sudo_password:
            self.ssh.set_sudo_password(sudo_password)
        else:
            self.ssh.set_sudo_password(password)
            
        self.accept()

class ConnectionErrorDialog(QDialog):
    def __init__(self, error: Exception, can_retry: bool = True, parent=None):
        super().__init__(parent)
        self.error = error
        self._can_retry = can_retry
        self.setWindowTitle("连接错误")
        self.setMinimumSize(500, 300)
        self._init_ui()
        
    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(15)
        layout.setContentsMargins(20, 20, 20, 20)
        
        icon_label = QLabel("❌")
        icon_label.setStyleSheet("font-size: 48px;")
        icon_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(icon_label)
        
        title_label = QLabel("SSH 连接失败")
        title_label.setStyleSheet("font-size: 18px; font-weight: bold; color: #dc3545;")
        title_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(title_label)
        
        error_box = QTextEdit()
        error_box.setReadOnly(True)
        error_box.setPlainText(str(self.error))
        error_box.setStyleSheet("background-color: #2d2d2d; color: #ff6b6b; border: 1px solid #3c3c3c;")
        error_box.setMaximumHeight(100)
        layout.addWidget(error_box)
        
        suggestion_label = QLabel(
            "可能的解决方案：\n"
            "• 检查主机地址是否正确\n"
            "• 检查用户名和密码是否正确\n"
            "• 检查网络连接是否正常\n"
            "• 检查服务器SSH服务是否运行"
        )
        suggestion_label.setStyleSheet("color: #888888; font-size: 12px;")
        layout.addWidget(suggestion_label)
        
        button_layout = QHBoxLayout()
        
        if self._can_retry:
            retry_btn = QPushButton("重试连接")
            retry_btn.setStyleSheet("background-color: #28a745;")
            retry_btn.clicked.connect(self._on_retry)
            button_layout.addWidget(retry_btn)
            
        config_btn = QPushButton("修改配置")
        config_btn.setStyleSheet("background-color: #ffc107; color: #1e1e1e;")
        config_btn.clicked.connect(self._on_config)
        button_layout.addWidget(config_btn)
        
        button_layout.addStretch()
        
        exit_btn = QPushButton("退出")
        exit_btn.setStyleSheet("background-color: #6c757d;")
        exit_btn.clicked.connect(self._on_exit)
        button_layout.addWidget(exit_btn)
        
        layout.addLayout(button_layout)
        
        self._result = None
        
    def _on_retry(self):
        self._result = "retry"
        self.accept()
        
    def _on_config(self):
        self._result = "config"
        self.accept()
        
    def _on_exit(self):
        self._result = "exit"
        self.reject()
        
    def get_result(self) -> Optional[str]:
        return self._result

class ProcessDetailWidget(QWidget):
    def __init__(self, ssh_manager: SSHManager, pid: str, parent=None):
        super().__init__(parent)
        self.ssh = ssh_manager
        self.pid = pid
        self._init_ui()
        
    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        
        header_layout = QHBoxLayout()
        
        pid_label = QLabel(f"PID: {self.pid}")
        pid_label.setStyleSheet("font-size: 16px; font-weight: bold; color: #569cd6;")
        header_layout.addWidget(pid_label)
        
        header_layout.addStretch()
        
        refresh_btn = QPushButton("刷新")
        refresh_btn.setMaximumWidth(80)
        refresh_btn.clicked.connect(self.refresh)
        header_layout.addWidget(refresh_btn)
        
        layout.addLayout(header_layout)
        
        self.tabs = QTabWidget()
        
        self.summary_tab = QTextEdit()
        self.summary_tab.setReadOnly(True)
        self.tabs.addTab(self.summary_tab, "概览")
        
        self.status_tab = QTextEdit()
        self.status_tab.setReadOnly(True)
        self.tabs.addTab(self.status_tab, "/proc/status")
        
        self.cmdline_tab = QTextEdit()
        self.cmdline_tab.setReadOnly(True)
        self.tabs.addTab(self.cmdline_tab, "命令行")
        
        self.connections_tab = QTextEdit()
        self.connections_tab.setReadOnly(True)
        self.tabs.addTab(self.connections_tab, "网络连接")
        
        self.fd_tab = QTextEdit()
        self.fd_tab.setReadOnly(True)
        self.tabs.addTab(self.fd_tab, "文件描述符")
        
        layout.addWidget(self.tabs, stretch=1)
        
        self.refresh()
        
    def refresh(self):
        self._load_summary()
        self._load_status()
        self._load_cmdline()
        self._load_connections()
        self._load_fds()
        
    def _load_summary(self):
        commands = [
            f'ps -p {self.pid} -o pid,ppid,user,stat,start,time,comm 2>/dev/null',
            f'ps -p {self.pid} -o cmd 2>/dev/null | tail -n +2',
        ]
        
        summary_lines = []
        summary_lines.append("=" * 60)
        summary_lines.append(f"进程 {self.pid} 概览")
        summary_lines.append("=" * 60)
        
        for cmd in commands:
            output, error, _ = self.ssh.execute_command_with_sudo_retry(cmd)
            if output and output.strip():
                summary_lines.append(f"\n--- {cmd.split()[0]} ---\n")
                summary_lines.append(output.strip())
                
        self.summary_tab.setPlainText('\n'.join(summary_lines))
        
    def _load_status(self):
        output, error, _ = self.ssh.execute_command_with_sudo_retry(f'cat /proc/{self.pid}/status 2>/dev/null')
        if output and output.strip():
            formatted = self._format_proc_status(output)
            self.status_tab.setPlainText(formatted)
        else:
            self.status_tab.setPlainText("无法读取 /proc/status")
            
    def _format_proc_status(self, content: str) -> str:
        lines = content.strip().split('\n')
        formatted_lines = []
        
        sections = {
            'Name': '基本信息',
            'State': '状态',
            'Tgid': '线程组ID',
            'Pid': '进程ID',
            'PPid': '父进程ID',
            'TracerPid': '追踪进程ID',
            'Uid': '用户ID',
            'Gid': '组ID',
            'FDSize': '文件描述符',
            'Threads': '线程数',
            'VmSize': '虚拟内存',
            'VmLck': '锁定内存',
            'VmHWM': '峰值内存',
            'VmRSS': '当前内存',
            'VmData': '数据段',
            'VmStk': '栈',
            'VmExe': '代码段',
            'VmLib': '共享库',
            'VmPTE': '页表',
            'SigQ': '信号队列',
            'SigPnd': '挂起信号',
            'ShdPnd': '共享挂起信号',
            'SigBlk': '阻塞信号',
            'SigIgn': '忽略信号',
            'SigCgt': '捕获信号',
        }
        
        current_section = None
        for line in lines:
            if ':' in line:
                key, value = line.split(':', 1)
                key = key.strip()
                value = value.strip()
                
                if key in sections:
                    section_name = sections[key]
                    if section_name != current_section:
                        if current_section is not None:
                            formatted_lines.append('')
                        formatted_lines.append(f"【{section_name}】")
                        current_section = section_name
                        
                formatted_lines.append(f"  {key}: {value}")
            else:
                formatted_lines.append(line)
                
        return '\n'.join(formatted_lines)
        
    def _load_cmdline(self):
        output, error, _ = self.ssh.execute_command_with_sudo_retry(f'cat /proc/{self.pid}/cmdline 2>/dev/null | tr "\\0" " "')
        if output and output.strip():
            self.cmdline_tab.setPlainText(f"完整命令行:\n\n{output.strip()}")
        else:
            self.cmdline_tab.setPlainText("无法读取命令行信息")
            
    def _load_connections(self):
        commands = [
            f'lsof -p {self.pid} -i 2>/dev/null | head -50',
            f'cat /proc/{self.pid}/net/tcp 2>/dev/null',
            f'cat /proc/{self.pid}/net/udp 2>/dev/null',
        ]
        
        conn_lines = []
        conn_lines.append(f"进程 {self.pid} 的网络连接")
        conn_lines.append("=" * 60)
        
        for cmd in commands:
            output, error, _ = self.ssh.execute_command_with_sudo_retry(cmd)
            if output and output.strip():
                conn_lines.append(f"\n--- {cmd.split()[0]} ---\n")
                conn_lines.append(output.strip())
                
        self.connections_tab.setPlainText('\n'.join(conn_lines))
        
    def _load_fds(self):
        output, error, _ = self.ssh.execute_command_with_sudo_retry(f'ls -la /proc/{self.pid}/fd 2>/dev/null')
        if output and output.strip():
            self.fd_tab.setPlainText(f"文件描述符列表:\n\n{output.strip()}")
        else:
            self.fd_tab.setPlainText("无法读取文件描述符信息")

class ProcessDetailDialog(QDialog):
    def __init__(self, ssh_manager: SSHManager, pid: str, process_name: str, parent=None):
        super().__init__(parent)
        self.ssh = ssh_manager
        self.pid = pid
        self.process_name = process_name
        
        self.setWindowTitle(f"进程详情 - {process_name} (PID: {pid})")
        self.setMinimumSize(800, 600)
        self._init_ui()
        
    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        layout.setContentsMargins(15, 15, 15, 15)
        
        header_frame = QFrame()
        header_frame.setStyleSheet("background-color: #2d2d2d; border-radius: 5px; padding: 10px;")
        header_layout = QHBoxLayout(header_frame)
        
        info_layout = QVBoxLayout()
        
        name_label = QLabel(f"进程名称: {self.process_name}")
        name_label.setStyleSheet("font-size: 14px; font-weight: bold; color: #569cd6;")
        info_layout.addWidget(name_label)
        
        pid_label = QLabel(f"PID: {self.pid}")
        pid_label.setStyleSheet("font-size: 12px; color: #888888;")
        info_layout.addWidget(pid_label)
        
        header_layout.addLayout(info_layout)
        header_layout.addStretch()
        
        kill_btn = QPushButton("杀死进程")
        kill_btn.setStyleSheet("""
            QPushButton {
                background-color: #dc3545;
                color: white;
                font-weight: bold;
                padding: 10px 20px;
                border-radius: 5px;
                font-size: 13px;
            }
            QPushButton:hover {
                background-color: #c82333;
            }
        """)
        kill_btn.clicked.connect(self._kill_process)
        header_layout.addWidget(kill_btn)
        
        layout.addWidget(header_frame)
        
        self.detail_widget = ProcessDetailWidget(self.ssh, self.pid)
        layout.addWidget(self.detail_widget, stretch=1)
        
        button_layout = QHBoxLayout()
        button_layout.addStretch()
        
        refresh_btn = QPushButton("刷新")
        refresh_btn.clicked.connect(self.detail_widget.refresh)
        button_layout.addWidget(refresh_btn)
        
        close_btn = QPushButton("关闭")
        close_btn.clicked.connect(self.accept)
        button_layout.addWidget(close_btn)
        
        layout.addLayout(button_layout)
        
    def _kill_process(self):
        reply = QMessageBox.question(
            self,
            '确认杀死进程',
            f'<span style="font-size: 14px;">确定要杀死以下进程吗？<br><br>'
            f'<b>进程名:</b> {self.process_name}<br>'
            f'<b>PID:</b> {self.pid}<br><br>'
            f'<span style="color: #dc3545;"><b>此操作不可撤销！</b></span></span>',
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )
        
        if reply == QMessageBox.Yes:
            try:
                success, message = self.ssh.kill_process(self.pid)
                if success:
                    QMessageBox.information(
                        self, '成功',
                        f'<span style="font-size: 14px;">进程 {self.pid} 已成功杀死！</span>'
                    )
                    self.accept()
                else:
                    QMessageBox.warning(
                        self, '失败',
                        f'<span style="font-size: 14px;">{message}</span>'
                    )
            except Exception as e:
                QMessageBox.critical(
                    self, '错误',
                    f'<span style="font-size: 14px;">杀死进程时发生错误: {e}</span>'
                )

class ConnectionTableWidget(QTableWidget):
    CONNECTION_SELECTED = pyqtSignal(dict)
    CONNECTION_DOUBLE_CLICKED = pyqtSignal(dict)
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self._connections: List[Dict[str, Any]] = []
        self._init_ui()
        
    def _init_ui(self):
        self.setColumnCount(8)
        self.setHorizontalHeaderLabels([
            '协议', '源IP', '源端口', '目标IP', '目标端口',
            '状态', '进程名', '进程信息'
        ])
        
        header = self.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.Stretch)
        header.setSectionResizeMode(4, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(5, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(6, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(7, QHeaderView.Stretch)
        
        self.setSelectionBehavior(QTableWidget.SelectRows)
        self.setSelectionMode(QTableWidget.SingleSelection)
        self.setAlternatingRowColors(True)
        self.setSortingEnabled(False)
        self.verticalHeader().setDefaultSectionSize(28)
        
        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(self._show_context_menu)
        
        self.itemDoubleClicked.connect(self._on_item_double_clicked)
        self.itemSelectionChanged.connect(self._on_selection_changed)
        
    def _get_state_color(self, state: str) -> QColor:
        state_upper = state.upper() if state else ''
        
        if 'LISTEN' in state_upper:
            return QColor('#28a745')
        elif 'ESTAB' in state_upper:
            return QColor('#007bff')
        elif 'TIME_WAIT' in state_upper:
            return QColor('#ffc107')
        elif 'CLOSE_WAIT' in state_upper:
            return QColor('#ff6b6b')
        elif 'FIN' in state_upper or 'CLOS' in state_upper:
            return QColor('#fd7e14')
        elif 'UNCONN' in state_upper:
            return QColor('#6f42c1')
            
        return QColor('#d4d4d4')
        
    def update_connections(self, connections: List[Dict[str, Any]]):
        self._connections = connections
        self.setRowCount(len(connections))
        
        for row, conn in enumerate(connections):
            protocol_item = QTableWidgetItem(conn.get('protocol', '').upper())
            protocol = conn.get('protocol', '').lower()
            if protocol == 'tcp':
                protocol_item.setForeground(QColor('#007bff'))
            elif protocol == 'udp':
                protocol_item.setForeground(QColor('#fd7e14'))
            self.setItem(row, 0, protocol_item)
            
            self.setItem(row, 1, QTableWidgetItem(conn.get('local_ip', '')))
            self.setItem(row, 2, QTableWidgetItem(conn.get('local_port', '')))
            self.setItem(row, 3, QTableWidgetItem(conn.get('peer_ip', '')))
            self.setItem(row, 4, QTableWidgetItem(conn.get('peer_port', '')))
            
            state_item = QTableWidgetItem(conn.get('state', '-'))
            state_item.setForeground(self._get_state_color(conn.get('state', '')))
            self.setItem(row, 5, state_item)
            
            process_name = conn.get('process_name', '-')
            process_item = QTableWidgetItem(process_name)
            if process_name and process_name != '-':
                process_item.setForeground(QColor('#569cd6'))
            self.setItem(row, 6, process_item)
            
            process_info = conn.get('process_info', '-')
            if process_info and len(process_info) > 60:
                process_info = process_info[:60] + '...'
            self.setItem(row, 7, QTableWidgetItem(process_info))
            
            for col in range(self.columnCount()):
                item = self.item(row, col)
                if item:
                    item.setFlags(item.flags() & ~Qt.ItemIsEditable)
                    
    def get_selected_connection(self) -> Optional[Dict[str, Any]]:
        selected = self.selectedItems()
        if selected:
            row = selected[0].row()
            if 0 <= row < len(self._connections):
                return self._connections[row]
        return None
        
    def _on_item_double_clicked(self, item):
        conn = self.get_selected_connection()
        if conn:
            self.CONNECTION_DOUBLE_CLICKED.emit(conn)
            
    def _on_selection_changed(self):
        conn = self.get_selected_connection()
        if conn:
            self.CONNECTION_SELECTED.emit(conn)
            
    def _show_context_menu(self, pos):
        conn = self.get_selected_connection()
        if not conn:
            return
            
        menu = QMenu(self)
        
        detail_action = QAction("查看进程详情", self)
        detail_action.triggered.connect(lambda: self.CONNECTION_DOUBLE_CLICKED.emit(conn))
        menu.addAction(detail_action)
        
        menu.addSeparator()
        
        process_info = conn.get('process_info', '')
        pid = self._extract_pid(process_info)
        
        if pid and pid != '-':
            kill_action = QAction("杀死进程", self)
            kill_action.triggered.connect(lambda: self._kill_connection_process(conn))
            menu.addAction(kill_action)
        else:
            no_pid_action = QAction("无法获取PID (需要root权限)", self)
            no_pid_action.setEnabled(False)
            menu.addAction(no_pid_action)
            
        menu.exec_(self.viewport().mapToGlobal(pos))
        
    def _extract_pid(self, process_info: str) -> Optional[str]:
        if not process_info or process_info == '-':
            return None
        return self.ssh.extract_pid(process_info) if hasattr(self, 'ssh') else None
        
    def _kill_connection_process(self, conn: Dict[str, Any]):
        pass

class NetworkMonitorMainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        
        self.ssh = SSHManager()
        self.monitor: Optional[ConnectionMonitor] = None
        
        self.current_filter = 'all'
        self.auto_refresh = True
        self.refresh_interval = 2000
        self._connections: List[Dict[str, Any]] = []
        self._connection_history: List[Dict] = []
        
        self._refresh_timer = QTimer()
        self._refresh_timer.timeout.connect(self._refresh_connections)
        
        self._is_closing = False
        
        self.setWindowTitle("网络连接监控工具 - Hack Edition v2.0")
        self.setMinimumSize(1400, 800)
        self.setStyleSheet(DARK_THEME)
        
        self._init_ui()
        self._setup_ssh_callbacks()
        self._startup_sequence()
        
    def _init_ui(self):
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)
        main_layout.setSpacing(10)
        main_layout.setContentsMargins(10, 10, 10, 10)
        
        filter_group = QGroupBox("快捷筛选")
        filter_layout = QHBoxLayout(filter_group)
        filter_layout.setSpacing(8)
        
        self.filter_buttons = {}
        filters = [
            ('all', '全部', '#6c757d'),
            ('listening', '监听端口', '#28a745'),
            ('established', '已建立连接', '#007bff'),
            ('outbound', '对外连接', '#dc3545'),
            ('tcp', 'TCP', '#6f42c1'),
            ('udp', 'UDP', '#fd7e14'),
        ]
        
        for filter_id, label, color in filters:
            btn = QPushButton(label)
            btn.setCheckable(True)
            btn.setCursor(Qt.PointingHandCursor)
            btn.setMinimumHeight(35)
            btn.setStyleSheet(f"""
                QPushButton {{
                    background-color: {color};
                    color: white;
                    border: 2px solid transparent;
                    padding: 8px 18px;
                    border-radius: 5px;
                    font-weight: bold;
                    font-size: 13px;
                }}
                QPushButton:checked {{
                    background-color: #343a40;
                    border: 2px solid white;
                }}
                QPushButton:hover {{
                    opacity: 0.9;
                }}
            """)
            btn.clicked.connect(lambda checked, fid=filter_id: self._on_filter_clicked(fid))
            self.filter_buttons[filter_id] = btn
            filter_layout.addWidget(btn)
            
        filter_layout.addStretch()
        
        self.filter_buttons['all'].setChecked(True)
        main_layout.addWidget(filter_group)
        
        control_group = QGroupBox("控制面板")
        control_layout = QHBoxLayout(control_group)
        
        self.auto_refresh_check = QCheckBox("自动刷新")
        self.auto_refresh_check.setChecked(True)
        self.auto_refresh_check.stateChanged.connect(self._on_auto_refresh_changed)
        control_layout.addWidget(self.auto_refresh_check)
        
        control_layout.addWidget(QLabel("刷新间隔:"))
        self.interval_spin = QSpinBox()
        self.interval_spin.setRange(1, 60)
        self.interval_spin.setValue(2)
        self.interval_spin.setSuffix(" 秒")
        self.interval_spin.valueChanged.connect(self._on_interval_changed)
        control_layout.addWidget(self.interval_spin)
        
        self.refresh_btn = QPushButton("立即刷新")
        self.refresh_btn.clicked.connect(self._manual_refresh)
        self.refresh_btn.setMinimumHeight(30)
        control_layout.addWidget(self.refresh_btn)
        
        control_layout.addSpacing(20)
        
        self.reconnect_btn = QPushButton("重新连接")
        self.reconnect_btn.clicked.connect(self._reconnect_ssh)
        self.reconnect_btn.setMinimumHeight(30)
        self.reconnect_btn.setStyleSheet("background-color: #ffc107; color: #1e1e1e;")
        control_layout.addWidget(self.reconnect_btn)
        
        self.config_btn = QPushButton("修改配置")
        self.config_btn.clicked.connect(self._show_config_dialog)
        self.config_btn.setMinimumHeight(30)
        control_layout.addWidget(self.config_btn)
        
        control_layout.addStretch()
        
        self.connection_status_label = QLabel("SSH状态: 未连接")
        self.connection_status_label.setStyleSheet(
            "font-weight: bold; font-size: 13px; color: #dc3545;"
        )
        control_layout.addWidget(self.connection_status_label)
        
        main_layout.addWidget(control_group)
        
        table_group = QGroupBox("网络连接列表 (双击查看详情，右键操作)")
        table_layout = QVBoxLayout(table_group)
        
        self.connection_table = ConnectionTableWidget()
        self.connection_table.CONNECTION_DOUBLE_CLICKED.connect(self._on_connection_double_clicked)
        table_layout.addWidget(self.connection_table)
        
        main_layout.addWidget(table_group, stretch=1)
        
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        
        self.total_count_label = QLabel("总连接数: 0")
        self.total_count_label.setStyleSheet("font-weight: bold;")
        self.status_bar.addWidget(self.total_count_label)
        
        self.status_bar.addPermanentWidget(QLabel("  |  "))
        
        self.trend_label = QLabel("趋势: 稳定 →")
        self.trend_label.setStyleSheet("font-weight: bold;")
        self.status_bar.addPermanentWidget(self.trend_label)
        
        self.status_bar.addPermanentWidget(QLabel("  |  "))
        
        self.filtered_count_label = QLabel("筛选后: 0")
        self.filtered_count_label.setStyleSheet("font-weight: bold;")
        self.status_bar.addPermanentWidget(self.filtered_count_label)
        
        self.status_bar.addPermanentWidget(QLabel("  |  "))
        
        self.listening_count_label = QLabel("监听: 0")
        self.listening_count_label.setStyleSheet("font-weight: bold; color: #28a745;")
        self.status_bar.addPermanentWidget(self.listening_count_label)
        
        self.status_bar.addPermanentWidget(QLabel("  |  "))
        
        self.sudo_status_label = QLabel("sudo: 未检测")
        self.sudo_status_label.setStyleSheet("font-weight: bold; color: #ffc107;")
        self.status_bar.addPermanentWidget(self.sudo_status_label)
        
        self.status_bar.addPermanentWidget(QLabel("  |  "))
        
        self.last_update_label = QLabel("最后更新: --")
        self.last_update_label.setStyleSheet("font-weight: bold;")
        self.status_bar.addPermanentWidget(self.last_update_label)
        
    def _setup_ssh_callbacks(self):
        self.ssh.set_connection_callback('connected', self._on_ssh_connected)
        self.ssh.set_connection_callback('disconnected', self._on_ssh_disconnected)
        self.ssh.set_connection_callback('connection_error', self._on_ssh_error)
        self.ssh.set_sudo_password_callback(self._request_sudo_password)
        
    def _startup_sequence(self):
        if not self.ssh.host or not self.ssh.username:
            self._show_config_dialog()
        else:
            self._try_connect()
            
    def _try_connect(self) -> bool:
        self.connection_status_label.setText("SSH状态: 正在连接...")
        self.connection_status_label.setStyleSheet("color: #ffc107; font-weight: bold;")
        QApplication.processEvents()
        
        if self.ssh.connect(timeout=15):
            return True
        else:
            error = self.ssh.get_last_error()
            return self._handle_connection_error(error)
            
    def _handle_connection_error(self, error: Optional[Exception]) -> bool:
        dialog = ConnectionErrorDialog(error if error else Exception("未知错误"), parent=self)
        result = dialog.exec_()
        
        if result == QDialog.Accepted:
            action = dialog.get_result()
            if action == 'retry':
                return self._try_connect()
            elif action == 'config':
                if self._show_config_dialog():
                    return self._try_connect()
                else:
                    return False
                    
        return False
        
    def _on_ssh_connected(self):
        self.connection_status_label.setText("SSH状态: 已连接 ✓")
        self.connection_status_label.setStyleSheet("color: #28a745; font-weight: bold;")
        
        if not self.monitor:
            self.monitor = ConnectionMonitor(self.ssh)
            self.monitor.set_update_callback(self._on_connections_updated)
            self.monitor.set_change_callback(self._on_connections_changed)
            self.monitor.set_error_callback(self._on_monitor_error)
            
        if self.auto_refresh:
            self._refresh_timer.start(self.refresh_interval)
            
        self._refresh_connections()
        
    def _on_ssh_disconnected(self):
        self.connection_status_label.setText("SSH状态: 已断开")
        self.connection_status_label.setStyleSheet("color: #dc3545; font-weight: bold;")
        self._refresh_timer.stop()
        
    def _request_sudo_password(self) -> Optional[str]:
        dialog = PasswordDialog(
            "需要sudo密码",
            "当前操作需要sudo权限。请输入sudo密码：",
            parent=self,
            is_sudo=True
        )
        
        if dialog.exec_() == QDialog.Accepted:
            password = dialog.get_password()
            if password:
                if dialog.should_save():
                    self.ssh.set_sudo_password(password)
                return password
        return None
        
    def _update_sudo_status(self):
        sudo_available = self.ssh.is_sudo_available()
        
        if sudo_available is None:
            self.sudo_status_label.setText("sudo: 未检测")
            self.sudo_status_label.setStyleSheet("font-weight: bold; color: #ffc107;")
        elif sudo_available:
            self.sudo_status_label.setText("sudo: 可用 ✓")
            self.sudo_status_label.setStyleSheet("font-weight: bold; color: #28a745;")
        else:
            reason = self.ssh.get_sudo_failed_reason()
            if self.ssh.needs_sudo_password():
                self.sudo_status_label.setText("sudo: 需要密码")
                self.sudo_status_label.setStyleSheet("font-weight: bold; color: #fd7e14;")
            else:
                self.sudo_status_label.setText("sudo: 不可用")
                self.sudo_status_label.setStyleSheet("font-weight: bold; color: #dc3545;")
                
    def _on_ssh_error(self, error: Exception):
        pass
        
    def _on_monitor_error(self, error: Exception):
        pass
        
    def _show_config_dialog(self) -> bool:
        dialog = SSHConfigDialog(self.ssh, self)
        if dialog.exec_() == QDialog.Accepted:
            return True
        return False
        
    def _reconnect_ssh(self):
        self.ssh.close()
        self.monitor = None
        self._try_connect()
        
    def _on_filter_clicked(self, filter_id: str):
        for fid, btn in self.filter_buttons.items():
            if fid != filter_id:
                btn.setChecked(False)
        self.filter_buttons[filter_id].setChecked(True)
        self.current_filter = filter_id
        self._update_table_display()
        
    def _on_auto_refresh_changed(self, state):
        self.auto_refresh = state == Qt.Checked
        if self.auto_refresh and self.monitor and self.ssh.is_connected():
            self._refresh_timer.start(self.refresh_interval)
        else:
            self._refresh_timer.stop()
            
    def _on_interval_changed(self, value):
        self.refresh_interval = value * 1000
        if self._refresh_timer.isActive():
            self._refresh_timer.stop()
            self._refresh_timer.start(self.refresh_interval)
            
    def _manual_refresh(self):
        self._refresh_connections()
        
    def _refresh_connections(self):
        if not self.monitor or not self.ssh.is_connected():
            return
            
        try:
            self._connections = self.monitor.get_all_connections()
            
            self._update_sudo_status()
            
            self._connection_history.append({
                'timestamp': datetime.now(),
                'count': len(self._connections)
            })
            if len(self._connection_history) > 50:
                self._connection_history = self._connection_history[-50:]
                
            self._update_table_display()
            self._update_status_bar()
            
        except Exception as e:
            print(f"刷新连接时出错: {e}")
            
    def _on_connections_updated(self, connections: List[Dict[str, Any]]):
        pass
        
    def _on_connections_changed(self, diff: ConnectionDiff):
        pass
        
    def _update_table_display(self):
        if self.monitor:
            filtered = self.monitor.filter_connections(self._connections, self.current_filter)
            self.connection_table.update_connections(filtered)
            self.filtered_count_label.setText(f"筛选后: {len(filtered)}")
            
    def _update_status_bar(self):
        total = len(self._connections)
        self.total_count_label.setText(f"总连接数: {total}")
        
        snapshot = None
        if self.monitor:
            snapshot = self.monitor.get_current_snapshot()
            
        if snapshot:
            listening = snapshot.listening_count
        else:
            listening = len([c for c in self._connections if 
                           'LISTEN' in c.get('state', '').upper() or
                           c.get('peer_port') in ['*', '']])
        self.listening_count_label.setText(f"监听: {listening}")
        
        trend = self._calculate_trend()
        if trend == 'rising':
            self.trend_label.setText("趋势: 上升 ↑")
            self.trend_label.setStyleSheet("color: #dc3545; font-weight: bold;")
        elif trend == 'falling':
            self.trend_label.setText("趋势: 下降 ↓")
            self.trend_label.setStyleSheet("color: #28a745; font-weight: bold;")
        else:
            self.trend_label.setText("趋势: 稳定 →")
            self.trend_label.setStyleSheet("color: #ffc107; font-weight: bold;")
            
        self.last_update_label.setText(f"最后更新: {datetime.now().strftime('%H:%M:%S')}")
        
    def _calculate_trend(self) -> str:
        if len(self._connection_history) < 3:
            return 'stable'
            
        recent = self._connection_history[-5:]
        if len(recent) < 2:
            return 'stable'
            
        first = recent[0]['count']
        last = recent[-1]['count']
        
        if last > first:
            return 'rising'
        elif last < first:
            return 'falling'
        return 'stable'
        
    def _on_connection_double_clicked(self, conn: Dict[str, Any]):
        process_info = conn.get('process_info', '')
        pid = self.ssh.extract_pid(process_info)
        process_name = conn.get('process_name', '未知')
        
        if pid and pid != '-':
            dialog = ProcessDetailDialog(self.ssh, pid, process_name, self)
            dialog.exec_()
            
            self._refresh_connections()
        else:
            sudo_available = self.ssh.is_sudo_available()
            needs_password = self.ssh.needs_sudo_password()
            
            msg = QMessageBox(self)
            msg.setIcon(QMessageBox.Warning)
            msg.setWindowTitle("需要sudo权限")
            
            if needs_password:
                msg.setText(
                    f'<span style="font-size: 14px;">'
                    f'<b style="color: #dc3545;">无法获取进程PID</b><br><br>'
                    f'当前连接缺少sudo权限，无法查看完整的进程信息。<br><br>'
                    f'<b>检测到的问题:</b><br>'
                    f'• sudo需要密码，但密码未配置或错误<br><br>'
                    f'<b>解决方案:</b><br>'
                    f'1. 点击下方"配置sudo密码"按钮输入密码<br>'
                    f'2. 或者使用root用户重新连接SSH'
                    f'</span>'
                )
                msg.setStandardButtons(QMessageBox.Yes | QMessageBox.Ok)
                msg.setDefaultButton(QMessageBox.Yes)
                
                yes_button = msg.button(QMessageBox.Yes)
                yes_button.setText("配置sudo密码")
                
                ok_button = msg.button(QMessageBox.Ok)
                ok_button.setText("取消")
                
                result = msg.exec_()
                
                if result == QMessageBox.Yes:
                    if self._request_sudo_password():
                        self._refresh_connections()
                        QMessageBox.information(
                            self, "密码已配置",
                            "sudo密码已配置！请再次双击连接查看进程详情。"
                        )
            else:
                msg.setText(
                    f'<span style="font-size: 14px;">'
                    f'<b style="color: #dc3545;">无法获取进程PID</b><br><br>'
                    f'<b>进程信息:</b> {process_info}<br><br>'
                    f'<b>可能的原因:</b><br>'
                    f'• 非root用户缺少权限<br>'
                    f'• ss/netstat命令无法显示进程信息<br><br>'
                    f'<b>建议:</b><br>'
                    f'1. 点击"修改配置"按钮重新配置连接<br>'
                    f'2. 或者使用root用户连接'
                    f'</span>'
                )
                msg.setStandardButtons(QMessageBox.Yes | QMessageBox.Ok)
                msg.setDefaultButton(QMessageBox.Yes)
                
                yes_button = msg.button(QMessageBox.Yes)
                yes_button.setText("修改配置")
                
                ok_button = msg.button(QMessageBox.Ok)
                ok_button.setText("取消")
                
                result = msg.exec_()
                
                if result == QMessageBox.Yes:
                    self._show_config_dialog()
            
    def closeEvent(self, event):
        self._is_closing = True
        self._refresh_timer.stop()
        
        if self.monitor:
            self.monitor.stop_monitoring(timeout=5.0)
            
        if self.ssh:
            self.ssh.close()
            
        event.accept()

def main():
    app = QApplication(sys.argv)
    app.setStyle('Fusion')
    app.setApplicationName("网络连接监控工具")
    app.setApplicationVersion("2.0")
    
    window = NetworkMonitorMainWindow()
    window.show()
    
    if not window.ssh.is_connected() and not window._is_closing:
        if not window.ssh.host or not window.ssh.username:
            pass
        else:
            if not window._try_connect():
                pass
                
    sys.exit(app.exec_())

if __name__ == '__main__':
    main()
