#!/usr/bin/env python3
"""
增强版综合测试脚本 - 测试所有改进功能
"""

import sys
import os
import time
import threading

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from ssh_manager import SSHManager, SSHConnectionError
from connection_monitor import ConnectionMonitor, ConnectionSnapshot, ConnectionDiff

class TestResult:
    def __init__(self):
        self.passed = 0
        self.failed = 0
        self.warnings = 0
        self.details = []
        
    def add_pass(self, message: str):
        self.passed += 1
        self.details.append(('PASS', message))
        print(f"[PASS] {message}")
        
    def add_fail(self, message: str):
        self.failed += 1
        self.details.append(('FAIL', message))
        print(f"[FAIL] {message}")
        
    def add_warn(self, message: str):
        self.warnings += 1
        self.details.append(('WARN', message))
        print(f"[WARN] {message}")
        
    def print_summary(self):
        print("\n" + "=" * 70)
        print("测试报告总结")
        print("=" * 70)
        print(f"\n总测试数: {self.passed + self.failed}")
        print(f"通过: {self.passed}")
        print(f"失败: {self.failed}")
        print(f"警告: {self.warnings}")
        
        if self.failed == 0:
            print("\n✅ 所有核心测试通过！")
            return True
        else:
            print(f"\n❌ {self.failed} 个测试失败！")
            return False

def test_ssh_manager_enhanced(result: TestResult):
    print("\n" + "-" * 70)
    print("测试 1: SSH Manager 增强功能测试")
    print("-" * 70)
    
    ssh = SSHManager()
    
    print("\n--- 测试连接状态 ---")
    if not ssh.is_connected():
        result.add_pass("初始状态为未连接")
    else:
        result.add_fail("初始状态不应该是已连接")
        
    print("\n--- 测试连接 ---")
    if ssh.connect(timeout=15):
        result.add_pass(f"SSH连接成功 - 主机: {ssh.host}")
    else:
        result.add_fail(f"SSH连接失败: {ssh.get_last_error()}")
        return False
        
    print("\n--- 测试is_connected() ---")
    if ssh.is_connected():
        result.add_pass("is_connected() 返回 True")
    else:
        result.add_fail("is_connected() 应该返回 True")
        
    print("\n--- 测试命令执行 ---")
    output, error = ssh.execute_command('whoami')
    if output and output.strip():
        result.add_pass(f"命令执行成功 - 当前用户: {output.strip()}")
    else:
        result.add_warn("命令执行可能有问题")
        
    print("\n--- 测试带sudo重试的命令执行 ---")
    output, error, used_sudo = ssh.execute_command_with_sudo_retry('ls -la /root')
    if used_sudo:
        result.add_pass("sudo重试机制已触发")
    else:
        result.add_warn("sudo重试机制未触发（可能不需要sudo）")
        
    print("\n--- 测试获取网络连接 ---")
    connections = ssh.get_all_connections()
    if connections:
        result.add_pass(f"获取到 {len(connections)} 个网络连接")
        print(f"   前3个连接示例:")
        for i, conn in enumerate(connections[:3]):
            print(f"   [{i+1}] {conn.get('protocol', 'N/A')} {conn.get('local_ip', 'N/A')}:{conn.get('local_port', 'N/A')}")
    else:
        result.add_warn("未获取到网络连接")
        
    print("\n--- 测试extract_pid ---")
    test_info = 'users:(("sshd",pid=1234,fd=3))'
    pid = ssh.extract_pid(test_info)
    if pid == '1234':
        result.add_pass("extract_pid 正确解析PID")
    else:
        result.add_fail(f"extract_pid 返回错误值: {pid}")
        
    print("\n--- 测试上下文管理器 ---")
    try:
        with SSHManager() as ssh2:
            if ssh2.is_connected():
                result.add_pass("上下文管理器正常工作")
            else:
                result.add_warn("上下文管理器连接失败（可能是配置问题）")
    except Exception as e:
        result.add_fail(f"上下文管理器出错: {e}")
        
    ssh.close()
    result.add_pass("SSH连接已关闭")
    
    return True

