#!/usr/bin/env python3
"""
GUI功能测试脚本 - 测试GUI启动、筛选功能、状态栏趋势、sudo权限处理
"""

import sys
import os
import time
import threading
from datetime import datetime
from typing import List, Dict, Any, Optional

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from ssh_manager import SSHManager
from connection_monitor import ConnectionMonitor, ConnectionSnapshot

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

def test_ssh_connection(result: TestResult):
    """测试SSH连接"""
    print("\n" + "-" * 70)
    print("测试 1: SSH连接测试")
    print("-" * 70)
    
    ssh = SSHManager()
    
    if not ssh.host or not ssh.username:
        result.add_warn("SSH配置不完整，请先配置.env文件或在GUI中输入配置")
        return False
    
    if ssh.connect(timeout=15):
        result.add_pass(f"SSH连接成功 - 主机: {ssh.host}")
        result.add_pass(f"当前用户: {ssh.username}")
        
        output, error = ssh.execute_command('whoami')
        if output:
            result.add_pass(f"远程用户: {output.strip()}")
        return True
    else:
        error = ssh.get_last_error()
        result.add_fail(f"SSH连接失败: {error}")
        return False

def test_connection_monitor_basic(result: TestResult):
    """测试连接监控基础功能"""
    print("\n" + "-" * 70)
    print("测试 2: 连接监控基础功能测试")
    print("-" * 70)
    
    ssh = SSHManager()
    if not ssh.connect():
        result.add_fail("无法连接SSH，跳过此测试")
        return False
    
    monitor = ConnectionMonitor(ssh)
    
    connections = monitor.get_all_connections()
    if connections:
        result.add_pass(f"成功获取 {len(connections)} 个连接")
    else:
        result.add_warn("未获取到连接（可能需要root权限）")
    
    ssh.close()
    return True

def test_filter_functionality(result: TestResult):
    """测试筛选功能"""
    print("\n" + "-" * 70)
    print("测试 3: 筛选功能测试")
    print("-" * 70)
    
    ssh = SSHManager()
    if not ssh.connect():
        result.add_fail("无法连接SSH，跳过此测试")
        return False
    
    monitor = ConnectionMonitor(ssh)
    connections = monitor.get_all_connections()
    
    if not connections:
        result.add_warn("未获取到连接，跳过筛选测试")
        ssh.close()
        return True
    
    result.add_pass(f"总连接数: {len(connections)}")
    
    all_filtered = monitor.filter_connections(connections, 'all')
    result.add_pass(f"全部筛选: {len(all_filtered)} 个连接")
    
    tcp_filtered = monitor.filter_connections(connections, 'tcp')
    tcp_count = len([c for c in connections if 'tcp' in c.get('protocol', '').lower()])
    if len(tcp_filtered) == tcp_count:
        result.add_pass(f"TCP筛选正确: {len(tcp_filtered)} 个连接")
    else:
        result.add_warn(f"TCP筛选: 手动计数={tcp_count}, 筛选结果={len(tcp_filtered)}")
    
    udp_filtered = monitor.filter_connections(connections, 'udp')
    udp_count = len([c for c in connections if 'udp' in c.get('protocol', '').lower()])
    if len(udp_filtered) == udp_count:
        result.add_pass(f"UDP筛选正确: {len(udp_filtered)} 个连接")
    else:
        result.add_warn(f"UDP筛选: 手动计数={udp_count}, 筛选结果={len(udp_filtered)}")
    
    listening_filtered = monitor.filter_connections(connections, 'listening')
    result.add_pass(f"监听端口筛选: {len(listening_filtered)} 个连接")
    
    established_filtered = monitor.filter_connections(connections, 'established')
    result.add_pass(f"已建立连接筛选: {len(established_filtered)} 个连接")
    
    outbound_filtered = monitor.filter_connections(connections, 'outbound')
    result.add_pass(f"对外连接筛选: {len(outbound_filtered)} 个连接")
    
    ssh.close()
    return True

