# tests/test_actuator_live.py

import sys
import os
import time
import logging
import yaml
import atexit
from typing import List, Dict, Any

# --- 准备工作: 将项目根目录和device_management添加到Python路径 ---
# 这使得我们可以像在 agent_manager.py 中一样导入所有需要的模块
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.append(
    os.path.join(
        os.path.abspath(os.path.join(os.path.dirname(__file__), "..")),
        "device_management",
    )
)


from jarvis.modules.actuator import Actuator
from jarvis.modules.observer import Observer
from device_management.device_providers import (
    DeviceProvider,
    LocalDeviceProvider,
    RemoteIPDeviceProvider,
    SSHReverseTunnelDeviceProvider,
    SSHForwardTunnelDeviceProvider,
    get_ssh_tunnel_processes,
)

# --- 日志配置 ---
# 为测试脚本设置一个清晰的日志格式
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - [LiveTest] - %(levelname)s - %(message)s",
    force=True,
)


# --- 从 agent_manager.py 移植过来的清理函数 ---
def cleanup_ssh_tunnels():
    """程序退出时自动调用的清理函数，用于终止所有后台SSH隧道进程。"""
    ssh_processes = get_ssh_tunnel_processes()
    if not ssh_processes:
        return

    logging.info("正在清理后台SSH隧道进程...")
    for process in ssh_processes:
        if process.poll() is None:
            try:
                process.terminate()
                process.wait(timeout=5)
                logging.info(f"已终止SSH隧道进程 (PID: {process.pid})")
            except Exception as e:
                logging.error(f"清理SSH隧道进程 (PID: {process.pid}) 时出错: {e}")
    logging.info("SSH隧道清理完毕。")


# --- 注册清理函数 ---
atexit.register(cleanup_ssh_tunnels)


# --- 从 agent_manager.py 移植过来的设备发现函数 ---
def discover_devices(config: Dict[str, Any]) -> List[str]:
    """使用解耦的设备提供者来发现所有可用设备。"""
    adb_path = config.get("adb", {}).get("executable_path", "adb")
    provider_configs = config.get("main", {}).get("device_providers", {})
    all_devices = []

    providers: List[DeviceProvider] = [
        LocalDeviceProvider(provider_configs.get("local", {}), adb_path),
        RemoteIPDeviceProvider(provider_configs.get("remote_ip", {}), adb_path),
        SSHReverseTunnelDeviceProvider(
            provider_configs.get("ssh_reverse_tunnel", {}), adb_path
        ),
        SSHForwardTunnelDeviceProvider(
            provider_configs.get("ssh_forward_tunnel", {}), adb_path
        ),
    ]

    for provider in providers:
        try:
            found_devices = provider.find_devices()
            if found_devices:
                all_devices.extend(found_devices)
        except Exception as e:
            logging.error(
                f"设备提供者 {provider.__class__.__name__} 发生错误: {e}", exc_info=True
            )

    unique_devices = sorted(list(set(all_devices)))
    logging.info(f"发现 {len(unique_devices)} 台唯一可用设备: {unique_devices}")
    return unique_devices


# --- 辅助函数 ---
def find_element_by_text(elements_list, text, partial_match=True):
    """在UI元素列表中通过文本查找元素。"""
    for el in elements_list:
        el_text = el.get("text", "")
        el_desc = el.get("content_desc", "")
        if partial_match:
            if text in el_text or text in el_desc:
                logging.info(
                    f"通过部分文本 '{text}' 找到元素: uid={el['uid']}, text='{el_text}', desc='{el_desc}'"
                )
                return el
        else:
            if text == el_text or text == el_desc:
                logging.info(
                    f"通过精确文本 '{text}' 找到元素: uid={el['uid']}, text='{el_text}', desc='{el_desc}'"
                )
                return el
    logging.warning(f"未能找到包含文本 '{text}' 的元素。")
    return None


