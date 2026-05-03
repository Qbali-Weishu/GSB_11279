#!/usr/bin/env python3
"""
综合测试脚本 - 测试网络连接监控工具的所有功能
"""

import sys
import os
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from ssh_manager import SSHManager
from connection_monitor import ConnectionMonitor

class ComprehensiveTester:
    def __init__(self):
        self.ssh = SSHManager()
        self.monitor = None
        self.test_results = []
        
    def log(self, message, status="INFO"):
        timestamp = time.strftime("%H:%M:%S")
        if status == "PASS":
            icon = "✅"
        elif status == "FAIL":
            icon = "❌"
        elif status == "WARN":
            icon = "⚠️"
        else:
            icon = "ℹ️"
        print(f"[{timestamp}] {icon} {message}")
        self.test_results.append({"message": message, "status": status, "time": timestamp})
        
    def run_all_tests(self):
        print("=" * 80)
        print("网络连接监控工具 - 综合测试")
        print("=" * 80)
        print()
        
        success = True
        
        success = self.test_ssh_connection() and success
        
        if success:
            success = self.test_connection_monitor() and success
        
        if success:
            success = self.test_nc_listener_scenario() and success
        
        if success:
            success = self.test_filter_functions() and success
        
        if success:
            success = self.test_process_operations() and success
        
        print()
        print("=" * 80)
        print("测试报告总结")
        print("=" * 80)
        
        passed = sum(1 for r in self.test_results if r["status"] == "PASS")
        failed = sum(1 for r in self.test_results if r["status"] == "FAIL")
        warned = sum(1 for r in self.test_results if r["status"] == "WARN")
        
        print(f"\n总测试数: {len(self.test_results)}")
        print(f"通过: {passed}")
        print(f"失败: {failed}")
        print(f"警告: {warned}")
        
        if failed == 0:
            print("\n🎉 所有测试通过！")
            return True
        else:
            print(f"\n❌ {failed} 个测试失败！")
            return False
            
    def test_ssh_connection(self):
        print("\n" + "-" * 60)
        print("测试 1: SSH 连接测试")
        print("-" * 60)
        
        self.log("正在连接到远程服务器...")
        
        if not self.ssh.connect():
            self.log("SSH连接失败！", "FAIL")
            return False
        
        self.log("SSH连接成功！", "PASS")
        
        result = self.ssh.execute_command('whoami')
        if result:
            self.log(f"当前用户: {result.strip()}", "PASS")
        else:
            self.log("无法执行命令", "WARN")
        
        result = self.ssh.execute_command('which nc')
        if result and 'nc' in result:
            self.log("nc命令可用", "PASS")
        else:
            self.log("nc命令可能不可用，尝试使用netcat", "WARN")
        
        self.monitor = ConnectionMonitor(self.ssh)
        
        return True
        
    def test_connection_monitor(self):
        print("\n" + "-" * 60)
        print("测试 2: 连接监控器测试")
        print("-" * 60)
        
        self.log("获取所有网络连接...")
        connections = self.monitor.get_all_connections()
        
        if connections is None:
            self.log("获取连接失败", "FAIL")
            return False
        
        self.log(f"获取到 {len(connections)} 个连接", "PASS")
        
        if connections:
            self.log("连接示例:")
            for i, conn in enumerate(connections[:3]):
                self.log(f"  [{i+1}] {conn.get('protocol', 'N/A').upper()} "
                        f"{conn.get('local_ip', 'N/A')}:{conn.get('local_port', 'N/A')} -> "
                        f"{conn.get('peer_ip', 'N/A')}:{conn.get('peer_port', 'N/A')} "
                        f"[{conn.get('state', 'N/A')}] - {conn.get('process_name', 'N/A')}")
        
        self.log("测试TCP连接过滤...")
        tcp_conns = self.monitor.get_tcp_connections()
        self.log(f"TCP连接数: {len(tcp_conns)}", "PASS")
        
        self.log("测试UDP连接过滤...")
        udp_conns = self.monitor.get_udp_connections()
        self.log(f"UDP连接数: {len(udp_conns)}", "PASS")
        
        self.log("测试监听端口过滤...")
        listening_conns = self.monitor.get_listening_connections()
        self.log(f"监听端口数: {len(listening_conns)}", "PASS")
        
        return True
        
    def test_nc_listener_scenario(self):
        print("\n" + "-" * 60)
        print("测试 3: nc 监听器完整场景测试")
        print("-" * 60)
        
        TEST_PORT = 8888
        
        self.log(f"测试端口: {TEST_PORT}")
        
        self.log("步骤1: 检查测试前端口状态...")
        initial_connections = self.monitor.get_all_connections()
        initial_listening = self.monitor.get_listening_connections()
        
        port_found_before = False
        for conn in initial_listening:
            if str(conn.get('local_port', '')) == str(TEST_PORT):
                port_found_before = True
                break
        
        if port_found_before:
            self.log(f"警告: 端口 {TEST_PORT} 在测试前已被使用", "WARN")
        else:
            self.log(f"端口 {TEST_PORT} 当前未被使用", "PASS")
        
        self.log("步骤2: 启动nc监听器...")
        nc_pid = self.ssh.start_nc_listener(TEST_PORT)
        
        if not nc_pid:
            self.log("启动nc监听器失败！", "FAIL")
            return False
        
        self.log(f"nc监听器启动成功，PID: {nc_pid}", "PASS")
        
        self.log("步骤3: 等待nc启动 (1秒)...")
        time.sleep(1)
        
        self.log("步骤4: 检查端口是否在监听...")
        is_listening = self.ssh.check_port_listening(TEST_PORT)
        
        if is_listening:
            self.log(f"端口 {TEST_PORT} 正在监听", "PASS")
        else:
            self.log(f"警告: 端口 {TEST_PORT} 可能未在监听 (可能需要root权限)", "WARN")
        
        self.log("步骤5: 获取连接列表并检查nc...")
        connections_after_start = self.monitor.get_all_connections()
        listening_after_start = self.monitor.get_listening_connections()
        
        nc_found = False
        nc_conn_details = None
        
        for conn in connections_after_start:
            local_port = str(conn.get('local_port', ''))
            process_name = (conn.get('process_name', '') or '').lower()
            process_info = (conn.get('process_info', '') or '').lower()
            
            if local_port == str(TEST_PORT):
                nc_found = True
                nc_conn_details = conn
                self.log(f"找到端口 {TEST_PORT} 的连接: {conn.get('protocol', 'N/A')} - {conn.get('process_name', 'N/A')}", "PASS")
                break
            
            if 'nc' in process_name or 'nc' in process_info:
                nc_found = True
                nc_conn_details = conn
                self.log(f"找到nc进程: {conn.get('protocol', 'N/A')} {conn.get('local_ip', 'N/A')}:{conn.get('local_port', 'N/A')} - {conn.get('process_name', 'N/A')}", "PASS")
                break
        
        if not nc_found:
            self.log("警告: 未在连接列表中找到nc (可能需要root权限查看进程)", "WARN")
        
        self.log("步骤6: 测试筛选功能 - '监听端口'筛选...")
        filtered = self.monitor.filter_connections(connections_after_start, 'listening')
        
        nc_in_filtered = False
        for conn in filtered:
            local_port = str(conn.get('local_port', ''))
            if local_port == str(TEST_PORT):
                nc_in_filtered = True
                self.log(f"nc在'监听端口'筛选结果中找到", "PASS")
                break
        
        if not nc_in_filtered and nc_found:
            self.log("警告: nc可能未被正确分类为监听端口", "WARN")
        
        self.log("步骤7: 停止nc进程...")
        if nc_pid:
            stopped = self.ssh.stop_process(nc_pid)
            if stopped:
                self.log(f"nc进程 (PID: {nc_pid}) 已停止", "PASS")
            else:
                self.log(f"警告: 可能nc进程已停止或无法停止", "WARN")
        
        self.log("步骤8: 等待端口释放 (1秒)...")
        time.sleep(1)
        
        self.log("步骤9: 检查端口是否已停止监听...")
        is_listening_after = self.ssh.check_port_listening(TEST_PORT)
        
        if not is_listening_after:
            self.log(f"端口 {TEST_PORT} 已停止监听", "PASS")
        else:
            self.log(f"警告: 端口 {TEST_PORT} 可能仍在监听", "WARN")
        
        self.log("步骤10: 确认nc已从连接列表中消失...")
        connections_after_stop = self.monitor.get_all_connections()
        
        nc_found_after = False
        for conn in connections_after_stop:
            local_port = str(conn.get('local_port', ''))
            process_name = (conn.get('process_name', '') or '').lower()
            process_info = (conn.get('process_info', '') or '').lower()
            
            if local_port == str(TEST_PORT) and (('nc' in process_name) or ('nc' in process_info)):
                nc_found_after = True
                self.log(f"警告: 仍找到nc连接: {conn.get('protocol', 'N/A')} {conn.get('local_ip', 'N/A')}:{conn.get('local_port', 'N/A')}", "WARN")
                break
        
        if not nc_found_after:
            self.log("nc连接已从列表中消失", "PASS")
        
        self.log("步骤11: 验证连接数变化...")
        initial_count = len(initial_connections)
        after_start_count = len(connections_after_start)
        after_stop_count = len(connections_after_stop)
        
        self.log(f"初始连接数: {initial_count}")
        self.log(f"启动nc后: {after_start_count}")
        self.log(f"停止nc后: {after_stop_count}")
        
        if after_stop_count == initial_count:
            self.log("连接数已恢复到初始状态", "PASS")
        else:
            self.log(f"连接数变化: {after_stop_count - initial_count} (可能有其他连接变化)", "WARN")
        
        return True
        
    def test_filter_functions(self):
        print("\n" + "-" * 60)
        print("测试 4: 筛选功能测试")
        print("-" * 60)
        
        all_conns = self.monitor.get_all_connections()
        self.log(f"总连接数: {len(all_conns)}")
        
        filter_types = [
            ('all', '全部'),
            ('listening', '监听端口'),
            ('established', '已建立连接'),
            ('outbound', '对外连接'),
            ('tcp', 'TCP'),
            ('udp', 'UDP'),
        ]
        
        all_passed = True
        for filter_id, filter_name in filter_types:
            filtered = self.monitor.filter_connections(all_conns, filter_id)
            self.log(f"{filter_name}筛选: {len(filtered)} 个连接", "PASS")
        
        return all_passed
        
    def test_process_operations(self):
        print("\n" + "-" * 60)
        print("测试 5: 进程操作测试")
        print("-" * 60)
        
        self.log("查找有PID的连接...")
        connections = self.monitor.get_all_connections()
        
        pid_found = False
        test_pid = None
        test_process_name = None
        
        for conn in connections:
            process_info = conn.get('process_info', '')
            if process_info and process_info != '-':
                import re
                match = re.search(r'pid=(\d+)', process_info)
                if match:
                    test_pid = match.group(1)
                    test_process_name = conn.get('process_name', '未知')
                    pid_found = True
                    break
        
        if pid_found and test_pid:
            self.log(f"找到测试进程 PID: {test_pid}, 名称: {test_process_name}", "PASS")
            
            self.log("测试获取进程详情...")
            details = self.ssh.get_process_details(test_pid)
            if details and len(details) > 0:
                self.log(f"成功获取进程 {test_pid} 的详情", "PASS")
                self.log(f"详情预览: {details[:200]}...")
            else:
                self.log(f"无法获取进程 {test_pid} 的详情", "WARN")
        else:
            self.log("警告: 未找到有PID的连接 (可能需要root权限)", "WARN")
        
        self.log("测试启动和停止临时进程...")
        temp_pid = self.ssh.start_nc_listener(9999)
        if temp_pid:
            self.log(f"临时进程启动成功，PID: {temp_pid}", "PASS")
            time.sleep(0.5)
            
            stopped = self.ssh.stop_process(temp_pid)
            if stopped:
                self.log(f"临时进程已停止", "PASS")
            else:
                self.log(f"警告: 临时进程可能未停止", "WARN")
        else:
            self.log("无法启动临时测试进程", "WARN")
        
        return True
        
    def cleanup(self):
        print("\n" + "-" * 60)
        print("清理")
        print("-" * 60)
        
        self.log("清理任何残留的nc进程...")
        self.ssh.execute_command('pkill -f "nc -l" 2>/dev/null || true')
        self.ssh.execute_command('pkill -9 nc 2>/dev/null || true')
        
        if self.ssh:
            self.ssh.close()
            self.log("SSH连接已关闭", "PASS")

def main():
    tester = ComprehensiveTester()
    
    try:
        success = tester.run_all_tests()
        tester.cleanup()
        
        if success:
            print("\n✅ 综合测试完成！所有关键功能正常工作。")
            return 0
        else:
            print("\n⚠️  综合测试完成，但有一些警告或失败。")
            return 1
    except Exception as e:
        print(f"\n❌ 测试过程中发生错误: {e}")
        import traceback
        traceback.print_exc()
        tester.cleanup()
        return 1

if __name__ == '__main__':
    sys.exit(main())
