import asyncio
import websockets
import json
import logging
from datetime import datetime

# 配置日志
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# 保存所有连接的客户端
connected_clients = set()
# 保存用户信息：websocket -> user_info
user_info_map = {}
# 保存已登录的用户名
logged_in_users = set()

async def handle_client(websocket, path):
    """处理单个客户端连接"""
    try:
        # 将客户端添加到已连接集合
        connected_clients.add(websocket)
        logger.info(f"新的客户端连接，当前连接数: {len(connected_clients)}")
        
        # 持续接收客户端消息
        async for message in websocket:
            try:
                # 解析JSON消息
                logger.info(f"收到原始消息: {message}")
                data = json.loads(message)
                logger.info(f"解析后的消息数据: {data}")
                
                # 处理不同类型的消息
                if data.get('type') == 'login':
                    await handle_login(websocket, data)
                elif data.get('type') == 'message':
                    await handle_message(websocket, data)
                elif data.get('type') == 'logout':
                    await handle_logout(websocket)
                else:
                    logger.warning(f"未知消息类型: {data.get('type')}")
            
            except json.JSONDecodeError as e:
                logger.error(f"接收到非JSON格式消息: {e}")
                await websocket.send(json.dumps({
                    'type': 'error',
                    'content': '无效的消息格式'
                }))
            except Exception as e:
                logger.error(f"处理消息时出错: {e}", exc_info=True)
                await websocket.send(json.dumps({
                    'type': 'error',
                    'content': '服务器内部错误'
                }))
    
    except websockets.exceptions.ConnectionClosedError as e:
        logger.info(f"客户端连接已关闭: {e}")
    except Exception as e:
        logger.error(f"客户端处理错误: {e}", exc_info=True)
    finally:
        # 客户端断开连接时清理
        await cleanup_client(websocket)

async def handle_login(websocket, data):
    """处理用户登录请求"""
    try:
        nickname = data.get('nickname', '').strip()
        server_address = data.get('server_address', '')
        logger.info(f"登录请求 - 昵称: '{nickname}', 服务器地址: '{server_address}'")
        
        # 验证昵称
        if not nickname:
            response = {
                'type': 'login_response',
                'success': False,
                'message': '昵称不能为空'
            }
            logger.warning("登录失败: 昵称为空")
            await websocket.send(json.dumps(response))
            return
        
        # 检查昵称是否已被使用
        if nickname in logged_in_users:
            response = {
                'type': 'login_response',
                'success': False,
                'message': '该昵称已被使用，请选择其他昵称'
            }
            logger.warning(f"登录失败: 昵称 '{nickname}' 已被使用")
            await websocket.send(json.dumps(response))
            return
        
        # 保存用户信息
        user_info = {
            'nickname': nickname,
            'server_address': server_address,
            'login_time': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        }
        user_info_map[websocket] = user_info
        logged_in_users.add(nickname)
        
        # 准备响应消息
        response = {
            'type': 'login_response',
            'success': True,
            'message': '登录成功',
            'user_info': user_info,
            'online_users': list(logged_in_users)
        }
        
        logger.info(f"准备发送登录成功响应给用户 {nickname}")
        await websocket.send(json.dumps(response))
        
        # 广播用户上线消息
        broadcast_msg = {
            'type': 'system',
            'content': f'{nickname} 加入了聊天室',
            'timestamp': datetime.now().strftime('%H:%M:%S'),
            'online_users': list(logged_in_users)
        }
        await broadcast_message(broadcast_msg, exclude=[websocket])
        
        logger.info(f"用户 {nickname} 登录成功")
    except Exception as e:
        logger.error(f"处理登录请求时出错: {e}", exc_info=True)
        await websocket.send(json.dumps({
            'type': 'error',
            'content': '处理登录请求时发生错误'
        }))