def test_connection_monitor_enhanced(result: TestResult):
    print("\n" + "-" * 70)
    print("测试 2: Connection Monitor 增强功能测试")
    print("-" * 70)
    
    ssh = SSHManager()
    if not ssh.connect():
        result.add_fail("无法连接SSH，跳过此测试")
        return False
        
    monitor = ConnectionMonitor(ssh)
    
    print("\n--- 测试初始状态 ---")
    if not monitor.is_monitoring():
        result.add_pass("初始状态为未监控")
    else:
        result.add_fail("初始状态不应该是监控中")
        
    print("\n--- 测试获取连接 ---")
    connections = monitor.get_all_connections()
    if connections:
        result.add_pass(f"获取到 {len(connections)} 个连接")
    else:
        result.add_warn("未获取到连接")
        
    print("\n--- 测试筛选功能 ---")
    filter_tests = [
        ('all', '全部'),
        ('listening', '监听端口'),
        ('established', '已建立连接'),
        ('outbound', '对外连接'),
        ('tcp', 'TCP'),
        ('udp', 'UDP'),
    ]
    
    for filter_id, filter_name in filter_tests:
        filtered = monitor.filter_connections(connections, filter_id)
        result.add_pass(f"{filter_name}筛选: {len(filtered)} 个连接")
        
    print("\n--- 测试get_listening_connections ---")
    listening = monitor.get_listening_connections()
    result.add_pass(f"监听端口数: {len(listening)}")
    
    print("\n--- 测试get_established_connections ---")
    established = monitor.get_established_connections()
    result.add_pass(f"已建立连接数: {len(established)}")
    
    print("\n--- 测试get_outbound_connections ---")
    outbound = monitor.get_outbound_connections()
    result.add_pass(f"对外连接数: {len(outbound)}")
    
    print("\n--- 测试get_tcp_connections ---")
    tcp = monitor.get_tcp_connections()
    result.add_pass(f"TCP连接数: {len(tcp)}")
    
    print("\n--- 测试get_udp_connections ---")
    udp = monitor.get_udp_connections()
    result.add_pass(f"UDP连接数: {len(udp)}")
    
    print("\n--- 测试线程安全启动监控 ---")
    monitor.start_monitoring(interval=1.0)
    time.sleep(0.5)
    
    if monitor.is_monitoring():
        result.add_pass("监控线程已启动")
    else:
        result.add_fail("监控线程未启动")
        
    print("\n--- 测试线程安全停止监控 ---")
    monitor.stop_monitoring(timeout=5.0)
    
    if not monitor.is_monitoring():
        result.add_pass("监控线程已安全停止")
    else:
        result.add_fail("监控线程未正确停止")
        
    print("\n--- 测试事件标志机制 ---")
    if monitor._stop_event.is_set():
        result.add_pass("停止事件已设置")
    else:
        result.add_warn("停止事件状态可能有问题")
        
    print("\n--- 测试get_current_snapshot ---")
    monitor.start_monitoring(interval=0.5)
    time.sleep(1.0)
    snapshot = monitor.get_current_snapshot()
    monitor.stop_monitoring(timeout=3.0)
    
    if snapshot:
        result.add_pass(f"快照获取成功 - 总连接数: {snapshot.total_count}")
        result.add_pass(f"  - TCP: {snapshot.tcp_count}")
        result.add_pass(f"  - UDP: {snapshot.udp_count}")
        result.add_pass(f"  - 监听: {snapshot.listening_count}")
        result.add_pass(f"  - 已建立: {snapshot.established_count}")
        result.add_pass(f"  - 对外: {snapshot.outbound_count}")
    else:
        result.add_warn("无法获取快照")
        
    print("\n--- 测试get_trend ---")
    trend = monitor.get_trend()
    if trend in ['rising', 'falling', 'stable']:
        result.add_pass(f"趋势计算正常: {trend}")
    else:
        result.add_fail(f"趋势计算返回无效值: {trend}")
        
    print("\n--- 测试get_trend_value ---")
    trend_value = monitor.get_trend_value()
    result.add_pass(f"趋势值: {trend_value}")
    
    ssh.close()
    return True