def run_live_test(actuator: Actuator, observer: Observer):
    """
    执行一系列真实的设备操作来测试 Actuator 的功能。

    测试流程：
    1. 返回主屏幕。
    2. 打开系统“设置”。
    3. 在设置中找到“搜索设置”输入框并输入文本 "display"。
    4. 在结果页面测试不同幅度的滑动操作。
    5. 返回主屏幕，测试结束。
    """
    logging.info("=" * 30)
    logging.info("自动化测试开始...")
    logging.info("=" * 30)

    try:
        # --- 步骤 1: 环境清理 ---
        logging.info("\n--- 步骤 1: 返回主页 ---")
        actuator.home()
        time.sleep(2)

        # --- 步骤 2: 打开设置 ---
        logging.info("\n--- 步骤 2: 找到并打开'设置'应用 ---")
        obs_data = observer.get_current_observation()
        # 注意：这里假设您的设备主屏幕上有“设置”或"Settings"
        settings_element = find_element_by_text(
            obs_data["simplified_elements_list"], "设置"
        ) or find_element_by_text(obs_data["simplified_elements_list"], "Settings")

        if not settings_element:
            logging.error(
                "测试失败: 在主屏幕上找不到'设置'应用。请确保系统语言为中文或英文。"
            )
            return
        actuator.tap(settings_element["uid"], obs_data["simplified_elements_list"])
        time.sleep(3)  # 等待设置页面加载

        # --- 步骤 3: 输入测试 ---
        logging.info("\n--- 步骤 3: 测试输入 ---")
        obs_data = observer.get_current_observation()
        search_box = find_element_by_text(
            obs_data["simplified_elements_list"], "搜索"
        ) or find_element_by_text(obs_data["simplified_elements_list"], "Search")

        if not search_box:
            logging.error("测试失败: 在设置页面找不到搜索框。")
            actuator.home()
            return

        test_text = "display"
        logging.info(f"点击搜索框并输入文本: '{test_text}'")
        actuator.input_text(
            search_box["uid"], test_text, obs_data["simplified_elements_list"]
        )
        time.sleep(3)  # 等待搜索结果

        # --- 步骤 4: 滑动测试 (已更新) ---
        logging.info("\n--- 步骤 4: 测试新的通用滑动 ---")

        logging.info("执行中等幅度上滑 (MEDIUM UP)")
        actuator.swipe("UP", "MEDIUM")
        time.sleep(2)

        logging.info("执行长距离上滑 (LONG UP)")
        actuator.swipe("UP", "LONG")
        time.sleep(2)

        logging.info("执行短距离下滑 (SHORT DOWN)")
        actuator.swipe("DOWN", "SHORT")
        time.sleep(2)

        # --- 步骤 5: 清理并结束 ---
        logging.info("\n--- 步骤 5: 返回主页，测试结束 ---")
        actuator.home()
        time.sleep(1)

        logging.info("=" * 30)
        logging.info("自动化测试成功完成！")
        logging.info("=" * 30)

    except Exception as e:
        logging.error(f"测试过程中发生意外错误: {e}", exc_info=True)
        logging.info("尝试返回主屏幕...")
        if "actuator" in locals():
            actuator.home()


def main():
    """主函数，负责加载配置、发现设备、让用户选择并启动测试。"""
    # 1. 加载配置
    try:
        # 使用相对于当前文件的路径来加载config.yaml
        config_path = os.path.abspath(
            os.path.join(os.path.dirname(__file__), "..", "config.yaml")
        )
        with open(config_path, "r", encoding="utf-8") as f:
            config = yaml.safe_load(f)
    except FileNotFoundError:
        logging.error(
            f"错误: config.yaml 未在项目根目录 '{os.path.dirname(config_path)}' 找到！"
            "请从 config.template.yaml 复制并修改后重试。"
        )
        return

    # 2. 发现所有可用设备
    all_devices = discover_devices(config)
    if not all_devices:
        logging.error(
            "未能通过任何已启用的方式发现安卓设备。请检查您的配置和设备连接。"
        )
        return

    # 3. 让用户选择设备
    device_serial = ""
    if len(all_devices) == 1:
        device_serial = all_devices[0]
        logging.info(f"仅发现一台设备，将自动使用: '{device_serial}'")
    else:
        print("\n发现多台可用设备，请选择要测试的设备:")
        for i, device in enumerate(all_devices):
            print(f"  [{i+1}] {device}")

        while True:
            try:
                choice = int(input(f"请输入选项 (1-{len(all_devices)}): "))
                if 1 <= choice <= len(all_devices):
                    device_serial = all_devices[choice - 1]
                    break
                else:
                    print("无效输入，请输入范围内的数字。")
            except ValueError:
                print("无效输入，请输入数字。")

    logging.info(f"已选择设备: '{device_serial}'")
    input("请确保该设备已解锁并处于主屏幕。按 Enter 键开始测试...")

    # 4. 初始化 Actuator 和 Observer
    adb_path = config.get("adb", {}).get("executable_path", "adb")
    actuator = Actuator(adb_path, device_serial)
    observer = Observer(adb_path, device_serial)

    # 5. 运行测试
    run_live_test(actuator, observer)


if __name__ == "__main__":
    main()
