# from voice_identifys.voice_generator_pro import synthesizer_with_llm
from amap import main
from asyncio import sleep
from fastapi.middleware.cors import CORSMiddleware
from files_tidy import files_move
# from fastapi.responses import StreamingResponse
from ast import literal_eval
from os import environ, system
from json import loads
import screen_brightness_control as sbc
from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
from ctypes import cast, POINTER
from comtypes import CLSCTX_ALL
from comtypes import CoInitialize, CoUninitialize
from openai import OpenAI
from fastapi import FastAPI
from fastapi.responses import StreamingResponse
from dotenv import load_dotenv

# 加载环境变量 (建议使用 .env 文件)
load_dotenv()

# ================= 配置区域 =================
# 建议在系统环境变量或 .env 中设置 SILICONFLOW_API_KEY
SILICONFLOW_API_KEY = environ.get("SILICONFLOW_API_KEY") or "你的硅基流动sk-密钥"

# 定义模型
PLANNER_MODEL = "Qwen/Qwen2.5-72B-Instruct"  # 用于规划任务，逻辑强
CHAT_MODEL = "deepseek-ai/DeepSeek-V3"       # 用于闲聊，高性价比

# 初始化统一的客户端
client = OpenAI(
    api_key=SILICONFLOW_API_KEY,
    base_url="https://api.siliconflow.cn/v1"
)
# ===========================================

app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

application_url = {
    "QQ音乐": "D:/QQMusic/QQMusic.exe",
    "谷歌浏览器": "D:/Chrome/Google/Chrome/Application/chrome.exe",
    "微信": "D:/WeChat/Weixin/Weixin.exe",
}

# --- 规划智能体的系统提示词 ---
PLANNER_SYSTEM_PROMPT = """
你是一个规划任务流程的智能体，你管理着以下智能体/工具：
1. set_brightness: 调整屏幕亮度 (参数: level)
2. set_volume: 调整系统音量 (参数: level)
3. amap_maps: 查询天气、规划路线、定位 (参数: question)
4. open_application: 打开应用程序 (参数: app_name)
5. other_needs: 闲聊或通用问题

你需要根据用户的需求，将任务拆分为一个执行列表。
返回格式必须是 Python 的列表字符串 (List[str])，不要包含 markdown 标记。

【示例】
输入：帮我把屏幕亮度调整至100%，打开QQ音乐，最后查询一下洛阳的天气
输出：["调整屏幕亮度至100%", "打开QQ音乐", "查询洛阳天气"]
"""