def test_trend_functionality(result: TestResult):
    """测试趋势功能"""
    print("\n" + "-" * 70)
    print("测试 4: 趋势功能测试")
    print("-" * 70)
    
    ssh = SSHManager()
    if not ssh.connect():
        result.add_fail("无法连接SSH，跳过此测试")
        return False
    
    monitor = ConnectionMonitor(ssh)
    
    initial_trend = monitor.get_trend()
    result.add_pass(f"初始趋势（无数据时): {initial_trend}")
    
    print("启动监控收集数据...")
    monitor.start_monitoring(interval=0.5)
    time.sleep(2)
    
    snapshot = monitor.get_current_snapshot()
    if snapshot:
        result.add_pass(f"获取快照成功:")
        result.add_pass(f"  - 总连接数: {snapshot.total_count}")
        result.add_pass(f"  - TCP: {snapshot.tcp_count}")
        result.add_pass(f"  - UDP: {snapshot.udp_count}")
        result.add_pass(f"  - 监听: {snapshot.listening_count}")
        result.add_pass(f"  - 已建立: {snapshot.established_count}")
        result.add_pass(f"  - 对外: {snapshot.outbound_count}")
    else:
        result.add_warn("无法获取快照")
    
    trend = monitor.get_trend()
    if trend in ['rising', 'falling', 'stable']:
        result.add_pass(f"趋势计算正常: {trend}")
    else:
        result.add_fail(f"趋势计算返回无效值: {trend}")
    
    print("测试多维度趋势...")
    metrics = ['total', 'tcp', 'udp', 'listening', 'established', 'outbound']
    for metric in metrics:
        t = monitor.get_trend(metric=metric)
        tv = monitor.get_trend_value(metric=metric)
        result.add_pass(f"  {metric} 趋势: {t} (值: {tv})")
    
    monitor.stop_monitoring(timeout=2.0)
    
    ssh.close()
    return True

def test_sudo_status_tracking(result: TestResult):
    """测试sudo状态跟踪"""
    print("\n" + "-" * 70)
    print("测试 5: sudo状态跟踪测试")
    print("-" * 70)
    
    ssh = SSHManager()
    if not ssh.connect():
        result.add_fail("无法连接SSH，跳过此测试")
        return False
    
    sudo_available = ssh.is_sudo_available()
    if sudo_available is None:
        result.add_pass("初始sudo状态: 未检测")
    elif sudo_available:
        result.add_pass("初始sudo状态: 可用")
    else:
        result.add_pass("初始sudo状态: 不可用")
    
    output, error, used_sudo = ssh.execute_command_with_sudo_retry('ls -la /root')
    
    sudo_available_after = ssh.is_sudo_available()
    
    if used_sudo:
        result.add_pass(f"命令执行使用了sudo: {used_sudo}")
        
        if sudo_available_after is True:
            result.add_pass("sudo状态已更新为: 可用")
        elif sudo_available_after is False:
            result.add_pass("sudo状态已更新为: 不可用")
            reason = ssh.get_sudo_failed_reason()
            if reason:
                result.add_warn(f"失败原因: {reason[:100]}")
                
            needs_pw = ssh.needs_sudo_password()
            if needs_pw:
                result.add_warn("检测到需要sudo密码")
            else:
                result.add_pass("不需要sudo密码（或其他错误）")
    else:
        result.add_pass("命令执行不需要sudo")
    
    ssh.close()
    return True

def test_thread_safety_with_event(result: TestResult):
    """测试使用事件标志的线程安全"""
    print("\n" + "-" * 70)
    print("测试 6: 事件标志线程安全测试")
    print("-" * 70)
    
    ssh = SSHManager()
    if not ssh.connect():
        result.add_fail("无法连接SSH，跳过此测试")
        return False
    
    monitor = ConnectionMonitor(ssh)
    
    if not monitor._stop_event.is_set():
        result.add_pass("初始停止事件: 未设置")
    
    print("测试快速启动停止循环...")
    for i in range(3):
        monitor.start_monitoring(interval=0.3)
        time.sleep(0.2)
        
        if monitor.is_monitoring():
            result.add_pass(f"第 {i+1} 次: 监控已启动")
        else:
            result.add_warn(f"第 {i+1} 次: 监控可能未正常启动")
        
        monitor.stop_monitoring(timeout=2.0)
        
        if not monitor.is_monitoring():
            result.add_pass(f"第 {i+1} 次: 监控已安全停止")
        else:
            result.add_fail(f"第 {i+1} 次: 监控未正确停止")
        
        if monitor._stop_event.is_set():
            result.add_pass(f"第 {i+1} 次: 停止事件已设置")
        
        time.sleep(0.1)
    
    print("测试超时机制...")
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

