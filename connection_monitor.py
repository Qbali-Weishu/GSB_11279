#!/usr/bin/env python3
"""
网络连接监控核心模块
"""

import time
import threading
from collections import deque
from typing import List, Dict, Any, Callable, Optional

class ConnectionMonitor:
    def __init__(self, ssh_manager):
        self.ssh = ssh_manager
        self.connections: List[Dict[str, Any]] = []
        self.connection_history: deque = deque(maxlen=100)
        self.change_history: deque = deque(maxlen=100)
        self.is_monitoring = False
        self.monitor_thread: Optional[threading.Thread] = None
        self.update_callback: Optional[Callable] = None
        self.refresh_interval = 2.0
        self.last_count = 0
        
    def set_update_callback(self, callback: Callable):
        self.update_callback = callback
        
    def get_all_connections(self) -> List[Dict[str, Any]]:
        return self.ssh.get_all_connections()
    
    def get_listening_connections(self) -> List[Dict[str, Any]]:
        all_conns = self.get_all_connections()
        return [
            conn for conn in all_conns 
            if conn['state'] in ['LISTEN', 'LISTENING', 'UNCONN'] 
            or conn['peer_ip'] in ['*', '0.0.0.0', '::', '::1']
            or conn['peer_port'] == '*'
        ]
    
    def get_established_connections(self) -> List[Dict[str, Any]]:
        all_conns = self.get_all_connections()
        return [
            conn for conn in all_conns 
            if conn['state'] in ['ESTAB', 'ESTABLISHED', 'ESTABLISH']
        ]
    
    def get_outbound_connections(self) -> List[Dict[str, Any]]:
        all_conns = self.get_all_connections()
        return [
            conn for conn in all_conns 
            if conn['peer_ip'] not in ['*', '0.0.0.0', '::', '::1', '127.0.0.1']
            and conn['peer_ip'] != ''
            and conn['state'] not in ['LISTEN', 'LISTENING', 'UNCONN']
        ]
    
    def get_tcp_connections(self) -> List[Dict[str, Any]]:
        all_conns = self.get_all_connections()
        return [conn for conn in all_conns if 'tcp' in conn['protocol'].lower()]
    
    def get_udp_connections(self) -> List[Dict[str, Any]]:
        all_conns = self.get_all_connections()
        return [conn for conn in all_conns if 'udp' in conn['protocol'].lower()]
    
    def filter_connections(self, connections: List[Dict[str, Any]], 
                           filter_type: str = 'all') -> List[Dict[str, Any]]:
        if filter_type == 'all':
            return connections
        elif filter_type == 'listening':
            return [
                conn for conn in connections 
                if conn['state'] in ['LISTEN', 'LISTENING', 'UNCONN'] 
                or conn['peer_ip'] in ['*', '0.0.0.0', '::', '::1']
                or conn['peer_port'] == '*'
            ]
        elif filter_type == 'established':
            return [
                conn for conn in connections 
                if conn['state'] in ['ESTAB', 'ESTABLISHED', 'ESTABLISH']
            ]
        elif filter_type == 'outbound':
            return [
                conn for conn in connections 
                if conn['peer_ip'] not in ['*', '0.0.0.0', '::', '::1', '127.0.0.1']
                and conn['peer_ip'] != ''
                and conn['state'] not in ['LISTEN', 'LISTENING', 'UNCONN']
            ]
        elif filter_type == 'tcp':
            return [conn for conn in connections if 'tcp' in conn['protocol'].lower()]
        elif filter_type == 'udp':
            return [conn for conn in connections if 'udp' in conn['protocol'].lower()]
        return connections
    
    def _monitor_loop(self):
        while self.is_monitoring:
            try:
                new_connections = self.get_all_connections()
                self._check_for_changes(new_connections)
                self.connections = new_connections
                self.connection_history.append({
                    'timestamp': time.time(),
                    'count': len(new_connections)
                })
                if self.update_callback:
                    self.update_callback(new_connections)
            except Exception as e:
                print(f"监控循环错误: {e}")
            time.sleep(self.refresh_interval)
    
    def _check_for_changes(self, new_connections: List[Dict[str, Any]]):
        new_count = len(new_connections)
        if new_count != self.last_count:
            change = new_count - self.last_count
            self.change_history.append({
                'timestamp': time.time(),
                'change': change,
                'old_count': self.last_count,
                'new_count': new_count
            })
            self.last_count = new_count
    
    def start_monitoring(self, interval: float = 2.0):
        if self.is_monitoring:
            return
        self.refresh_interval = interval
        self.is_monitoring = True
        self.last_count = len(self.get_all_connections())
        self.monitor_thread = threading.Thread(target=self._monitor_loop, daemon=True)
        self.monitor_thread.start()
    
    def stop_monitoring(self):
        self.is_monitoring = False
        if self.monitor_thread:
            self.monitor_thread.join(timeout=5.0)
            self.monitor_thread = None
    
    def get_connection_count_history(self) -> List[Dict[str, Any]]:
        return list(self.connection_history)
    
    def get_change_history(self) -> List[Dict[str, Any]]:
        return list(self.change_history)
    
    def get_current_count(self) -> int:
        return len(self.connections)
    
    def get_trend(self, window: int = 10) -> str:
        history = self.get_connection_count_history()
        if len(history) < 2:
            return 'stable'
        recent = history[-window:]
        if len(recent) < 2:
            return 'stable'
        first_count = recent[0]['count']
        last_count = recent[-1]['count']
        if last_count > first_count:
            return 'rising'
        elif last_count < first_count:
            return 'falling'
        return 'stable'
