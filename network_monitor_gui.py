#!/usr/bin/env python3
"""
网络连接监控工具GUI
"""

import sys
import os
import re
import threading
from datetime import datetime
from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QTableWidget, QTableWidgetItem, QPushButton, QLabel, QStatusBar,
    QHeaderView, QMessageBox, QDialog, QTextEdit, QSplitter, QFrame,
    QGroupBox, QSpinBox, QCheckBox
)
from PyQt5.QtCore import Qt, QTimer, pyqtSignal, QObject
from PyQt5.QtGui import QFont, QColor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from ssh_manager import SSHManager
from connection_monitor import ConnectionMonitor

class WorkerSignals(QObject):
    connections_updated = pyqtSignal(list)
    error_occurred = pyqtSignal(str)

class ProcessDetailDialog(QDialog):
    def __init__(self, ssh_manager, pid, process_name, parent=None):
        super().__init__(parent)
        self.ssh = ssh_manager
        self.pid = pid
        self.process_name = process_name
        self.setWindowTitle(f"进程详情 - PID: {pid}")
        self.setMinimumSize(600, 400)
        self._init_ui()
        self._load_details()
        
    def _init_ui(self):
        layout = QVBoxLayout(self)
        
        header_layout = QHBoxLayout()
        self.pid_label = QLabel(f"PID: {self.pid}")
        self.pid_label.setFont(QFont("Arial", 12, QFont.Bold))
        header_layout.addWidget(self.pid_label)
        
        self.name_label = QLabel(f"进程名: {self.process_name}")
        self.name_label.setFont(QFont("Arial", 12))
        header_layout.addWidget(self.name_label)
        header_layout.addStretch()
        
        self.kill_btn = QPushButton("杀死进程")
        self.kill_btn.setStyleSheet("background-color: #dc3545; color: white; font-weight: bold;")
        self.kill_btn.clicked.connect(self._kill_process)
        header_layout.addWidget(self.kill_btn)
        
        layout.addLayout(header_layout)
        
        self.detail_text = QTextEdit()
        self.detail_text.setReadOnly(True)
        self.detail_text.setFont(QFont("Monospace", 10))
        layout.addWidget(self.detail_text)
        
        button_layout = QHBoxLayout()
        button_layout.addStretch()
        
        refresh_btn = QPushButton("刷新")
        refresh_btn.clicked.connect(self._load_details)
        button_layout.addWidget(refresh_btn)
        
        close_btn = QPushButton("关闭")
        close_btn.clicked.connect(self.accept)
        button_layout.addWidget(close_btn)
        
        layout.addLayout(button_layout)
        
    def _load_details(self):
        try:
            details = self.ssh.get_process_details(self.pid)
            self.detail_text.setText(details if details else "无法获取进程详情")
        except Exception as e:
            self.detail_text.setText(f"获取进程详情失败: {e}")
            
    def _kill_process(self):
        reply = QMessageBox.question(
            self, '确认杀死进程',
            f'确定要杀死进程 PID: {self.pid} ({self.process_name}) 吗？\n此操作不可撤销！',
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )
        
        if reply == QMessageBox.Yes:
            try:
                success = self.ssh.kill_process(self.pid)
                if success:
                    QMessageBox.information(self, '成功', f'进程 {self.pid} 已成功杀死！')
                    self.accept()
                else:
                    QMessageBox.warning(self, '失败', f'无法杀死进程 {self.pid}，可能进程已经不存在。')
            except Exception as e:
                QMessageBox.critical(self, '错误', f'杀死进程时发生错误: {e}')