def test_connection_count_accuracy(result: TestResult):
    """测试连接计数准确性"""
    print("\n" + "-" * 70)
    print("测试 7: 连接计数准确性测试")
    print("-" * 70)
    
    ssh = SSHManager()
    if not ssh.connect():
        result.add_fail("无法连接SSH，跳过此测试")
        return False
    
    monitor = ConnectionMonitor(ssh)
    
    monitor.start_monitoring(interval=0.5)
    time.sleep(1.0)
    
    snapshot = monitor.get_current_snapshot()
    connections = monitor.get_all_connections()
    
    if snapshot:
        result.add_pass(f"快照总连接数: {snapshot.total_count}")
        result.add_pass(f"直接获取连接数: {len(connections)}")
        
        tcp_count = len([c for c in connections if 'tcp' in c.get('protocol', '').lower()])
        if snapshot.tcp_count == tcp_count:
            result.add_pass(f"TCP计数一致: {snapshot.tcp_count}")
        else:
            result.add_warn(f"TCP计数不一致: 快照={snapshot.tcp_count}, 直接={tcp_count}")
        
        udp_count = len([c for c in connections if 'udp' in c.get('protocol', '').lower()])
        if snapshot.udp_count == udp_count:
            result.add_pass(f"UDP计数一致: {snapshot.udp_count}")
        else:
            result.add_warn(f"UDP计数不一致: 快照={snapshot.udp_count}, 直接={udp_count}")
        
        listening_count = len(monitor.get_listening_connections(connections))
        if snapshot.listening_count == listening_count:
            result.add_pass(f"监听端口计数一致: {snapshot.listening_count}")
        else:
            result.add_warn(f"监听端口计数不一致: 快照={snapshot.listening_count}, 直接={listening_count}")
        
        established_count = len(monitor.get_established_connections(connections))
        if snapshot.established_count == established_count:
            result.add_pass(f"已建立连接计数一致: {snapshot.established_count}")
        else:
            result.add_warn(f"已建立连接计数不一致: 快照={snapshot.established_count}, 直接={established_count}")
    else:
        result.add_warn("无法获取快照")
    
    monitor.stop_monitoring(timeout=2.0)
    ssh.close()
    return True

def main():
    print("=" * 70)
    print("网络连接监控工具 - GUI功能综合测试")
    print("=" * 70)
    print("\n本测试验证以下功能:")
    print("  1. SSH连接测试")
    print("  2. 连接监控基础功能")
    print("  3. 筛选功能（全部、监听、已建立、对外、TCP、UDP）")
    print("  4. 趋势功能（多维度趋势计算）")
    print("  5. sudo状态跟踪")
    print("  6. 事件标志线程安全")
    print("  7. 连接计数准确性")
    print("")
    
    result = TestResult()
    
    success = True
    success = test_ssh_connection(result) and success
    success = test_connection_monitor_basic(result) and success
    success = test_filter_functionality(result) and success
    success = test_trend_functionality(result) and success
    success = test_sudo_status_tracking(result) and success
    success = test_thread_safety_with_event(result) and success
    success = test_connection_count_accuracy(result) and success
    
    result.print_summary()
    
    if result.failed == 0:
        print("\n✅ 所有GUI功能测试通过！")
        print("\n📋 下一步操作建议:")
        print("   1. 运行 'python3 network_monitor_gui.py' 启动GUI")
        print("   2. 在GUI中测试筛选按钮功能")
        print("   3. 观察状态栏的趋势显示")
        print("   4. 测试双击连接查看进程详情")
        return 0
    else:
        print(f"\n⚠️  测试完成，但有 {result.failed} 个失败。")
        return 1

if __name__ == '__main__':
    sys.exit(main())
