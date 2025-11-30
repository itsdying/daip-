import json
import os
from pathlib import Path

# 配置文件路径
CONFIG_FILE_PATH = os.path.join(Path(__file__).parent, 'server_config.json')

# 默认配置
DEFAULT_CONFIG = {
    "servers": [
        {
            "name": "本地服务器",
            "url": "ws://localhost:8765"
        },
        {
            "name": "默认局域网服务器",
            "url": "ws://127.0.0.1:8765"
        }
    ]
}

def load_config():
    """加载配置文件"""
    try:
        # 检查配置文件是否存在
        if not os.path.exists(CONFIG_FILE_PATH):
            # 创建默认配置文件
            save_default_config()
            return DEFAULT_CONFIG
        
        # 读取配置文件
        with open(CONFIG_FILE_PATH, 'r', encoding='utf-8') as f:
            config = json.load(f)
            
            # 验证配置格式
            if validate_config(config):
                return config
            else:
                # 配置格式不正确，使用默认配置
                print("配置文件格式不正确，使用默认配置")
                return DEFAULT_CONFIG
    
    except Exception as e:
        print(f"加载配置文件出错: {e}")
        return DEFAULT_CONFIG

def save_default_config():
    """保存默认配置"""
    try:
        # 确保配置目录存在
        os.makedirs(os.path.dirname(CONFIG_FILE_PATH), exist_ok=True)
        
        # 保存默认配置
        with open(CONFIG_FILE_PATH, 'w', encoding='utf-8') as f:
            json.dump(DEFAULT_CONFIG, f, ensure_ascii=False, indent=4)
    
    except Exception as e:
        print(f"保存默认配置文件出错: {e}")

def validate_config(config):
    """验证配置格式"""
    if not isinstance(config, dict):
        return False
    
    if 'servers' not in config:
        return False
    
    if not isinstance(config['servers'], list):
        return False
    
    # 验证每个服务器配置
    for server in config['servers']:
        if not isinstance(server, dict):
            return False
        
        if 'name' not in server or 'url' not in server:
            return False
        
        if not isinstance(server['name'], str) or not isinstance(server['url'], str):
            return False
    
    return True

def get_servers():
    """获取服务器列表"""
    config = load_config()
    return config.get('servers', [])

def add_server(name, url):
    """添加新服务器"""
    config = load_config()
    
    # 检查是否已存在同名服务器
    for server in config['servers']:
        if server['name'] == name:
            return False, "服务器名称已存在"
    
    # 添加新服务器
    config['servers'].append({
        "name": name,
        "url": url
    })
    
    # 保存配置
    try:
        with open(CONFIG_FILE_PATH, 'w', encoding='utf-8') as f:
            json.dump(config, f, ensure_ascii=False, indent=4)
        return True, "服务器添加成功"
    except Exception as e:
        return False, f"保存配置失败: {e}"

# 当模块被导入时，确保有默认配置文件
save_default_config()