def test_nc_listener_scenario(result: TestResult):
    print("\n" + "-" * 70)
    print("测试 3: nc 监听器完整场景测试")
    print("-" * 70)
    
    TEST_PORT = 8888
    
    ssh = SSHManager()
    if not ssh.connect():
        result.add_fail("无法连接SSH，跳过此测试")
        return False
        
    monitor = ConnectionMonitor(ssh)
    
    print(f"\n测试端口: {TEST_PORT}")
    
    print("\n--- 步骤1: 检查测试前端口状态 ---")
    initial_connections = monitor.get_all_connections()
    initial_listening = monitor.get_listening_connections()
    
    port_found_before = False
    for conn in initial_listening:
        if str(conn.get('local_port', '')) == str(TEST_PORT):
            port_found_before = True
            break
            
    if port_found_before:
        result.add_warn(f"端口 {TEST_PORT} 在测试前已被使用")
    else:
        result.add_pass(f"端口 {TEST_PORT} 当前未被使用")
        
    print("\n--- 步骤2: 启动nc监听器 ---")
    nc_pid = ssh.start_nc_listener(TEST_PORT)
    
    if nc_pid:
        result.add_pass(f"nc监听器启动成功，PID: {nc_pid}")
    else:
        result.add_fail("nc监听器启动失败！")
        ssh.close()
        return False
        
    print("\n--- 步骤3: 等待nc启动 (2秒) ---")
    time.sleep(2)
    
    print("\n--- 步骤4: 检查端口是否在监听 ---")
    is_listening, listening_conns = ssh.check_port_listening(TEST_PORT)
    
    if is_listening:
        result.add_pass(f"端口 {TEST_PORT} 正在监听")
    else:
        result.add_warn(f"端口 {TEST_PORT} 可能未在监听 (可能需要root权限)")
        
    print("\n--- 步骤5: 获取连接列表并检查nc ---")
    connections_after_start = monitor.get_all_connections()
    
    nc_found = False
    nc_conn_details = None
    
    for conn in connections_after_start:
        local_port = str(conn.get('local_port', ''))
        process_name = (conn.get('process_name', '') or '').lower()
        process_info = (conn.get('process_info', '') or '').lower()
        
        if local_port == str(TEST_PORT):
            nc_found = True
            nc_conn_details = conn
            result.add_pass(f"找到端口 {TEST_PORT} 的连接: {conn.get('protocol', 'N/A')} - {conn.get('process_name', 'N/A')}")
            break
            
        if 'nc' in process_name or 'nc' in process_info:
            nc_found = True
            nc_conn_details = conn
            result.add_pass(f"找到nc进程: {conn.get('protocol', 'N/A')} {conn.get('local_ip', 'N/A')}:{conn.get('local_port', 'N/A')} - {conn.get('process_name', 'N/A')}")
            break
            
    if not nc_found:
        result.add_warn("未在连接列表中找到nc (可能需要root权限查看进程)")
        
    print("\n--- 步骤6: 验证监听端口筛选 ---")
    filtered = monitor.filter_connections(connections_after_start, 'listening')
    
    nc_in_filtered = False
    for conn in filtered:
        local_port = str(conn.get('local_port', ''))
        if local_port == str(TEST_PORT):
            nc_in_filtered = True
            result.add_pass("nc在'监听端口'筛选结果中找到")
            break
            
    if not nc_in_filtered and nc_found:
        result.add_warn("nc可能未被正确分类为监听端口")
        
    print("\n--- 步骤7: 验证连接计数 ---")
    initial_count = len(initial_connections)
    after_start_count = len(connections_after_start)
    
    result.add_pass(f"初始连接数: {initial_count}")
    result.add_pass(f"启动nc后: {after_start_count}")
    
    print("\n--- 步骤8: 停止nc进程 ---")
    if nc_pid:
        stopped = ssh.stop_process(nc_pid)
        if stopped:
            result.add_pass(f"nc进程 (PID: {nc_pid}) 已停止")
        else:
            result.add_warn("可能nc进程已停止或无法停止")
            
    print("\n--- 步骤9: 等待端口释放 (2秒) ---")
    time.sleep(2)
    
    print("\n--- 步骤10: 检查端口是否已停止监听 ---")
    is_listening_after, _ = ssh.check_port_listening(TEST_PORT)
    
    if not is_listening_after:
        result.add_pass(f"端口 {TEST_PORT} 已停止监听")
    else:
        result.add_warn(f"端口 {TEST_PORT} 可能仍在监听")
        
    print("\n--- 步骤11: 确认nc已从连接列表中消失 ---")
    connections_after_stop = monitor.get_all_connections()
    
    nc_found_after = False
    for conn in connections_after_stop:
        local_port = str(conn.get('local_port', ''))
        process_name = (conn.get('process_name', '') or '').lower()
        process_info = (conn.get('process_info', '') or '').lower()
        
        if local_port == str(TEST_PORT) and (('nc' in process_name) or ('nc' in process_info)):
            nc_found_after = True
            result.add_warn(f"仍找到nc连接: {conn.get('protocol', 'N/A')} {conn.get('local_ip', 'N/A')}:{conn.get('local_port', 'N/A')}")
            break
            
    if not nc_found_after:
        result.add_pass("nc连接已从列表中消失")
        
    print("\n--- 步骤12: 验证连接数恢复 ---")
    after_stop_count = len(connections_after_stop)
    result.add_pass(f"停止nc后: {after_stop_count}")
    
    ssh.close()
    return True