async def handle_message(websocket, data):
    """处理聊天消息"""
    if websocket not in user_info_map:
        await websocket.send(json.dumps({
            'type': 'error',
            'content': '请先登录'
        }))
        return
    
    content = data.get('content', '').strip()
    if not content:
        return
    
    user_info = user_info_map[websocket]
    nickname = user_info['nickname']
    
    # 创建消息对象
    message = {
        'type': 'message',
        'sender': nickname,
        'content': content,
        'timestamp': datetime.now().strftime('%H:%M:%S')
    }
    
    # 检查是否是@命令
    if content.startswith('@'):
        message['type'] = 'command'
        
        # 处理@电影命令
        if content.startswith('@电影'):
            # 提取电影URL或标题
            movie_info = content[3:].strip()
            if movie_info:
                # 如果是URL，直接使用；如果是标题，可以在这里添加搜索逻辑
                message['command_type'] = 'movie'
                message['command_data'] = movie_info
                logger.info(f"@电影命令处理: {movie_info}")
            else:
                message['content'] = '请输入电影URL或标题，格式：@电影 [URL/标题]'
        # 处理@川小农命令
        elif content.startswith('@川小农'):
            # 提取问题内容
            question = content[4:].strip()
            if question:
                # 简单的AI回复逻辑
                replies = [
                    f"{question}？我觉得这是个好问题！",
                    f"关于{question}，我的回答是...",
                    f"我正在思考{question}...",
                    f"{question}是一个有趣的话题！"
                ]
                import random
                ai_response = random.choice(replies)
                # 修改消息内容，将sender设置为'川小农'以区分显示
                message = {
                    'type': 'command',
                    'sender': '川小农',  # 设置发送者为川小农
                    'content': ai_response,
                    'timestamp': datetime.now().strftime('%H:%M:%S'),
                    'command_type': 'ai_response'
                }
                logger.info(f"@川小农命令处理: {question} -> {ai_response}")
            else:
                message['content'] = '请输入您想咨询的问题，格式：@川小农 [问题]'
    
    # 广播消息给所有客户端
    await broadcast_message(message)
    
    logger.info(f"消息发送成功: {nickname} - {content}")

async def handle_logout(websocket):
    """处理用户登出"""
    await cleanup_client(websocket)

async def cleanup_client(websocket):
    """清理客户端资源"""
    if websocket in user_info_map:
        user_info = user_info_map[websocket]
        nickname = user_info['nickname']
        
        # 从集合中移除
        del user_info_map[websocket]
        logged_in_users.discard(nickname)
        
        # 广播用户下线消息
        await broadcast_message({
            'type': 'system',
            'content': f'{nickname} 离开了聊天室',
            'timestamp': datetime.now().strftime('%H:%M:%S'),
            'online_users': list(logged_in_users)
        })
        
        logger.info(f"用户 {nickname} 已登出")
    
    # 从连接集合中移除
    connected_clients.discard(websocket)
    logger.info(f"客户端断开连接，当前连接数: {len(connected_clients)}")

async def broadcast_message(message, exclude=None):
    """广播消息给所有客户端"""
    if exclude is None:
        exclude = []
    
    try:
        # 序列化消息
        message_str = json.dumps(message)
        logger.info(f"准备广播消息: {message.get('type')}")
        
        # 获取当前连接的客户端列表（创建副本以防迭代时修改）
        clients_to_send = [client for client in connected_clients if client not in exclude]
        logger.info(f"需要广播给 {len(clients_to_send)} 个客户端")
        
        # 逐个发送消息（避免并发可能导致的问题）
        for client in clients_to_send:
            if client.open:
                await send_to_client(client, message_str)
    except Exception as e:
        logger.error(f"广播消息时出错: {e}", exc_info=True)

async def send_to_client(client, message):
    """发送消息到单个客户端"""
    try:
        logger.info(f"发送消息到客户端")
        await client.send(message)
        logger.info(f"消息发送成功")
    except Exception as e:
        logger.error(f"发送消息到客户端失败: {e}", exc_info=True)

async def main():
    """主函数"""
    # 创建WebSocket服务器，监听所有网络接口的9876端口
    server = await websockets.serve(handle_client, "0.0.0.0", 9876)
    
    logger.info("WebSocket服务器已启动，监听端口 9876")
    
    # 保持服务器运行
    async with server:
        await server.serve_forever()

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("服务器已停止")
    except Exception as e:
        logger.error(f"服务器异常: {e}")