class ConnectionTableWidget(QTableWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._init_ui()
        self.connections = []
        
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
        
    def update_connections(self, connections):
        self.connections = connections
        self.setRowCount(len(connections))
        
        for row, conn in enumerate(connections):
            self.setItem(row, 0, QTableWidgetItem(conn.get('protocol', '').upper()))
            self.setItem(row, 1, QTableWidgetItem(conn.get('local_ip', '')))
            self.setItem(row, 2, QTableWidgetItem(conn.get('local_port', '')))
            self.setItem(row, 3, QTableWidgetItem(conn.get('peer_ip', '')))
            self.setItem(row, 4, QTableWidgetItem(conn.get('peer_port', '')))
            
            state_item = QTableWidgetItem(conn.get('state', ''))
            state = conn.get('state', '').upper()
            if 'LISTEN' in state:
                state_item.setForeground(QColor('#28a745'))
            elif 'ESTAB' in state:
                state_item.setForeground(QColor('#007bff'))
            elif 'TIME_WAIT' in state or 'CLOSE_WAIT' in state:
                state_item.setForeground(QColor('#ffc107'))
            self.setItem(row, 5, state_item)
            
            self.setItem(row, 6, QTableWidgetItem(conn.get('process_name', '-')))
            self.setItem(row, 7, QTableWidgetItem(conn.get('process_info', '-')))
            
            for col in range(self.columnCount()):
                item = self.item(row, col)
                if item:
                    item.setFlags(item.flags() & ~Qt.ItemIsEditable)
                    
    def get_selected_connection(self):
        selected = self.selectedItems()
        if selected:
            row = selected[0].row()
            if row < len(self.connections):
                return self.connections[row]
        return None

class NetworkMonitorMainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.ssh = SSHManager()
        self.monitor = None
        self.current_filter = 'all'
        self.auto_refresh = True
        self.refresh_interval = 2000
        self.connections = []
        self.connection_history = []
        
        self.setWindowTitle("网络连接监控工具 - Hack Edition")
        self.setMinimumSize(1200, 700)
        self.setStyleSheet("""
            QMainWindow {
                background-color: #1e1e1e;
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
                padding: 0 3px 0 3px;
            }
            QPushButton {
                background-color: #0e639c;
                color: white;
                border: none;
                padding: 8px 16px;
                border-radius: 4px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #1177bb;
            }
            QPushButton:pressed {
                background-color: #0d5a8a;
            }
            QPushButton:disabled {
                background-color: #555555;
            }
            QTableWidget {
                background-color: #252526;
                alternate-background-color: #2d2d2d;
                color: #d4d4d4;
                gridline-color: #3c3c3c;
                selection-background-color: #094771;
            }
            QTableWidget::item {
                padding: 5px;
            }
            QHeaderView::section {
                background-color: #3c3c3c;
                color: #d4d4d4;
                padding: 5px;
                border: 1px solid #555555;
                font-weight: bold;
            }
            QStatusBar {
                background-color: #007acc;
                color: white;
            }
            QLabel {
                color: #d4d4d4;
            }
            QTextEdit {
                background-color: #1e1e1e;
                color: #d4d4d4;
                border: 1px solid #3c3c3c;
            }
            QSpinBox {
                background-color: #3c3c3c;
                color: #d4d4d4;
                border: 1px solid #555555;
                padding: 5px;
            }
            QCheckBox {
                color: #d4d4d4;
            }
            QDialog {
                background-color: #1e1e1e;
            }
            QMessageBox {
                background-color: #1e1e1e;
            }
        """)
        
        self._init_ui()
        self._init_connections()
        self._start_monitoring()
        
    def _init_ui(self):
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)
        main_layout.setSpacing(10)
        main_layout.setContentsMargins(10, 10, 10, 10)
        
        filter_group = QGroupBox("快捷筛选")
        filter_layout = QHBoxLayout(filter_group)
        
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
            btn.setStyleSheet(f"""
                QPushButton {{
                    background-color: {color};
                    color: white;
                    border: none;
                    padding: 10px 20px;
                    border-radius: 5px;
                    font-weight: bold;
                    font-size: 14px;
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
        
        self.all_btn = self.filter_buttons['all']
        self.all_btn.setChecked(True)
        
        main_layout.addWidget(filter_group)
        
        control_group = QGroupBox("控制")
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
        control_layout.addWidget(self.refresh_btn)
        
        self.reconnect_btn = QPushButton("重新连接SSH")
        self.reconnect_btn.clicked.connect(self._reconnect_ssh)
        control_layout.addWidget(self.reconnect_btn)
        
        control_layout.addStretch()
        
        self.connection_status_label = QLabel("SSH状态: 未连接")
        self.connection_status_label.setStyleSheet("color: #dc3545; font-weight: bold;")
        control_layout.addWidget(self.connection_status_label)
        
        main_layout.addWidget(control_group)
        
        table_group = QGroupBox("网络连接列表 (双击查看进程详情，右键可杀死进程)")
        table_layout = QVBoxLayout(table_group)
        
        self.connection_table = ConnectionTableWidget()
        self.connection_table.itemDoubleClicked.connect(self._on_item_double_clicked)
        self.connection_table.setContextMenuPolicy(Qt.CustomContextMenu)
        self.connection_table.customContextMenuRequested.connect(self._show_context_menu)
        table_layout.addWidget(self.connection_table)
        
        main_layout.addWidget(table_group, stretch=1)
        
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        
        self.total_count_label = QLabel("总连接数: 0")
        self.status_bar.addWidget(self.total_count_label)
        
        self.status_bar.addPermanentWidget(QLabel(" | "))
        
        self.trend_label = QLabel("趋势: 稳定")
        self.status_bar.addPermanentWidget(self.trend_label)
        
        self.status_bar.addPermanentWidget(QLabel(" | "))
        
        self.filtered_count_label = QLabel("筛选后: 0")
        self.status_bar.addPermanentWidget(self.filtered_count_label)
        
        self.status_bar.addPermanentWidget(QLabel(" | "))
        
        self.last_update_label = QLabel("最后更新: --")
        self.status_bar.addPermanentWidget(self.last_update_label)
        
    def _init_connections(self):
        self.refresh_timer = QTimer()
        self.refresh_timer.timeout.connect(self._refresh_connections)
        
    def _start_monitoring(self):
        self._reconnect_ssh()
        if self.auto_refresh:
            self.refresh_timer.start(self.refresh_interval)
            
    def _reconnect_ssh(self):
        try:
            if self.ssh.connect():
                self.monitor = ConnectionMonitor(self.ssh)
                self.monitor.set_update_callback(self._on_connections_updated)
                self.connection_status_label.setText("SSH状态: 已连接")
                self.connection_status_label.setStyleSheet("color: #28a745; font-weight: bold;")
                self._refresh_connections()
            else:
                self.connection_status_label.setText("SSH状态: 连接失败")
                self.connection_status_label.setStyleSheet("color: #dc3545; font-weight: bold;")
        except Exception as e:
            self.connection_status_label.setText(f"SSH状态: 错误 - {str(e)[:30]}")
            self.connection_status_label.setStyleSheet("color: #dc3545; font-weight: bold;")
            
    def _on_filter_clicked(self, filter_id):
        for fid, btn in self.filter_buttons.items():
            if fid != filter_id:
                btn.setChecked(False)
        self.filter_buttons[filter_id].setChecked(True)
        self.current_filter = filter_id
        self._update_table_display()
        
    def _on_auto_refresh_changed(self, state):
        self.auto_refresh = state == Qt.Checked
        if self.auto_refresh:
            self.refresh_timer.start(self.refresh_interval)
        else:
            self.refresh_timer.stop()
            
    def _on_interval_changed(self, value):
        self.refresh_interval = value * 1000
        if self.auto_refresh:
            self.refresh_timer.stop()
            self.refresh_timer.start(self.refresh_interval)
            
    def _manual_refresh(self):
        self._refresh_connections()
        
    def _refresh_connections(self):
        if not self.monitor:
            return
        try:
            self.connections = self.monitor.get_all_connections()
            self.connection_history.append({
                'timestamp': datetime.now(),
                'count': len(self.connections)
            })
            if len(self.connection_history) > 50:
                self.connection_history = self.connection_history[-50:]
            self._update_table_display()
            self._update_status_bar()
        except Exception as e:
            print(f"刷新连接时出错: {e}")
            
    def _on_connections_updated(self, connections):
        pass
        
    def _update_table_display(self):
        if self.monitor:
            filtered = self.monitor.filter_connections(self.connections, self.current_filter)
            self.connection_table.update_connections(filtered)
            self.filtered_count_label.setText(f"筛选后: {len(filtered)}")
            
    def _update_status_bar(self):
        total = len(self.connections)
        self.total_count_label.setText(f"总连接数: {total}")
        
        trend = self._calculate_trend()
        if trend == 'rising':
            self.trend_label.setText("趋势: 上升 ↑")
            self.trend_label.setStyleSheet("color: #dc3545;")
        elif trend == 'falling':
            self.trend_label.setText("趋势: 下降 ↓")
            self.trend_label.setStyleSheet("color: #28a745;")
        else:
            self.trend_label.setText("趋势: 稳定 →")
            self.trend_label.setStyleSheet("color: #ffc107;")
            
        self.last_update_label.setText(f"最后更新: {datetime.now().strftime('%H:%M:%S')}")
        
    def _calculate_trend(self):
        if len(self.connection_history) < 3:
            return 'stable'
        recent = self.connection_history[-5:]
        if len(recent) < 2:
            return 'stable'
        first = recent[0]['count']
        last = recent[-1]['count']
        if last > first:
            return 'rising'
        elif last < first:
            return 'falling'
        return 'stable'
        
    def _on_item_double_clicked(self, item):
        conn = self.connection_table.get_selected_connection()
        if conn:
            process_info = conn.get('process_info', '')
            pid = self._extract_pid(process_info)
            process_name = conn.get('process_name', '未知')
            
            if pid and pid != '-':
                dialog = ProcessDetailDialog(self.ssh, pid, process_name, self)
                dialog.exec_()
            else:
                QMessageBox.information(
                    self, '提示',
                    f'无法获取进程PID。\n\n进程信息: {process_info}\n\n可能需要root权限才能查看进程信息。'
                )
                
    def _show_context_menu(self, pos):
        from PyQt5.QtWidgets import QMenu, QAction
        conn = self.connection_table.get_selected_connection()
        if not conn:
            return
            
        menu = QMenu(self)
        menu.setStyleSheet("""
            QMenu {
                background-color: #252526;
                color: #d4d4d4;
                border: 1px solid #3c3c3c;
            }
            QMenu::item {
                padding: 8px 20px;
            }
            QMenu::item:selected {
                background-color: #094771;
            }
        """)
        
        detail_action = QAction("查看进程详情", self)
        detail_action.triggered.connect(lambda: self._on_item_double_clicked(None))
        menu.addAction(detail_action)
        
        kill_action = QAction("杀死进程", self)
        kill_action.triggered.connect(self._kill_selected_process)
        menu.addAction(kill_action)
        
        menu.exec_(self.connection_table.viewport().mapToGlobal(pos))
        
    def _kill_selected_process(self):
        conn = self.connection_table.get_selected_connection()
        if not conn:
            return
            
        process_info = conn.get('process_info', '')
        pid = self._extract_pid(process_info)
        process_name = conn.get('process_name', '未知')
        
        if not pid or pid == '-':
            QMessageBox.warning(
                self, '警告',
                f'无法获取进程PID，无法杀死进程。\n\n进程信息: {process_info}'
            )
            return
            
        reply = QMessageBox.question(
            self, '确认杀死进程',
            f'确定要杀死以下进程吗？\n\n'
            f'PID: {pid}\n'
            f'进程名: {process_name}\n'
            f'连接: {conn.get("protocol", "").upper()} '
            f'{conn.get("local_ip", "")}:{conn.get("local_port", "")} -> '
            f'{conn.get("peer_ip", "")}:{conn.get("peer_port", "")}\n\n'
            f'此操作不可撤销！',
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )
        
        if reply == QMessageBox.Yes:
            try:
                success = self.ssh.kill_process(pid)
                if success:
                    QMessageBox.information(self, '成功', f'进程 {pid} 已成功杀死！')
                    self._refresh_connections()
                else:
                    QMessageBox.warning(self, '失败', f'无法杀死进程 {pid}，可能进程已经不存在。')
            except Exception as e:
                QMessageBox.critical(self, '错误', f'杀死进程时发生错误: {e}')
                
    def _extract_pid(self, process_info):
        if not process_info or process_info == '-':
            return None
        import re
        match = re.search(r'pid=(\d+)', process_info)
        if match:
            return match.group(1)
        match = re.search(r'\(\"[^\"]+\",pid=(\d+)', process_info)
        if match:
            return match.group(1)
        match = re.search(r'/(\d+)/', process_info)
        if match:
            return match.group(1)
        match = re.search(r'^(\d+)', process_info)
        if match:
            return match.group(1)
        return None
        
    def closeEvent(self, event):
        self.refresh_timer.stop()
        if self.monitor:
            self.monitor.stop_monitoring()
        if self.ssh:
            self.ssh.close()
        event.accept()

def main():
    app = QApplication(sys.argv)
    app.setStyle('Fusion')
    
    window = NetworkMonitorMainWindow()
    window.show()
    
    sys.exit(app.exec_())

if __name__ == '__main__':
    main()
