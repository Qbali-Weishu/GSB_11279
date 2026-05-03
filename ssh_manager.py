import paramiko
import os
import time
import re
from dotenv import load_dotenv
from typing import Optional, Callable, Tuple, List, Dict, Any

class SSHError(Exception):
    pass

class SSHConnectionError(SSHError):
    pass

class SSHPermissionError(SSHError):
    pass

class SSHCommandError(SSHError):
    pass

class SSHManager:
    def __init__(self):
        load_dotenv()
        self.host = os.getenv('host')
        self.username = os.getenv('username')
        self.password = os.getenv('password')
        self.sudo_password = os.getenv('sudo_password', self.password)
        self.client: Optional[paramiko.SSHClient] = None
        self.sftp = None
        self._connection_callbacks: Dict[str, Callable] = {}
        self._last_error: Optional[Exception] = None
        
        self._sudo_available: Optional[bool] = None
        self._sudo_failed_reason: Optional[str] = None
        self._sudo_password_callback: Optional[Callable] = None
        
    def set_sudo_password(self, password: str):
        self.sudo_password = password
        self._sudo_available = None
        self._sudo_failed_reason = None
        
    def set_sudo_password_callback(self, callback: Callable):
        self._sudo_password_callback = callback
        
    def is_sudo_available(self) -> Optional[bool]:
        return self._sudo_available
        
    def get_sudo_failed_reason(self) -> Optional[str]:
        return self._sudo_failed_reason
        
    def needs_sudo_password(self) -> bool:
        return self._sudo_available is False and 'password' in (self._sudo_failed_reason or '').lower()
        
    def set_connection_callback(self, event: str, callback: Callable):
        self._connection_callbacks[event] = callback
        
    def _trigger_callback(self, event: str, *args, **kwargs):
        if event in self._connection_callbacks:
            try:
                self._connection_callbacks[event](*args, **kwargs)
            except Exception as e:
                print(f"Callback error: {e}")
                
    def get_last_error(self) -> Optional[Exception]:
        return self._last_error
        
    def connect(self, timeout: int = 15) -> bool:
        self._last_error = None
        
        if self.client and self.client.get_transport() and self.client.get_transport().is_active():
            return True
            
        if not self.host or not self.username:
            self._last_error = SSHConnectionError("缺少SSH连接配置 (host或username为空)")
            self._trigger_callback('connection_error', self._last_error)
            return False
            
        try:
            self.client = paramiko.SSHClient()
            self.client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
            
            connect_kwargs = {
                'hostname': self.host,
                'username': self.username,
                'timeout': timeout,
                'banner_timeout': timeout,
            }
            
            if self.password:
                connect_kwargs['password'] = self.password
                
            self.client.connect(**connect_kwargs)
            
            try:
                self.sftp = self.client.open_sftp()
            except Exception as e:
                print(f"SFTP打开警告: {e}")
                
            self._trigger_callback('connected')
            return True
            
        except paramiko.AuthenticationException as e:
            self._last_error = SSHConnectionError(f"认证失败: {e}")
            self._trigger_callback('connection_error', self._last_error)
            return False
        except paramiko.SSHException as e:
            self._last_error = SSHConnectionError(f"SSH协议错误: {e}")
            self._trigger_callback('connection_error', self._last_error)
            return False
        except TimeoutError as e:
            self._last_error = SSHConnectionError(f"连接超时: {e}")
            self._trigger_callback('connection_error', self._last_error)
            return False
        except Exception as e:
            self._last_error = SSHConnectionError(f"连接错误: {e}")
            self._trigger_callback('connection_error', self._last_error)
            return False
            
    def is_connected(self) -> bool:
        return (self.client is not None and 
                self.client.get_transport() is not None and 
                self.client.get_transport().is_active())
                
    def execute_command(
        self, 
        command: str, 
        timeout: int = 15,
        use_sudo: bool = False,
        sudo_password_callback: Optional[Callable] = None
    ) -> Tuple[Optional[str], Optional[str]]:
        if not self.is_connected():
            if not self.connect():
                return None, "未连接到SSH服务器"
                
        try:
            full_command = command
            if use_sudo:
                full_command = f"sudo -S -p '' {command}"
                
            stdin, stdout, stderr = self.client.exec_command(
                full_command,
                timeout=timeout,
                get_pty=True
            )
            
            if use_sudo and self.sudo_password:
                stdin.write(self.sudo_password + '\n')
                stdin.flush()
                
            output = stdout.read().decode('utf-8', errors='ignore')
            error = stderr.read().decode('utf-8', errors='ignore')
            
            if use_sudo and ('[sudo] password' in error or 'password' in error.lower() or 'Permission denied' in error):
                if sudo_password_callback:
                    new_password = sudo_password_callback()
                    if new_password:
                        self.sudo_password = new_password
                        return self.execute_command(command, timeout, use_sudo, None)
                        
                return output, f"权限不足: {error}"
                
            return output, error
            
        except Exception as e:
            self._last_error = e
            return None, str(e)
            
    def execute_command_with_sudo_retry(
        self,
        command: str,
        timeout: int = 15,
        sudo_password_callback: Optional[Callable] = None
    ) -> Tuple[Optional[str], Optional[str], bool]:
        output, error = self.execute_command(command, timeout, use_sudo=False)
        
        needs_sudo = False
        if error and any(keyword in error.lower() for keyword in ['permission denied', 'access denied', 'operation not permitted']):
            needs_sudo = True
            
        if not output or needs_sudo:
            actual_callback = sudo_password_callback or self._sudo_password_callback
            
            output, error = self.execute_command(command, timeout, use_sudo=True, sudo_password_callback=actual_callback)
            
            if error and any(keyword in error.lower() for keyword in ['permission denied', '[sudo] password', 'incorrect password']):
                self._sudo_available = False
                self._sudo_failed_reason = error
                
                if actual_callback and ('[sudo] password' in error or 'password' in error.lower()):
                    new_password = actual_callback()
                    if new_password:
                        self.sudo_password = new_password
                        output, error = self.execute_command(command, timeout, use_sudo=True, sudo_password_callback=None)
                        if output and not ('permission denied' in (error or '').lower()):
                            self._sudo_available = True
                            self._sudo_failed_reason = None
                            return output, error, True
                        
                return output, error, True
            
            if output and output.strip():
                self._sudo_available = True
                self._sudo_failed_reason = None
                
            return output, error, True
            
        return output, error, False
        
    def get_network_connections(self) -> List[Dict[str, Any]]:
        commands = [
            ('ss -tulnp 2>/dev/null', True),
            ('netstat -tulnp 2>/dev/null', True),
        ]
        
        connections = []
        used_sudo = False
        
        for cmd, try_sudo in commands:
            if try_sudo:
                output, error, used_sudo = self.execute_command_with_sudo_retry(cmd)
            else:
                output, error = self.execute_command(cmd)
                
            if output and output.strip():
                connections = self._parse_ss_output(output)
                if connections:
                    break
                    
        if not connections:
            output, error, used_sudo = self.execute_command_with_sudo_retry('cat /proc/net/tcp /proc/net/tcp6 2>/dev/null')
            if output:
                connections = self._parse_proc_net_output(output, 'tcp')
                
        return connections
        
    def get_tcp_connections(self) -> List[Dict[str, Any]]:
        commands = [
            ('ss -tnp 2>/dev/null', True),
            ('netstat -tnp 2>/dev/null', True),
        ]
        
        connections = []
        
        for cmd, try_sudo in commands:
            if try_sudo:
                output, error, _ = self.execute_command_with_sudo_retry(cmd)
            else:
                output, error = self.execute_command(cmd)
                
            if output and output.strip():
                connections = self._parse_ss_output(output)
                if connections:
                    for conn in connections:
                        conn['protocol'] = 'tcp'
                    break
                    
        return connections
        
    def get_all_connections(self) -> List[Dict[str, Any]]:
        tcp_conns = self.get_tcp_connections()
        network_conns = self.get_network_connections()
        
        seen = set()
        all_conns = []
        
        for conn in network_conns:
            key = (
                conn.get('protocol', ''),
                conn.get('local_ip', ''),
                conn.get('local_port', ''),
                conn.get('peer_ip', ''),
                conn.get('peer_port', '')
            )
            if key not in seen:
                seen.add(key)
                all_conns.append(conn)
                
        for conn in tcp_conns:
            key = (
                conn.get('protocol', ''),
                conn.get('local_ip', ''),
                conn.get('local_port', ''),
                conn.get('peer_ip', ''),
                conn.get('peer_port', '')
            )
            if key not in seen:
                seen.add(key)
                all_conns.append(conn)
                
        return all_conns
        
    def _parse_ss_output(self, output: str) -> List[Dict[str, Any]]:
        connections = []
        lines = output.strip().split('\n')
        
        if not lines:
            return connections
            
        header_skipped = False
        for line in lines:
            line = line.strip()
            if not line:
                continue
                
            if not header_skipped and (line.lower().startswith('state') or line.lower().startswith('netid')):
                header_skipped = True
                continue
                
            parts = line.split()
            if len(parts) < 4:
                continue
                
            proto = ''
            state = '-'
            local_addr = ''
            peer_addr = ''
            process_info = '-'
            
            if len(parts) >= 6 and (parts[0].lower() in ['tcp', 'udp', 'raw', 'u_str', 'u_dgr']):
                proto = parts[0].lower()
                state = parts[1] if len(parts) > 1 else '-'
                local_addr = parts[4] if len(parts) > 4 else ''
                peer_addr = parts[5] if len(parts) > 5 else ''
                if len(parts) > 6:
                    process_info = ' '.join(parts[6:])
            elif len(parts) >= 5:
                proto = 'tcp'
                state = parts[0]
                local_addr = parts[3] if len(parts) > 3 else ''
                peer_addr = parts[4] if len(parts) > 4 else ''
                if len(parts) > 5:
                    process_info = ' '.join(parts[5:])
                    
            if not local_addr:
                continue
                
            local_ip, local_port = self._parse_address(local_addr)
            peer_ip, peer_port = self._parse_address(peer_addr)
            process_name = self._extract_process_name(process_info)
            
            connections.append({
                'protocol': proto,
                'state': state,
                'local_ip': local_ip,
                'local_port': local_port,
                'peer_ip': peer_ip,
                'peer_port': peer_port,
                'process_name': process_name,
                'process_info': process_info
            })
            
        return connections
        
    def _parse_proc_net_output(self, output: str, protocol: str) -> List[Dict[str, Any]]:
        connections = []
        lines = output.strip().split('\n')
        
        state_map = {
            '01': 'ESTABLISHED',
            '02': 'SYN_SENT',
            '03': 'SYN_RECV',
            '04': 'FIN_WAIT1',
            '05': 'FIN_WAIT2',
            '06': 'TIME_WAIT',
            '07': 'CLOSE',
            '08': 'CLOSE_WAIT',
            '09': 'LAST_ACK',
            '0A': 'LISTEN',
            '0B': 'CLOSING',
        }
        
        header_skipped = False
        for line in lines:
            line = line.strip()
            if not line:
                continue
                
            if not header_skipped and 'local_address' in line.lower():
                header_skipped = True
                continue
                
            parts = line.split()
            if len(parts) < 4:
                continue
                
            try:
                local_full = parts[1]
                remote_full = parts[2]
                state_hex = parts[3]
                
                local_ip_hex, local_port_hex = local_full.split(':')
                remote_ip_hex, remote_port_hex = remote_full.split(':')
                
                local_ip = self._hex_to_ip(local_ip_hex)
                local_port = str(int(local_port_hex, 16))
                remote_ip = self._hex_to_ip(remote_ip_hex)
                remote_port = str(int(remote_port_hex, 16))
                
                state = state_map.get(state_hex.upper(), state_hex)
                
                connections.append({
                    'protocol': protocol,
                    'state': state,
                    'local_ip': local_ip,
                    'local_port': local_port,
                    'peer_ip': remote_ip,
                    'peer_port': remote_port,
                    'process_name': '-',
                    'process_info': '-'
                })
            except Exception as e:
                continue
                
        return connections
        
    def _hex_to_ip(self, hex_str: str) -> str:
        try:
            if len(hex_str) == 8:
                parts = [int(hex_str[i:i+2], 16) for i in range(0, 8, 2)]
                return f"{parts[3]}.{parts[2]}.{parts[1]}.{parts[0]}"
            elif len(hex_str) == 32:
                parts = []
                for i in range(0, 32, 4):
                    word = hex_str[i:i+4]
                    parts.append(f"{int(word[2:4], 16):02x}{int(word[0:2], 16):02x}")
                groups = []
                for i in range(0, 8, 2):
                    groups.append(f"{parts[i+1]}{parts[i]}")
                return ':'.join(groups)
        except:
            pass
        return hex_str
        
    def _parse_address(self, addr: str) -> Tuple[str, str]:
        if not addr or addr == '-' or addr == '*:*':
            return '*', '*'
        try:
            if ']' in addr:
                match = re.match(r'\[([^\]]+)\]:(\d+|\*)', addr)
                if match:
                    return match.group(1), match.group(2)
                    
            if ':' in addr:
                last_colon = addr.rfind(':')
                ip = addr[:last_colon]
                port = addr[last_colon + 1:]
                
                if ip.startswith('[') and ip.endswith(']'):
                    ip = ip[1:-1]
                    
                return ip, port
                
            return addr, '*'
        except:
            return addr, '*'
            
    def _extract_process_name(self, process_info: str) -> str:
        if not process_info or process_info == '-':
            return '-'
            
        match = re.search(r'users:\(\("([^"]+)"', process_info)
        if match:
            return match.group(1)
            
        match = re.search(r'"([^"]+)"', process_info)
        if match:
            return match.group(1)
            
        match = re.search(r'/([^/\s]+)\s', process_info)
        if match:
            return match.group(1)
            
        match = re.search(r'pid=(\d+)', process_info)
        if match:
            return f"PID:{match.group(1)}"
            
        return process_info[:30] if process_info else '-'
        
    def extract_pid(self, process_info: str) -> Optional[str]:
        if not process_info or process_info == '-':
            return None
            
        match = re.search(r'pid=(\d+)', process_info)
        if match:
            return match.group(1)
            
        match = re.search(r'\(\"[^\"]+\",pid=(\d+)', process_info)
        if match:
            return match.group(1)
            
        match = re.search(r'/proc/(\d+)/', process_info)
        if match:
            return match.group(1)
            
        return None
        
    def get_process_details(self, pid: str) -> str:
        if not pid or pid == '-':
            return "无效的PID"
            
        commands = [
            (f'ps -p {pid} -o pid,ppid,user,stat,start,time,comm,cmd 2>/dev/null', True),
            (f'cat /proc/{pid}/status 2>/dev/null', True),
            (f'cat /proc/{pid}/cmdline 2>/dev/null | tr "\\0" " "', True),
            (f'lsof -p {pid} 2>/dev/null | head -30', True),
        ]
        
        all_output = []
        all_output.append("=" * 60)
        all_output.append(f"进程详情 - PID: {pid}")
        all_output.append("=" * 60)
        
        for cmd, try_sudo in commands:
            if try_sudo:
                output, error, _ = self.execute_command_with_sudo_retry(cmd)
            else:
                output, error = self.execute_command(cmd)
                
            if output and output.strip():
                all_output.append(f"\n--- {cmd.split()[0]} ---\n")
                all_output.append(output.strip())
                
        if len(all_output) <= 3:
            return f"无法获取进程 {pid} 的详细信息。可能需要root权限或进程已不存在。"
            
        return '\n'.join(all_output)
        
    def kill_process(self, pid: str, signal: str = '9') -> Tuple[bool, str]:
        if not pid or pid == '-':
            return False, "无效的PID"
            
        command = f'kill -{signal} {pid}'
        output, error, used_sudo = self.execute_command_with_sudo_retry(command)
        
        if error and 'No such process' in error:
            return False, f"进程 {pid} 不存在"
            
        if error and 'Operation not permitted' in error:
            return False, f"权限不足，无法杀死进程 {pid}"
            
        if error and error.strip():
            return False, f"杀死进程时出错: {error}"
            
        return True, f"进程 {pid} 已成功杀死"
        
    def start_nc_listener(self, port: int) -> Optional[str]:
        commands = [
            (f'nc -l -p {port} > /dev/null 2>&1 & echo $!', False),
            (f'ncat -l -p {port} > /dev/null 2>&1 & echo $!', False),
            (f'/bin/nc -l -p {port} > /dev/null 2>&1 & echo $!', False),
        ]
        
        for cmd, _ in commands:
            output, error = self.execute_command(cmd)
            if output and output.strip().isdigit():
                return output.strip()
                
        command = f'nohup sh -c "nc -l -p {port}" > /dev/null 2>&1 & echo $!'
        output, error = self.execute_command(command)
        if output and output.strip().isdigit():
            return output.strip()
            
        return None
        
    def stop_process(self, pid: str) -> bool:
        success, _ = self.kill_process(pid)
        return success
        
    def check_port_listening(self, port: int) -> Tuple[bool, List[Dict]]:
        connections = self.get_all_connections()
        port_str = str(port)
        
        listening = []
        for conn in connections:
            if conn.get('local_port') == port_str:
                state = conn.get('state', '').upper()
                if 'LISTEN' in state or conn.get('peer_port') in ['*', '']:
                    listening.append(conn)
                    
        return len(listening) > 0, listening
        
    def find_connection_by_port(self, port: int) -> Optional[Dict[str, Any]]:
        connections = self.get_all_connections()
        port_str = str(port)
        
        for conn in connections:
            if conn.get('local_port') == port_str:
                return conn
            if conn.get('peer_port') == port_str:
                return conn
                
        return None
        
    def close(self):
        try:
            if self.sftp:
                self.sftp.close()
                self.sftp = None
        except:
            pass
            
        try:
            if self.client:
                self.client.close()
                self.client = None
        except:
            pass
            
        self._trigger_callback('disconnected')
        
    def __enter__(self):
        self.connect()
        return self
        
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()
        return False
