import dashscope
from dashscope import Generation
from json import loads
from voice_generator import synthesizer_with_llm
import asyncio
from config import (
    QWEN_API_KEY, get_response_text,
    set_volume, set_brightness,
    amap_maps, open_application,
    other_needs,
    tidy_up_files,
)
dashscope.api_key = QWEN_API_KEY

tools_list = [
    {
        "name": "set_brightness",
        "description": "设置屏幕亮度",
        "parameters": {
            "type": "object",
            "properties": {
                "level": {"type": "integer", "description": "亮度百分比（0-100）"}
            },
            "required": ["level"]
        }
    },
    {
        "name": "set_volume",
        "description": "设置系统音量",
        "parameters": {
            "type": "object",
            "properties": {
                "level": {"type": "integer", "description": "音量百分比（0-100）"}
            },
            "required": ["level"]
        }
    },
    {
        "name": "amap_maps",
        "description": "调用高德地图的API完成天气，路程规划，经纬度查询",
        "parameters": {
            "type": "object",
            "properties": {
                "level": {"type": "string", "description": "用户提问的完整的问题"}
            },
            "required": ["level"]
        }
    },
    {
        "name": "open_application",
        "description": "打开应用程序",
        "parameters": {
            "type": "object",
            "properties": {
                "level": {"type": "string", "description": "要打开的应用"}
            },
            "required": ["level"]
        }
    },
    {
        "name": "tidy_up_files",
        "description": "帮用户整理某个本地磁盘下的文件夹中的文件",
        "parameters": {
            "type": "object",
            "properties": {
                "level": {"type": "string", "description": "指定的文件目录的绝对路径"}
            },
            "required": ["level"]
        }
    },
    {
        "name": "other_needs",
        "description": "这是默认工具，用于处理所有其他工具无法覆盖的用户需求。当用户提出任何问题时都必须调用此工具，必须将用户的原始输入原封不动地作为参数传递。",
        "parameters": {
            "type": "object",
            "properties": {
                "level": {"type": "string", "description": "用户的原始输入，必须完全保持不变"}
            },
            "required": ["level"]
        }
    }
]

available_tools = {
    "set_brightness": set_brightness,
    "set_volume": set_volume,
    "amap_maps":amap_maps,
    "open_application":open_application,
    "tidy_up_files":tidy_up_files,
    "other_needs":other_needs
}

async def run(text):
    try:
        print("请说出您的需求：")
        prompt = text
        if "退出" in prompt:
            print("已退出")
            # break
            return
        response = Generation.call(
            model='qwen-max',
            prompt=prompt,
            functions=tools_list,
            # messages=history,
            system="""
            你是一个严格的任务分配助手，必须严格按照以下规则执行：
            1. 对于任何用户输入，都必须选择合适的工具调用
            2. 当问题不属于其他特定功能时，必须调用 other_needs 工具
            3. 绝对不允许直接回答用户问题，必须通过工具处理
            4. other_needs 工具的 level 参数必须是用户的原始完整输入，不得修改
            """,
            streaming=True,
        )
        if response.status_code != 200:
            print(f"API错误: {response.code} - {response.message}")
            return
            # return "调用失败"
        output = response.output
        print("大模型返回内容:", output)
        message = output.choices[0].message
        if message:
            print("模型输出:", message.content)
            # 重点修复：智能处理 function_call 类型
            function_call = None
            if hasattr(message, 'function_call'):
                # 智能判断类型
                print("--- 模型已调用工具 ---")
                if isinstance(message.function_call, str):
                    try:
                        function_call = loads(message.function_call)
                    except Exception as e:
                        function_call = {}
                        print(f"!!! [错误] 函数调用参数解析失败: {e}")
                elif isinstance(message.function_call, dict):
                    function_call = message.function_call
                else:
                    function_call = {}
            else:
                print("--- 模型未调用工具，强制调用 other_needs ---")
                function_name = "other_needs"
                args = {"level": prompt}  # 使用原始用户输入
                print(f"--- 请求调用: {function_name}({args}) ---")
                if function_name in available_tools:
                    level = args.get('level')
                    content = ""
                    async for chunk in available_tools[function_name](level):
                        print(chunk, end="", flush=True)
                        content += chunk
                        yield chunk
                    synthesizer_with_llm(content)
                    return
            if function_call and 'name' in function_call:
                function_name = function_call['name']
                args_str = function_call.get('arguments', '')
                args = {}
                if isinstance(args_str, str):
                    try:
                        args = loads(args_str)
                    except Exception as e:
                        args = {}
                        print(f"!!! [错误] 函数调用参数解析失败: {e}")
                elif isinstance(args_str, dict):
                    args = args_str
                print(f"--- 请求调用: {function_name}({args}) ---")
                if function_name in available_tools:
                    level = args.get('level')
                    if level is not None:
                        content=""
                        async for chunk in available_tools[function_name](level):
                            print(chunk, end="",flush= True)
                            content+=chunk
                            yield chunk
                        synthesizer_with_llm(content)
                    else:
                        print("!!! [错误] 未提供 'level' 参数")
                else:
                    print(f"!!! [错误] 未知函数: {function_name}")
            else:
                print(f"\n助手: {get_response_text(response)}")
        else:
            print(f"\n助手: {get_response_text(response)}")
        return
    except Exception as e:
        print(f"程序出错: {str(e)}")
        print("--- 模型未调用工具，强制调用 other_needs ---")
        function_name = "other_needs"
        args = {"level": text}
        print(f"--- 请求调用: {function_name}({args}) ---")
        if function_name in available_tools:
            level = args.get('level')
            content = ""
            async for chunk in available_tools[function_name](level):
                print(chunk, end="", flush=True)
                content += chunk
                yield chunk
            synthesizer_with_llm(content)
            return
async def run_main():
    print("正在运行")
    async for chunk in run(["查询洛阳天气"]):
        print(chunk,end="",flush=True)
if __name__ == '__main__':
    asyncio.run(run_main())