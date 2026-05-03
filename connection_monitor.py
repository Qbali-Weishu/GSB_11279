#!/usr/bin/env python3
"""
网络连接监控核心模块 - 使用事件标志确保安全线程退出
"""

import time
import threading
from collections import deque
from typing import List, Dict, Any, Callable, Optional, Tuple
from dataclasses import dataclass

@dataclass
class ConnectionSnapshot:
    timestamp: float
    total_count: int
    tcp_count: int
    udp_count: int
    listening_count: int
    established_count: int
    outbound_count: int
    
class ConnectionDiff:
    def __init__(self):
        self.added: List[Dict[str, Any]] = []
        self.removed: List[Dict[str, Any]] = []
        self.changed: List[Dict[str, Any]] = []
        
class ConnectionMonitor:
    def __init__(self, ssh_manager):
        self.ssh = ssh_manager
        self.connections: List[Dict[str, Any]] = []
        self._previous_connections: List[Dict[str, Any]] = []
        
        self._stop_event = threading.Event()
        self._monitor_thread: Optional[threading.Thread] = None
        
        self._connection_history: deque = deque(maxlen=200)
        self._snapshot_history: deque = deque(maxlen=100)
        self._change_history: deque = deque(maxlen=100)
        
        self.update_callback: Optional[Callable[[List[Dict[str, Any]]], None]] = None
        self.change_callback: Optional[Callable[[ConnectionDiff], None]] = None
        self.error_callback: Optional[Callable[[Exception], None]] = None
        
        self.refresh_interval = 2.0
        self._lock = threading.Lock()
        
    def set_update_callback(self, callback: Callable[[List[Dict[str, Any]]], None]):
        self.update_callback = callback
        
    def set_change_callback(self, callback: Callable[[ConnectionDiff], None]):
        self.change_callback = callback
        
    def set_error_callback(self, callback: Callable[[Exception], None]):
        self.error_callback = callback
        
    def _get_connection_key(self, conn: Dict[str, Any]) -> Tuple:
        return (
            conn.get('protocol', ''),
            conn.get('local_ip', ''),
            conn.get('local_port', ''),
            conn.get('peer_ip', ''),
            conn.get('peer_port', '')
        )
        
    def get_all_connections(self) -> List[Dict[str, Any]]:
        try:
            return self.ssh.get_all_connections()
        except Exception as e:
            if self.error_callback:
                self.error_callback(e)
            return []
        
    def get_listening_connections(self, connections: Optional[List] = None) -> List[Dict[str, Any]]:
        conns = connections if connections is not None else self.get_all_connections()
        result = []
        for conn in conns:
            state = conn.get('state', '').upper()
            peer_ip = conn.get('peer_ip', '')
            peer_port = conn.get('peer_port', '')
            
            if ('LISTEN' in state or 
                'UNCONN' in state or
                peer_ip in ['*', '0.0.0.0', '::', '::1', ''] or
                peer_port in ['*', '']):
                result.append(conn)
        return result
    
    def get_established_connections(self, connections: Optional[List] = None) -> List[Dict[str, Any]]:
        conns = connections if connections is not None else self.get_all_connections()
        return [
            conn for conn in conns 
            if 'ESTAB' in conn.get('state', '').upper()
        ]
    
    def get_outbound_connections(self, connections: Optional[List] = None) -> List[Dict[str, Any]]:
        conns = connections if connections is not None else self.get_all_connections()
        result = []
        for conn in conns:
            peer_ip = conn.get('peer_ip', '')
            state = conn.get('state', '').upper()
            
            if (peer_ip and 
                peer_ip not in ['*', '0.0.0.0', '::', '::1', '127.0.0.1'] and
                'LISTEN' not in state and
                'UNCONN' not in state):
                result.append(conn)
        return result
    
    def get_tcp_connections(self, connections: Optional[List] = None) -> List[Dict[str, Any]]:
        conns = connections if connections is not None else self.get_all_connections()
        return [conn for conn in conns if 'tcp' in conn.get('protocol', '').lower()]
    
    def get_udp_connections(self, connections: Optional[List] = None) -> List[Dict[str, Any]]:
        conns = connections if connections is not None else self.get_all_connections()
        return [conn for conn in conns if 'udp' in conn.get('protocol', '').lower()]
    
    def filter_connections(self, connections: List[Dict[str, Any]], 
                           filter_type: str = 'all') -> List[Dict[str, Any]]:
        if filter_type == 'all':
            return connections
        elif filter_type == 'listening':
            return self.get_listening_connections(connections)
        elif filter_type == 'established':
            return self.get_established_connections(connections)
        elif filter_type == 'outbound':
            return self.get_outbound_connections(connections)
        elif filter_type == 'tcp':
            return self.get_tcp_connections(connections)
        elif filter_type == 'udp':
            return self.get_udp_connections(connections)
        return connections
        
    def _compute_diff(self, old_conns: List[Dict], new_conns: List[Dict]) -> ConnectionDiff:
        diff = ConnectionDiff()
        
        old_keys = {self._get_connection_key(c): c for c in old_conns}
        new_keys = {self._get_connection_key(c): c for c in new_conns}
        
        for key in new_keys:
            if key not in old_keys:
                diff.added.append(new_keys[key])
                
        for key in old_keys:
            if key not in new_keys:
                diff.removed.append(old_keys[key])
                
        for key in new_keys:
            if key in old_keys:
                old_conn = old_keys[key]
                new_conn = new_keys[key]
                if (old_conn.get('state') != new_conn.get('state') or
                    old_conn.get('process_name') != new_conn.get('process_name')):
                    diff.changed.append(new_conn)
                    
        return diff
        
    def _create_snapshot(self, connections: List[Dict]) -> ConnectionSnapshot:
        return ConnectionSnapshot(
            timestamp=time.time(),
            total_count=len(connections),
            tcp_count=len(self.get_tcp_connections(connections)),
            udp_count=len(self.get_udp_connections(connections)),
            listening_count=len(self.get_listening_connections(connections)),
            established_count=len(self.get_established_connections(connections)),
            outbound_count=len(self.get_outbound_connections(connections))
        )
        
    def _monitor_loop(self):
        while not self._stop_event.is_set():
            try:
                start_time = time.time()
                
                new_connections = self.get_all_connections()
                
                with self._lock:
                    diff = self._compute_diff(self._previous_connections, new_connections)
                    
                    if diff.added or diff.removed or diff.changed:
                        self._change_history.append({
                            'timestamp': time.time(),
                            'added': len(diff.added),
                            'removed': len(diff.removed),
                            'changed': len(diff.changed)
                        })
                        
                        if self.change_callback:
                            try:
                                self.change_callback(diff)
                            except Exception as e:
                                print(f"Change callback error: {e}")
                                
                    self._previous_connections = new_connections.copy()
                    self.connections = new_connections
                    
                    snapshot = self._create_snapshot(new_connections)
                    self._snapshot_history.append(snapshot)
                    self._connection_history.append({
                        'timestamp': time.time(),
                        'count': len(new_connections)
                    })
                    
                if self.update_callback:
                    try:
                        self.update_callback(new_connections)
                    except Exception as e:
                        print(f"Update callback error: {e}")
                        
                elapsed = time.time() - start_time
                sleep_time = max(0.1, self.refresh_interval - elapsed)
                
                self._stop_event.wait(timeout=sleep_time)
                
            except Exception as e:
                print(f"监控循环错误: {e}")
                if self.error_callback:
                    try:
                        self.error_callback(e)
                    except:
                        pass
                        
                if not self._stop_event.is_set():
                    self._stop_event.wait(timeout=min(5.0, self.refresh_interval))
                    
    def start_monitoring(self, interval: float = 2.0):
        with self._lock:
            if self._monitor_thread and self._monitor_thread.is_alive():
                return
                
            self.refresh_interval = interval
            self._stop_event.clear()
            
            self.connections = self.get_all_connections()
            self._previous_connections = self.connections.copy()
            
            snapshot = self._create_snapshot(self.connections)
            self._snapshot_history.append(snapshot)
            
            self._monitor_thread = threading.Thread(
                target=self._monitor_loop,
                daemon=True,
                name="ConnectionMonitorThread"
            )
            self._monitor_thread.start()
            
    def stop_monitoring(self, timeout: float = 10.0):
        self._stop_event.set()
        
        if self._monitor_thread and self._monitor_thread.is_alive():
            self._monitor_thread.join(timeout=timeout)
            if self._monitor_thread.is_alive():
                print("警告: 监控线程未能在超时时间内停止")
                
        self._monitor_thread = None
        
    def is_monitoring(self) -> bool:
        return (self._monitor_thread is not None and 
                self._monitor_thread.is_alive() and 
                not self._stop_event.is_set())
                
    def get_connection_count_history(self) -> List[Dict]:
        with self._lock:
            return list(self._connection_history)
            
    def get_snapshot_history(self) -> List[ConnectionSnapshot]:
        with self._lock:
            return list(self._snapshot_history)
            
    def get_change_history(self) -> List[Dict]:
        with self._lock:
            return list(self._change_history)
            
    def get_current_snapshot(self) -> Optional[ConnectionSnapshot]:
        with self._lock:
            if self._snapshot_history:
                return self._snapshot_history[-1]
            return None
            
    def get_current_count(self) -> int:
        with self._lock:
            return len(self.connections)
            
    def get_listening_count(self) -> int:
        with self._lock:
            return len(self.get_listening_connections(self.connections))
            
    def get_established_count(self) -> int:
        with self._lock:
            return len(self.get_established_connections(self.connections))
            
    def get_trend(self, window: int = 10, metric: str = 'total') -> str:
        with self._lock:
            snapshots = list(self._snapshot_history)
            
            if len(snapshots) < 2:
                return 'stable'
                
            recent = snapshots[-window:]
            if len(recent) < 2:
                return 'stable'
                
            metric_map = {
                'total': 'total_count',
                'tcp': 'tcp_count',
                'udp': 'udp_count',
                'listening': 'listening_count',
                'established': 'established_count',
                'outbound': 'outbound_count'
            }
            
            attr = metric_map.get(metric, 'total_count')
            first_count = getattr(recent[0], attr)
            last_count = getattr(recent[-1], attr)
            
            if last_count > first_count:
                return 'rising'
            elif last_count < first_count:
                return 'falling'
            return 'stable'
            
    def get_trend_value(self, window: int = 10, metric: str = 'total') -> int:
        with self._lock:
            snapshots = list(self._snapshot_history)
            
            if len(snapshots) < 2:
                return 0
                
            recent = snapshots[-window:]
            if len(recent) < 2:
                return 0
                
            metric_map = {
                'total': 'total_count',
                'tcp': 'tcp_count',
                'udp': 'udp_count',
                'listening': 'listening_count',
                'established': 'established_count',
                'outbound': 'outbound_count'
            }
            
            attr = metric_map.get(metric, 'total_count')
            first_count = getattr(recent[0], attr)
            last_count = getattr(recent[-1], attr)
            
            return last_count - first_count
            
    def get_connections(self) -> List[Dict[str, Any]]:
        with self._lock:
            return self.connections.copy()
            
    def find_connection_by_port(self, port: int) -> Optional[Dict[str, Any]]:
        port_str = str(port)
        with self._lock:
            for conn in self.connections:
                if conn.get('local_port') == port_str:
                    return conn
                if conn.get('peer_port') == port_str:
                    return conn
        return None
        
    def wait_for_connection(self, port: int, timeout: float = 10.0, 
                            check_interval: float = 0.5) -> Optional[Dict[str, Any]]:
        start_time = time.time()
        while time.time() - start_time < timeout:
            conn = self.find_connection_by_port(port)
            if conn:
                return conn
            time.sleep(check_interval)
        return None
        
    def wait_for_disconnection(self, port: int, timeout: float = 10.0,
                                check_interval: float = 0.5) -> bool:
        start_time = time.time()
        while time.time() - start_time < timeout:
            conn = self.find_connection_by_port(port)
            if not conn:
                return True
            time.sleep(check_interval)
        return False