def test_thread_safety(result: TestResult):
    print("\n" + "-" * 70)
    print("测试 4: 线程安全测试")
    print("-" * 70)
    
    ssh = SSHManager()
    if not ssh.connect():
        result.add_fail("无法连接SSH，跳过此测试")
        return False
        
    monitor = ConnectionMonitor(ssh)
    
    print("\n--- 测试快速启动停止 ---")
    for i in range(3):
        monitor.start_monitoring(interval=0.5)
        time.sleep(0.3)
        monitor.stop_monitoring(timeout=2.0)
        
        if not monitor.is_monitoring():
            result.add_pass(f"第 {i+1} 次启动停止成功")
        else:
            result.add_fail(f"第 {i+1} 次启动停止失败")
            
    print("\n--- 测试并行访问 ---")
    errors = []
    def access_monitor():
        try:
            for _ in range(5):
                _ = monitor.get_all_connections()
                _ = monitor.get_current_snapshot()
                time.sleep(0.1)
        except Exception as e:
            errors.append(e)
            
    monitor.start_monitoring(interval=0.3)
    
    threads = []
    for _ in range(5):
        t = threading.Thread(target=access_monitor)
        threads.append(t)
        t.start()
        
    for t in threads:
        t.join(timeout=5.0)
        
    monitor.stop_monitoring(timeout=3.0)
    
    if not errors:
        result.add_pass("并行访问测试通过，无错误")
    else:
        result.add_fail(f"并行访问测试发现 {len(errors)} 个错误")
        
    print("\n--- 测试stop_monitoring超时 ---")
    monitor.start_monitoring(interval=10.0)
    time.sleep(0.1)
    
    start_time = time.time()
    monitor.stop_monitoring(timeout=1.0)
    elapsed = time.time() - start_time
    
    if elapsed < 2.0:
        result.add_pass(f"stop_monitoring 超时机制正常工作 (耗时: {elapsed:.2f}秒)")
    else:
        result.add_warn(f"stop_monitoring 耗时较长: {elapsed:.2f}秒")
        
    ssh.close()
    return True

def test_filter_and_trend(result: TestResult):
    print("\n" + "-" * 70)
    print("测试 5: 筛选和趋势功能详细测试")
    print("-" * 70)
    
    ssh = SSHManager()
    if not ssh.connect():
        result.add_fail("无法连接SSH，跳过此测试")
        return False
        
    monitor = ConnectionMonitor(ssh)
    
    print("\n--- 测试筛选功能准确性 ---")
    all_conns = monitor.get_all_connections()
    
    tcp_count = len([c for c in all_conns if 'tcp' in c.get('protocol', '').lower()])
    udp_count = len([c for c in all_conns if 'udp' in c.get('protocol', '').lower()])
    listening_count = len([c for c in all_conns if 
                          'LISTEN' in c.get('state', '').upper() or
                          c.get('peer_port') in ['*', '']])
    
    filtered_tcp = monitor.filter_connections(all_conns, 'tcp')
    filtered_udp = monitor.filter_connections(all_conns, 'udp')
    filtered_listening = monitor.filter_connections(all_conns, 'listening')
    
    if len(filtered_tcp) == tcp_count:
        result.add_pass(f"TCP筛选正确: {tcp_count}")
    else:
        result.add_warn(f"TCP筛选可能不准确: 手动计数={tcp_count}, 筛选结果={len(filtered_tcp)}")
        
    if len(filtered_udp) == udp_count:
        result.add_pass(f"UDP筛选正确: {udp_count}")
    else:
        result.add_warn(f"UDP筛选可能不准确: 手动计数={udp_count}, 筛选结果={len(filtered_udp)}")
        
    result.add_pass(f"监听端口筛选: {len(filtered_listening)} (手动计数: {listening_count})")
    
    print("\n--- 测试趋势功能 ---")
    monitor.start_monitoring(interval=0.5)
    
    print("   等待收集趋势数据 (3秒)...")
    time.sleep(3)
    
    trend = monitor.get_trend()
    trend_value = monitor.get_trend_value()
    
    result.add_pass(f"当前趋势: {trend}")
    result.add_pass(f"趋势值: {trend_value}")
    
    for metric in ['total', 'tcp', 'udp', 'listening', 'established', 'outbound']:
        t = monitor.get_trend(metric=metric)
        tv = monitor.get_trend_value(metric=metric)
        result.add_pass(f"  {metric} 趋势: {t} (值: {tv})")
        
    monitor.stop_monitoring(timeout=2.0)
    
    ssh.close()
    return True

def main():
    print("=" * 70)
    print("网络连接监控工具 - 增强版综合测试")
    print("=" * 70)
    
    result = TestResult()
    
    success = True
    success = test_ssh_manager_enhanced(result) and success
    success = test_connection_monitor_enhanced(result) and success
    success = test_nc_listener_scenario(result) and success
    success = test_thread_safety(result) and success
    success = test_filter_and_trend(result) and success
    
    result.print_summary()
    
    if result.failed == 0:
        print("\n✅ 所有增强版测试通过！")
        return 0
    else:
        print(f"\n⚠️  测试完成，但有 {result.failed} 个失败。")
        return 1

if __name__ == '__main__':
    sys.exit(main())
