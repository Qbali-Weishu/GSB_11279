import paramiko
import os
import time
from dotenv import load_dotenv

class SSHManager:
    def __init__(self):
        load_dotenv()
        self.host = os.getenv('host')
        self.username = os.getenv('username')
        self.password = os.getenv('password')
        self.client = None
        self.sftp = None
        
    def connect(self):
        if self.client and self.client.get_transport() and self.client.get_transport().is_active():
            return True
        try:
            self.client = paramiko.SSHClient()
            self.client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
            self.client.connect(
                hostname=self.host,
                username=self.username,
                password=self.password,
                timeout=10,
                banner_timeout=10
            )
            self.sftp = self.client.open_sftp()
            return True
        except Exception as e:
            print(f"SSH连接失败: {e}")
            return False
    
    def execute_command(self, command, timeout=10):
        if not self.connect():
            return None
        try:
            stdin, stdout, stderr = self.client.exec_command(command, timeout=timeout)
            output = stdout.read().decode('utf-8', errors='ignore')
            error = stderr.read().decode('utf-8', errors='ignore')
            return output + error
        except Exception as e:
            print(f"执行命令失败: {e}")
            return None
    
    def get_network_connections(self):
        output = self.execute_command('ss -tulnp 2>/dev/null || netstat -tulnp 2>/dev/null')
        connections = []
        if output:
            lines = output.strip().split('\n')
            for line in lines[1:]:
                if not line.strip():
                    continue
                parts = line.split()
                if len(parts) < 6:
                    continue
                proto = parts[0].lower()
                state = parts[1] if len(parts) > 1 else '-'
                local_addr = parts[4] if len(parts) > 4 else '-'
                peer_addr = parts[5] if len(parts) > 5 else '-'
                
                local_ip, local_port = self._parse_address(local_addr)
                peer_ip, peer_port = self._parse_address(peer_addr)
                
                process_info = parts[6] if len(parts) > 6 else '-'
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
    
    def get_tcp_connections(self):
        output = self.execute_command('ss -tnp 2>/dev/null || netstat -tnp 2>/dev/null')
        connections = []
        if output:
            lines = output.strip().split('\n')
            for line in lines[1:]:
                if not line.strip():
                    continue
                parts = line.split()
                if len(parts) < 4:
                    continue
                state = parts[1] if len(parts) > 1 else '-'
                local_addr = parts[3] if len(parts) > 3 else '-'
                peer_addr = parts[4] if len(parts) > 4 else '-'
                
                local_ip, local_port = self._parse_address(local_addr)
                peer_ip, peer_port = self._parse_address(peer_addr)
                
                process_info = parts[5] if len(parts) > 5 else '-'
                process_name = self._extract_process_name(process_info)
                
                connections.append({
                    'protocol': 'tcp',
                    'state': state,
                    'local_ip': local_ip,
                    'local_port': local_port,
                    'peer_ip': peer_ip,
                    'peer_port': peer_port,
                    'process_name': process_name,
                    'process_info': process_info
                })
        return connections
    
    def get_all_connections(self):
        tcp_conns = self.get_tcp_connections()
        network_conns = self.get_network_connections()
        
        seen = set()
        all_conns = []
        
        for conn in network_conns:
            key = (conn['protocol'], conn['local_ip'], conn['local_port'], conn['peer_ip'], conn['peer_port'])
            if key not in seen:
                seen.add(key)
                all_conns.append(conn)
        
        for conn in tcp_conns:
            key = (conn['protocol'], conn['local_ip'], conn['local_port'], conn['peer_ip'], conn['peer_port'])
            if key not in seen:
                seen.add(key)
                all_conns.append(conn)
        
        return all_conns
    
    def _parse_address(self, addr):
        if addr == '-' or addr == '*:*':
            return '*', '*'
        try:
            if ']' in addr:
                parts = addr.split(']:')
                ip = parts[0].strip('[')
                port = parts[1] if len(parts) > 1 else '*'
            else:
                parts = addr.rsplit(':', 1)
                ip = parts[0] if len(parts) > 1 else '*'
                port = parts[1] if len(parts) > 1 else addr
            return ip, port
        except:
            return addr, '*'
    
    def _extract_process_name(self, process_info):
        if process_info == '-' or not process_info:
            return '-'
        import re
        match = re.search(r'\"([^\"]+)\"', process_info)
        if match:
            return match.group(1)
        match = re.search(r'users:\(\(\"([^\"]+)\"', process_info)
        if match:
            return match.group(1)
        match = re.search(r'/([^/]+)\s', process_info)
        if match:
            return match.group(1)
        return process_info
    
    def get_process_details(self, pid):
        output = self.execute_command(f'ps -p {pid} -o pid,ppid,user,stat,start,time,comm,cmd 2>/dev/null || cat /proc/{pid}/status 2>/dev/null')
        return output if output else f"无法获取进程 {pid} 的详细信息"
    
    def kill_process(self, pid):
        output = self.execute_command(f'kill -9 {pid} 2>&1')
        return output is not None and 'No such process' not in (output or '')
    
    def start_nc_listener(self, port):
        command = f'nc -l -p {port} > /dev/null 2>&1 & echo $!'
        output = self.execute_command(command)
        if output:
            return output.strip()
        return None
    
    def stop_process(self, pid):
        return self.kill_process(pid)
    
    def check_port_listening(self, port):
        output = self.execute_command(f'ss -tulpn 2>/dev/null | grep ":{port}" || netstat -tulpn 2>/dev/null | grep ":{port}"')
        return output is not None and output.strip() != ''
    
    def close(self):
        if self.sftp:
            self.sftp.close()
        if self.client:
            self.client.close()
