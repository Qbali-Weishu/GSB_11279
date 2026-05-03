#!/usr/bin/env python3
"""
SSH连接测试脚本 - 测试与远程服务器的连接和基本功能
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from ssh_manager import SSHManager
import time

def test_ssh_connection():
    print("=" * 60)
    print("SSH连接测试")
    print("=" * 60)
    
    ssh = SSHManager()
    
    print("\n1. 测试SSH连接...")
    if not ssh.connect():
        print("❌ SSH连接失败!")
        return False
    print("✅ SSH连接成功!")
    
    print("\n2. 测试命令执行 (whoami)...")
    result = ssh.execute_command('whoami')
    if result:
        print(f"✅ 命令执行成功! 当前用户: {result.strip()}")
    else:
        print("❌ 命令执行失败!")
    
    print("\n3. 测试获取网络连接...")
    connections = ssh.get_all_connections()
    print(f"✅ 获取到 {len(connections)} 个网络连接")
    if connections:
        print("   前5个连接:")
        for i, conn in enumerate(connections[:5]):
            print(f"   [{i+1}] {conn['protocol'].upper()} {conn['local_ip']}:{conn['local_port']} -> {conn['peer_ip']}:{conn['peer_port']} [{conn['state']}] - {conn['process_name']}")
    
    print("\n4. 测试启动nc监听器 (端口8888)...")
    nc_pid = ssh.start_nc_listener(8888)
    if nc_pid:
        print(f"✅ nc监听器启动成功! PID: {nc_pid}")
    else:
        print("❌ nc监听器启动失败!")
        ssh.close()
        return False
    
    print("\n5. 等待1秒让nc启动...")
    time.sleep(1)
    
    print("\n6. 检查端口8888是否在监听...")
    is_listening = ssh.check_port_listening(8888)
    if is_listening:
        print("✅ 端口8888正在监听!")
    else:
        print("❌ 端口8888未在监听!")
    
    print("\n7. 再次获取网络连接并检查nc...")
    connections2 = ssh.get_all_connections()
    nc_found = False
    for conn in connections2:
        if conn['local_port'] == '8888' or (conn['process_name'] and 'nc' in conn['process_name'].lower()):
            print(f"✅ 找到nc连接: {conn['protocol'].upper()} {conn['local_ip']}:{conn['local_port']} - {conn['process_name']}")
            nc_found = True
            break
    if not nc_found:
        print("⚠️ 未在连接列表中找到nc (可能需要root权限)")
    
    print("\n8. 停止nc进程...")
    if nc_pid:
        stopped = ssh.stop_process(nc_pid)
        if stopped:
            print(f"✅ nc进程 (PID: {nc_pid}) 已停止!")
        else:
            print(f"⚠️ 可能nc进程已停止")
    
    print("\n9. 等待1秒让端口释放...")
    time.sleep(1)
    
    print("\n10. 检查端口8888是否已停止监听...")
    is_listening_after = ssh.check_port_listening(8888)
    if not is_listening_after:
        print("✅ 端口8888已停止监听!")
    else:
        print("⚠️ 端口8888可能仍在监听 (可能有其他进程)")
    
    print("\n11. 再次获取网络连接确认nc已消失...")
    connections3 = ssh.get_all_connections()
    nc_found_after = False
    for conn in connections3:
        if conn['local_port'] == '8888' or (conn['process_name'] and 'nc' in conn['process_name'].lower()):
            print(f"⚠️ 仍找到nc连接: {conn['protocol'].upper()} {conn['local_ip']}:{conn['local_port']} - {conn['process_name']}")
            nc_found_after = True
            break
    if not nc_found_after:
        print("✅ nc连接已从列表中消失!")
    
    print("\n" + "=" * 60)
    print("SSH连接测试完成!")
    print("=" * 60)
    
    ssh.close()
    return True

if __name__ == '__main__':
    success = test_ssh_connection()
    sys.exit(0 if success else 1)