def get_volume_interface():
    devices = AudioUtilities.GetSpeakers()
    interface = devices.Activate(
        IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
    return cast(interface, POINTER(IAudioEndpointVolume))

async def set_brightness(level):
    """调用本地 Flask API 来设置亮度"""
    # 提取数字
    import re
    num = re.findall(r"\d+", str(level))
    level_int = int(num[0]) if num else 50
    
    CoInitialize()
    print(f"--- 执行情况： 正在调用亮度 API: level={level_int} ---")
    try:
        sbc.set_brightness(level_int)
        yield f"<h2>亮度已设置为 {level_int}%<h2>"
    except Exception as e:
        print(f"!!! [错误] 调用本地亮度 API 失败: {e}")
        yield {"status": "error", "message": str(e)}
    finally:
        CoUninitialize()

async def set_volume(level):
    import re
    num = re.findall(r"\d+", str(level))
    level_int = int(num[0]) if num else 30

    CoInitialize()
    print(f"--- 执行情况： 正在调用音量 API: level={level_int} ---")
    try:
        volume = get_volume_interface()
        scalar_level = level_int / 100.0
        volume.SetMasterVolumeLevelScalar(scalar_level, None)
        yield f"<h2>已设置音量到 {level_int}%<h2>"
    except Exception as e:
        print(f"!!! [错误] 调用本地音量 API 失败: {e}")
        yield {"status": "error", "message": str(e)}
    finally:
        CoUninitialize()

async def amap_maps(question):
    """调用高德地图的API完成天气，路程规划，经纬度查询"""
    print(f"--- 执行情况： 正在使用高德地图API进行查询：{question} ---")
    CoInitialize()
    try:
        yield f"<h2>已调用高德地图进行查询: {question}</h2>"
        # 注意：这里假设 amap.main 是一个生成器或者返回可迭代对象
        result = main(question) 
        # 如果 main 是 async generator
        if hasattr(result, '__aiter__'):
            async for chunk in result:
                yield chunk
        # 如果 main 是普通 generator
        else:
            for chunk in result:
                yield chunk
    except Exception as e:
        print(f"!!! [错误] 调用高德地图API失败: {e}")
        yield {"status": "error", "message": str(e)}

async def open_application(level):
    """打开应用程序"""
    CoInitialize() 
    print(f"--- 执行情况： 打开 {level} ---")
    target_app = None
    for app_name, path in application_url.items():
        if app_name in level: # 简单模糊匹配
            target_app = path
            break
    
    if not target_app:
         yield f"<h2>未找到应用程序：{level}</h2>"
         return

    try:
        system(f"start {target_app}")
        yield f"<h2>已打开 {level}</h2>"
    except Exception as e:
        print(f"!!! [错误] 打开{level}失败: {e}")
        yield {"status": "error", "message": str(e)}
    finally:
        CoUninitialize()

async def tidy_up_files(level:str):
    CoInitialize()
    path = level.replace("\\", "/")
    print(f"--- 执行情况： 整理 {level} ---")
    try:
        print(f"--- 正在整理文件夹： {path} ---")
        files_move(path)
        yield f"<h2>已整理文件夹{level}下的文件</h2>"
    except Exception as e:
        print(f"!!! [错误] 整理文件夹{level}下的文件失败: {e}")
        yield {"status": "error", "message": str(e)}
    finally:
        CoUninitialize()

def get_list(text):
    """
    使用 LLM 规划任务，将自然语言转换为任务列表
    """
    text = text.replace("：", ":")
    print(f"正在规划任务: {text}")
    
    try:
        response = client.chat.completions.create(
            model=PLANNER_MODEL,
            messages=[
                {"role": "system", "content": PLANNER_SYSTEM_PROMPT},
                {"role": "user", "content": text}
            ],
            temperature=0.1, # 降低随机性，保证格式稳定
        )
        content = response.choices[0].message.content
        # 清理可能存在的 markdown 代码块标记
        content = content.replace("```python", "").replace("```json", "").replace("```", "").strip()
        print(f"规划结果: {content}")
        return literal_eval(content)
    except Exception as e:
        print(f"规划任务失败: {e}")
        return []

async def other_needs(text):
    """闲聊模式"""
    print(f"执行情况: {text}")
    try:
        response = client.chat.completions.create(
            model=CHAT_MODEL,
            messages=[
                {"role": "system", "content": "你是一名AI聊天助手，回答内容可以加入markdown标签，性格活泼。"},
                {"role": "user", "content": text}
            ],
            stream=True
        )
        for chunk in response:
            if chunk.choices and chunk.choices[0].delta.content:
                yield chunk.choices[0].delta.content
                await sleep(0)  # 强制事件循环切换
    except Exception as e:
        print(f"!!! [错误] 获取回复文本失败: {e}")
        yield f"API 错误: {str(e)}"

# 简单的任务分发逻辑 (Router)
async def task_router(question: str):
    # 1. 尝试规划任务
    # 这里为了演示，简单的认为如果包含特定关键词可能是指令，否则是聊天
    # 实际应用中，你可以先调用 get_list 看返回的列表长度
    
    # 这里的逻辑由你决定：是所有请求都先规划，还是直接聊天？
    # 假设：先当做聊天处理，除非你想完全接管
    # 或者：
    
    # 暂时保持原接口逻辑，只调用 chat
    async for content in other_needs(question):
        yield content

@app.post("/api/chat")
async def chat(question: str):
    # 这里目前只连接了 other_needs (闲聊)
    # 如果你想启用“规划-执行”流程，需要在这里调用 get_list 并根据返回结果调用 corresponding function
    return StreamingResponse(
        other_needs(question), # 或者 task_router(question)
        media_type="text/event-stream"
    )

available_tools = {
    "set_brightness": set_brightness,
    "set_volume": set_volume,
    "amap_maps": amap_maps,
    "open_application": open_application,
    "other_needs": other_needs
}

if __name__ == '__main__':
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)